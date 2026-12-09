from datetime import timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from main import app
from database import get_db
from auth import create_access_token
import models

SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_database():
    models.Base.metadata.create_all(bind=engine)
    yield
    models.Base.metadata.drop_all(bind=engine)


client = TestClient(app)


# --- TESTS SPRINT 1: INFRAESTRUCTURA, AUTH Y REGLAS BASE B2B ---

def test_read_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"mensaje": "¡Hola mundo!"}


def test_registro_usuario_y_seguridad_password():
    payload = {
        "nombre": "Admin Global",
        "email": "superadmin@tfg.com",
        "rol": "superadmin",
        "empresa_id": None,
        "password": "MiPasswordSecreta123"
    }
    response = client.post("/usuarios/", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["email"] == "superadmin@tfg.com"
    assert "password" not in data
    assert "hashed_password" not in data


def test_registro_email_duplicado_bloqueado():
    payload = {
        "nombre": "Usuario Uno",
        "email": "duplicado@tfg.com",
        "rol": "superadmin",
        "empresa_id": None,
        "password": "password123"
    }
    res1 = client.post("/usuarios/", json=payload)
    assert res1.status_code == 200

    res2 = client.post("/usuarios/", json=payload)
    assert res2.status_code == 400
    assert res2.json()["detail"] == "El email ya está registrado"


def test_login_exitoso_devuelve_jwt():
    client.post("/usuarios/", json={
        "nombre": "Tester Login",
        "email": "login@tfg.com",
        "rol": "superadmin",
        "empresa_id": None,
        "password": "ClaveCorrecta2026"
    })

    response = client.post(
        "/login",
        data={"username": "login@tfg.com", "password": "ClaveCorrecta2026"}
    )
    assert response.status_code == 200
    token_data = response.json()
    assert "access_token" in token_data
    assert token_data["token_type"] == "bearer"


def test_login_credenciales_incorrectas():
    client.post("/usuarios/", json={
        "nombre": "Tester Fallo",
        "email": "fallo@tfg.com",
        "rol": "superadmin",
        "empresa_id": None,
        "password": "ClaveReal"
    })

    res_bad_pass = client.post(
        "/login",
        data={"username": "fallo@tfg.com", "password": "ClaveEquivocada"}
    )
    assert res_bad_pass.status_code == 400
    assert res_bad_pass.json()["detail"] == "Contraseña incorrecta"

    res_bad_user = client.post(
        "/login",
        data={"username": "noexiste@tfg.com", "password": "ClaveReal"}
    )
    assert res_bad_user.status_code == 400
    assert res_bad_user.json()["detail"] == "Correo incorrecto"


def test_regla_negocio_limite_licencias_b2b():
    
    assert client.post("/usuarios/", json={
        "nombre": "Fantasma", "email": "fantasma@empresa.com",
        "rol": "trabajador", "empresa_id": 99999, "password": "123"
    }).status_code == 404
    assert client.post("/usuarios/", json={
        "nombre": "Mal Email", "email": "no-es-un-correo",
        "rol": "trabajador", "empresa_id": None, "password": "123"
    }).status_code == 422

    res_emp = client.post("/empresas/", json={"nombre": "Empresa Test S.L."})
    assert res_emp.status_code == 200
    empresa_id = res_emp.json()["id"]

    res_sin_sub = client.post("/usuarios/", json={
        "nombre": "Empleado Sin Plan",
        "email": "sinplan@empresa.com",
        "rol": "trabajador",
        "empresa_id": empresa_id,
        "password": "123"
    })
    assert res_sin_sub.status_code == 400
    assert res_sin_sub.json()["detail"] == "La empresa no tiene una suscripción activa"

    res_sub = client.post("/suscripciones/", json={
        "empresa_id": empresa_id,
        "plan": "basico",
        "limite_licencias": 1
    })
    assert res_sub.status_code == 200

    res_u1 = client.post("/usuarios/", json={
        "nombre": "Empleado 1",
        "email": "emp1@empresa.com",
        "rol": "trabajador",
        "empresa_id": empresa_id,
        "password": "123"
    })
    assert res_u1.status_code == 200

    res_u2 = client.post("/usuarios/", json={
        "nombre": "Empleado 2",
        "email": "emp2@empresa.com",
        "rol": "trabajador",
        "empresa_id": empresa_id,
        "password": "123"
    })
    assert res_u2.status_code == 400
    assert "Límite de licencias alcanzado" in res_u2.json()["detail"]


#TESTS SPRINT 2

def auth_headers(email: str, password: str) -> dict:
    res = client.post("/login", data={"username": email, "password": password})
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def crear_empresa_con_admin(nombre_empresa: str, email_admin: str, plan: str | None = "pro", limite: int = 5):
    emp_id = client.post("/empresas/", json={"nombre": nombre_empresa}).json()["id"]
    if plan is not None:
        client.post("/suscripciones/", json={
            "empresa_id": emp_id,
            "plan": plan,
            "limite_licencias": limite
        })
    admin = client.post("/usuarios/", json={
        "nombre": f"Admin {nombre_empresa}",
        "email": email_admin,
        "rol": "admin_empresa",
        "empresa_id": emp_id,
        "password": "12345"
    }).json()
    return emp_id, admin


def test_perfil_usuario_me_y_token_caducado():
    client.post("/usuarios/", json={
        "nombre": "Carlos Perfil",
        "email": "perfil@tfg.com",
        "rol": "admin_empresa",
        "empresa_id": None,
        "password": "12345"
    })

    # Sin cabecera o con firma manipulada
    assert client.get("/usuarios/me").status_code == 401
    assert client.get("/usuarios/me", headers={"Authorization": "Bearer token.falso.123"}).status_code == 401

    # Token JWT legítimo pero ya expirado
    token_expirado = create_access_token(
        data={"sub": "perfil@tfg.com", "rol": "admin_empresa"},
        expires_delta=timedelta(minutes=-5)
    )
    res_exp = client.get("/usuarios/me", headers={"Authorization": f"Bearer {token_expirado}"})
    assert res_exp.status_code == 401

    # Token activo devuelve perfil sin exponer contraseña
    res_ok = client.get("/usuarios/me", headers=auth_headers("perfil@tfg.com", "12345"))
    assert res_ok.status_code == 200
    assert res_ok.json()["email"] == "perfil@tfg.com"
    assert "hashed_password" not in res_ok.json()


def test_aislamiento_multitenant_entre_empresas():
    emp_a, _ = crear_empresa_con_admin("Empresa Alfa", "alfa@empresa.com")
    emp_b, admin_b = crear_empresa_con_admin("Empresa Beta", "beta@empresa.com")

    client.post("/usuarios/", json={
        "nombre": "Super Admin",
        "email": "super@tfg.com",
        "rol": "superadmin",
        "empresa_id": None,
        "password": "12345"
    })

    headers_alfa = auth_headers("alfa@empresa.com", "12345")

    # El admin de Alfa no puede leer ni modificar datos de Beta
    res_ver = client.get(f"/empresas/{emp_b}/resumen", headers=headers_alfa)
    assert res_ver.status_code == 403
    assert "otra empresa" in res_ver.json()["detail"]

    res_alta = client.post(
        f"/empresas/{emp_b}/usuarios",
        json={"nombre": "Infiltrado", "email": "espia@beta.com", "password": "123", "rol": "trabajador"},
        headers=headers_alfa
    )
    assert res_alta.status_code == 403

    res_baja = client.delete(f"/empresas/{emp_b}/usuarios/{admin_b['id']}", headers=headers_alfa)
    assert res_baja.status_code == 403

    # El superadmin global sí puede auditar cualquier empresa
    res_super = client.get(f"/empresas/{emp_b}/resumen", headers=auth_headers("super@tfg.com", "12345"))
    assert res_super.status_code == 200


def test_rbac_y_prevencion_escalada_privilegios():
    emp_id, admin = crear_empresa_con_admin("Seguridad SL", "admin@seguridad.com")
    client.post("/usuarios/", json={
        "nombre": "Operario",
        "email": "operario@seguridad.com",
        "rol": "trabajador",
        "empresa_id": emp_id,
        "password": "12345"
    })

    headers_worker = auth_headers("operario@seguridad.com", "12345")
    headers_admin = auth_headers("admin@seguridad.com", "12345")

    # Un trabajador tiene bloqueada la gestión corporativa y el alta de juegos
    assert client.post("/juegos/", json={"titulo": "Hack", "categoria": "Estrategia"}, headers=headers_worker).status_code == 403
    assert client.get(f"/empresas/{emp_id}/resumen", headers=headers_worker).status_code == 403
    assert client.delete(f"/empresas/{emp_id}/usuarios/{admin['id']}", headers=headers_worker).status_code == 403

    # Un admin_empresa tampoco puede publicar juegos globales ni crear cuentas superadmin
    assert client.post("/juegos/", json={"titulo": "No permitido", "categoria": "Simulación"}, headers=headers_admin).status_code == 403
    res_escalada = client.post(
        f"/empresas/{emp_id}/usuarios",
        json={"nombre": "Falso Root", "email": "root@seguridad.com", "password": "123", "rol": "superadmin"},
        headers=headers_admin
    )
    assert res_escalada.status_code == 400
    assert "Rol no permitido" in res_escalada.json()["detail"]


def test_ciclo_licencias_autoborrado_y_baja_inexistente():
    emp_id, admin = crear_empresa_con_admin("Cupo Limitado SL", "admin@cupo.com", plan="basico", limite=2)
    headers = auth_headers("admin@cupo.com", "12345")

    # Bloqueo de autoborrado e IDs inexistentes
def test_catalogo_suscripcion_y_validacion_telemetria():
    client.post("/usuarios/", json={
        "nombre": "Super Admin",
        "email": "root@tfg.com",
        "rol": "superadmin",
        "empresa_id": None,
        "password": "12345"
    })
    juego = client.post(
        "/juegos/",
        json={"titulo": "Negociación Crisis", "descripcion": "Simulador B2B", "categoria": "Simulación"},
        headers=auth_headers("root@tfg.com", "12345")
    ).json()

    # Empresa cuya suscripción se cancela tras dar de alta al empleado: acceso bloqueado (403)
    emp_sin, _ = crear_empresa_con_admin("Impagos SL", "admin@impagos.com", plan="basico", limite=5)
    client.post("/usuarios/", json={
        "nombre": "Sin Plan",
        "email": "sin@impagos.com",
        "rol": "trabajador",
        "empresa_id": emp_sin,
        "password": "12345"
    })
    db = TestingSessionLocal()
    db.query(models.Suscripcion).filter(models.Suscripcion.empresa_id == emp_sin).delete()
    db.commit()
    db.close()

    headers_sin = auth_headers("sin@impagos.com", "12345")
    assert client.get("/juegos/", headers=headers_sin).status_code == 403
    assert client.post("/sesiones/", json={"juego_id": juego["id"], "duracion_minutos": 15}, headers=headers_sin).status_code == 403

    # Empresa con suscripción activa: accede al catálogo completo
    emp_con, _ = crear_empresa_con_admin("Suscritos SL", "admin@suscritos.com", plan="pro", limite=10)
    client.post("/usuarios/", json={
        "nombre": "Jugador A",
        "email": "jugadora@suscritos.com",
        "rol": "trabajador",
        "empresa_id": emp_con,
        "password": "12345"
    })
    client.post("/usuarios/", json={
        "nombre": "Jugador B",
        "email": "jugadorb@suscritos.com",
        "rol": "trabajador",
        "empresa_id": emp_con,
        "password": "12345"
    })

    headers_a = auth_headers("jugadora@suscritos.com", "12345")
    headers_b = auth_headers("jugadorb@suscritos.com", "12345")

    assert len(client.get("/juegos/", headers=headers_a).json()) == 1

    # Telemetría corrupta (duración 0, negativa o juego inexistente) debe rechazarse
    assert client.post("/sesiones/", json={"juego_id": juego["id"], "duracion_minutos": 0}, headers=headers_a).status_code == 400
    assert client.post("/sesiones/", json={"juego_id": juego["id"], "duracion_minutos": -10}, headers=headers_a).status_code == 400
    assert client.post("/sesiones/", json={"juego_id": 99999, "duracion_minutos": 20}, headers=headers_a).status_code == 404

    # Registro válido asocia automáticamente el empresa_id y aísla el historial personal
    res_sesion = client.post(
        "/sesiones/",
        json={"juego_id": juego["id"], "duracion_minutos": 30, "puntuacion": 1500},
        headers=headers_a
    )
    assert res_sesion.status_code == 200
    assert res_sesion.json()["empresa_id"] == emp_con

    assert len(client.get("/sesiones/mis-sesiones", headers=headers_a).json()) == 1
    assert len(client.get("/sesiones/mis-sesiones", headers=headers_b).json()) == 0