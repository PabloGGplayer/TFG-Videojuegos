from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from fastapi.middleware.cors import CORSMiddleware
from jose import jwt

from auth import verify_password, create_access_token, get_password_hash, get_current_user, require_roles
import models
import schemas
from database import engine, get_db
import os
import time

# Crea las tablas en la base de datos si aún no existen
models.Base.metadata.create_all(bind=engine)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {"mensaje": "¡Hola mundo!"}

@app.post("/usuarios/", response_model=schemas.Usuario)
def crear_usuario(usuario: schemas.UsuarioCreate, db: Session = Depends(get_db)):
    # 1. Comprobamos si el email ya existe en la base de datos
    db_usuario = db.query(models.Usuario).filter(models.Usuario.email == usuario.email).first()
    if db_usuario:
        raise HTTPException(status_code=400, detail="El email ya está registrado")
    
    # 2. Lógica de negocio B2B: Validar empresa, suscripción activa y límite de licencias
    if usuario.empresa_id is not None:
        empresa = db.query(models.Empresa).filter(models.Empresa.id == usuario.empresa_id).first()
        if not empresa:
            raise HTTPException(status_code=404, detail="La empresa especificada no existe")
        
        suscripcion = db.query(models.Suscripcion).filter(models.Suscripcion.empresa_id == usuario.empresa_id).first()
        if not suscripcion:
            raise HTTPException(status_code=400, detail="La empresa no tiene una suscripción activa")
        
        usuarios_actuales = db.query(models.Usuario).filter(models.Usuario.empresa_id == usuario.empresa_id).count()
        if usuarios_actuales >= suscripcion.limite_licencias:
            raise HTTPException(
                status_code=400,
                detail=f"Límite de licencias alcanzado ({suscripcion.limite_licencias} máximo para el plan {suscripcion.plan})"
            )

    # 3. Encriptamos la contraseña y guardamos el usuario
    contrasena_encriptada = get_password_hash(usuario.password)
    nuevo_usuario = models.Usuario(
        nombre=usuario.nombre,
        email=usuario.email,
        hashed_password=contrasena_encriptada,
        rol=usuario.rol,
        empresa_id=usuario.empresa_id
    )
    
    db.add(nuevo_usuario)
    db.commit()
    db.refresh(nuevo_usuario)
    return nuevo_usuario

@app.post("/login")
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    db_usuario = db.query(models.Usuario).filter(models.Usuario.email == form_data.username).first()
    if not db_usuario:
        raise HTTPException(status_code=400, detail="Correo incorrecto")

    if not verify_password(form_data.password, db_usuario.hashed_password):
        raise HTTPException(status_code=400, detail="Contraseña incorrecta")

    access_token = create_access_token(
        data={
            "sub": db_usuario.email,
            "rol": db_usuario.rol,
            "empresa_id": db_usuario.empresa_id
        }
    )
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/usuarios/me", response_model=schemas.Usuario)
def leer_usuario_actual(current_user: models.Usuario = Depends(get_current_user)):
    return current_user

@app.post("/empresas/", response_model=schemas.Empresa)
def crear_empresa(empresa: schemas.EmpresaCreate, db: Session = Depends(get_db)):
    db_empresa = db.query(models.Empresa).filter(models.Empresa.nombre == empresa.nombre).first()
    if db_empresa:
        raise HTTPException(status_code=400, detail="La empresa ya está registrada")
    
    nueva_empresa = models.Empresa(nombre=empresa.nombre)
    db.add(nueva_empresa)
    db.commit()
    db.refresh(nueva_empresa)
    return nueva_empresa

@app.get("/empresas/", response_model=List[schemas.Empresa])
def listar_empresas(db: Session = Depends(get_db)):
    return db.query(models.Empresa).all()

@app.get("/empresas/{empresa_id}/usuarios", response_model=List[schemas.Usuario])
def listar_usuarios_empresa(
    empresa_id: int,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(require_roles(["superadmin", "admin_empresa"]))
):
    if current_user.rol == "admin_empresa" and current_user.empresa_id != empresa_id:
        raise HTTPException(status_code=403, detail="No puedes consultar usuarios de otra empresa")
    return db.query(models.Usuario).filter(models.Usuario.empresa_id == empresa_id).all()

@app.get("/empresas/{empresa_id}/resumen", response_model=schemas.EmpresaResumen)
def obtener_resumen_empresa(
    empresa_id: int,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(require_roles(["superadmin", "admin_empresa"]))
):
    if current_user.rol == "admin_empresa" and current_user.empresa_id != empresa_id:
        raise HTTPException(status_code=403, detail="No puedes consultar datos de otra empresa")

    empresa = db.query(models.Empresa).filter(models.Empresa.id == empresa_id).first()
    if not empresa:
        raise HTTPException(status_code=404, detail="Empresa no encontrada")

    suscripcion = db.query(models.Suscripcion).filter(models.Suscripcion.empresa_id == empresa_id).first()
    usuarios = db.query(models.Usuario).filter(models.Usuario.empresa_id == empresa_id).all()

    plan = suscripcion.plan if suscripcion else "Sin suscripción"
    limite = suscripcion.limite_licencias if suscripcion else 0
    ocupadas = len(usuarios)
    disponibles = max(0, limite - ocupadas)

    return schemas.EmpresaResumen(
        id=empresa.id,
        nombre=empresa.nombre,
        plan=plan,
        limite_licencias=limite,
        licencias_ocupadas=ocupadas,
        licencias_disponibles=disponibles,
        usuarios=usuarios
    )

@app.post("/empresas/{empresa_id}/usuarios", response_model=schemas.Usuario)
def alta_usuario_empresa(
    empresa_id: int,
    usuario: schemas.EmpresaUsuarioCreate,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(require_roles(["superadmin", "admin_empresa"]))
):
    if current_user.rol == "admin_empresa" and current_user.empresa_id != empresa_id:
        raise HTTPException(status_code=403, detail="No puedes añadir usuarios a otra empresa")

    if usuario.rol not in ["trabajador", "admin_empresa"]:
        raise HTTPException(status_code=400, detail="Rol no permitido para miembros de empresa")

    if db.query(models.Usuario).filter(models.Usuario.email == usuario.email).first():
        raise HTTPException(status_code=400, detail="El email ya está registrado")

    empresa = db.query(models.Empresa).filter(models.Empresa.id == empresa_id).first()
    if not empresa:
        raise HTTPException(status_code=404, detail="La empresa no existe")

    suscripcion = db.query(models.Suscripcion).filter(models.Suscripcion.empresa_id == empresa_id).first()
    if not suscripcion:
        raise HTTPException(status_code=400, detail="La empresa no tiene una suscripción activa")

    usuarios_actuales = db.query(models.Usuario).filter(models.Usuario.empresa_id == empresa_id).count()
    if usuarios_actuales >= suscripcion.limite_licencias:
        raise HTTPException(
            status_code=400,
            detail=f"Límite de licencias alcanzado ({suscripcion.limite_licencias} máximo para el plan {suscripcion.plan})"
        )

    nuevo_usuario = models.Usuario(
        nombre=usuario.nombre,
        email=usuario.email,
        hashed_password=get_password_hash(usuario.password),
        rol=usuario.rol,
        empresa_id=empresa_id
    )
    db.add(nuevo_usuario)
    db.commit()
    db.refresh(nuevo_usuario)
    return nuevo_usuario

@app.delete("/empresas/{empresa_id}/usuarios/{usuario_id}")
def baja_usuario_empresa(
    empresa_id: int,
    usuario_id: int,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(require_roles(["superadmin", "admin_empresa"]))
):
    if current_user.rol == "admin_empresa" and current_user.empresa_id != empresa_id:
        raise HTTPException(status_code=403, detail="No puedes eliminar usuarios de otra empresa")

    if current_user.id == usuario_id:
        raise HTTPException(status_code=400, detail="No puedes eliminar tu propio usuario")

    usuario = (
        db.query(models.Usuario)
        .filter(models.Usuario.id == usuario_id, models.Usuario.empresa_id == empresa_id)
        .first()
    )
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado en esta empresa")

    db.delete(usuario)
    db.commit()
    return {"mensaje": "Usuario eliminado y licencia liberada"}

@app.post("/suscripciones/", response_model=schemas.Suscripcion)
def crear_o_actualizar_suscripcion(suscripcion: schemas.SuscripcionCreate, db: Session = Depends(get_db)):
    empresa = db.query(models.Empresa).filter(models.Empresa.id == suscripcion.empresa_id).first()
    if not empresa:
        raise HTTPException(status_code=404, detail="Empresa no encontrada")
    
    db_suscripcion = db.query(models.Suscripcion).filter(models.Suscripcion.empresa_id == suscripcion.empresa_id).first()
    if db_suscripcion:
        db_suscripcion.plan = suscripcion.plan
        db_suscripcion.limite_licencias = suscripcion.limite_licencias
        db.commit()
        db.refresh(db_suscripcion)
        return db_suscripcion

    nueva_suscripcion = models.Suscripcion(
        empresa_id=suscripcion.empresa_id,
        plan=suscripcion.plan,
        limite_licencias=suscripcion.limite_licencias
    )
    db.add(nueva_suscripcion)
    db.commit()
    db.refresh(nueva_suscripcion)
    return nueva_suscripcion

def verificar_suscripcion_activa(usuario: models.Usuario, db: Session):
    if usuario.rol == "superadmin":
        return
    if not usuario.empresa_id:
        raise HTTPException(status_code=403, detail="No perteneces a ninguna empresa con suscripción activa")
    suscripcion = db.query(models.Suscripcion).filter(models.Suscripcion.empresa_id == usuario.empresa_id).first()
    if not suscripcion:
        raise HTTPException(status_code=403, detail="Tu empresa no tiene una suscripción activa para acceder al catálogo")

@app.post("/juegos/", response_model=schemas.Juego)
def crear_juego(
    juego: schemas.JuegoCreate,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(require_roles(["superadmin"]))
):
    db_juego = models.Juego(
        titulo=juego.titulo,
        descripcion=juego.descripcion,
        categoria=juego.categoria
    )
    db.add(db_juego)
    db.commit()
    db.refresh(db_juego)
    return db_juego

@app.get("/juegos/", response_model=List[schemas.Juego])
def listar_juegos(
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user)
):
    verificar_suscripcion_activa(current_user, db)
    return db.query(models.Juego).all()

@app.post("/sesiones/", response_model=schemas.SesionJuego)
def registrar_sesion_juego(
    sesion: schemas.SesionJuegoCreate,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user)
):
    verificar_suscripcion_activa(current_user, db)

    if sesion.duracion_minutos <= 0:
        raise HTTPException(status_code=400, detail="La duración debe ser mayor que 0 minutos")

    juego = db.query(models.Juego).filter(models.Juego.id == sesion.juego_id).first()
    if not juego:
        raise HTTPException(status_code=404, detail="Juego no encontrado")

    nueva_sesion = models.SesionJuego(
        usuario_id=current_user.id,
        juego_id=sesion.juego_id,
        empresa_id=current_user.empresa_id,
        duracion_minutos=sesion.duracion_minutos,
        puntuacion=sesion.puntuacion
    )
    db.add(nueva_sesion)
    db.commit()
    db.refresh(nueva_sesion)
    return nueva_sesion

@app.get("/sesiones/mis-sesiones", response_model=List[schemas.SesionJuego])
def listar_mis_sesiones(
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user)
):
    return (
        db.query(models.SesionJuego)
        .filter(models.SesionJuego.usuario_id == current_user.id)
        .order_by(models.SesionJuego.fecha_inicio.desc())
        .limit(10)
        .all()
    )

METABASE_SITE_URL = os.getenv("METABASE_SITE_URL", "http://localhost:3000")
METABASE_SECRET_KEY = os.getenv(
    "METABASE_SECRET_KEY",
    "82a2f06e1374c340b0d554b6b62da1dcfd85fd44affe3f83ef2e29d866d8c4b7",
)
METABASE_DASHBOARD_ID = int(os.getenv("METABASE_DASHBOARD_ID", "2"))


@app.get("/analytics/metabase-token", response_model=schemas.MetabaseEmbedResponse)
def obtener_token_metabase(
    empresa_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user),
):
    verificar_suscripcion_activa(current_user, db)

    if current_user.rol == "superadmin":
        if empresa_id is not None:
            empresa = db.query(models.Empresa).filter(models.Empresa.id == empresa_id).first()
            if not empresa:
                raise HTTPException(status_code=404, detail="La empresa especificada no existe")
            params_empresa = [empresa_id]
            empresa_filtrada = empresa_id
            es_global = False
        else:
            params_empresa = []
            empresa_filtrada = None
            es_global = True
    else:
        if empresa_id is not None and empresa_id != current_user.empresa_id:
            raise HTTPException(
                status_code=403,
                detail="No tienes permisos para visualizar métricas de otra empresa",
            )
        params_empresa = [current_user.empresa_id]
        empresa_filtrada = current_user.empresa_id
        es_global = False

    payload = {
        "resource": {"dashboard": METABASE_DASHBOARD_ID},
        "params": {"empresa_id": params_empresa},
        "exp": int(time.time()) + (10 * 60),
    }

    token = jwt.encode(payload, METABASE_SECRET_KEY, algorithm="HS256")
    iframe_url = f"{METABASE_SITE_URL}/embed/dashboard/{token}#bordered=true&titled=true"

    return schemas.MetabaseEmbedResponse(
        token=token,
        iframe_url=iframe_url,
        empresa_id_filtrada=empresa_filtrada,
        es_global=es_global,
    )