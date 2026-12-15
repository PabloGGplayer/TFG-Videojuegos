import random
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

import models
from auth import get_password_hash
from database import SessionLocal, engine

# Semilla fija para reproducibilidad de métricas en el TFG
random.seed(42)

EMPRESAS_DATA = [
    {"nombre": "Ubisoft Barcelona", "plan": "Enterprise", "limite_licencias": 30, "peso_actividad": 1.5},
    {"nombre": "MercurySteam", "plan": "Pro", "limite_licencias": 20, "peso_actividad": 1.3},
    {"nombre": "Tequila Works", "plan": "Pro", "limite_licencias": 15, "peso_actividad": 1.1},
    {"nombre": "Nomada Studio", "plan": "Starter", "limite_licencias": 10, "peso_actividad": 0.9},
    {"nombre": "Deconstructeam", "plan": "Starter", "limite_licencias": 10, "peso_actividad": 0.8},
]

JUEGOS_DATA = [
    {"titulo": "Blasphemous II", "categoria": "Acción", "descripcion": "Acción y plataformas estilo metroidvania gótico.", "dur_media": 55, "peso": 1.6},
    {"titulo": "Metroid Dread", "categoria": "Acción", "descripcion": "Aventura de acción y exploración espacial.", "dur_media": 60, "peso": 1.7},
    {"titulo": "GRIS", "categoria": "Indie", "descripcion": "Aventura artística narrativa y puzles.", "dur_media": 40, "peso": 1.3},
    {"titulo": "Neva", "categoria": "Aventura", "descripcion": "Aventura emocional de acción y plataformas.", "dur_media": 45, "peso": 1.4},
    {"titulo": "RiME", "categoria": "Aventura", "descripcion": "Exploración y puzles en una isla mediterránea.", "dur_media": 50, "peso": 1.1},
    {"titulo": "Song of Nunu", "categoria": "Aventura", "descripcion": "Aventura narrativa en las tierras heladas de Freljord.", "dur_media": 48, "peso": 1.2},
    {"titulo": "The Cosmic Wheel Sisterhood", "categoria": "Indie", "descripcion": "Narrativa interactiva y creación de cartas.", "dur_media": 35, "peso": 1.0},
    {"titulo": "The Red Strings Club", "categoria": "Indie", "descripcion": "Aventura cyberpunk narrativa.", "dur_media": 30, "peso": 0.9},
    {"titulo": "Elden Frontier", "categoria": "RPG", "descripcion": "RPG de mundo abierto y combate táctico.", "dur_media": 95, "peso": 1.8},
    {"titulo": "Chronicles of Iberia", "categoria": "RPG", "descripcion": "Rol táctico por turnos ambientado en fantasía histórica.", "dur_media": 85, "peso": 1.3},
    {"titulo": "Starfall Tactics", "categoria": "Estrategia", "descripcion": "Estrategia espacial en tiempo real.", "dur_media": 70, "peso": 1.1},
    {"titulo": "Cyber Arena 2099", "categoria": "Acción", "descripcion": "Shooter competitivo por equipos.", "dur_media": 35, "peso": 1.5},
    {"titulo": "Pro Club Striker", "categoria": "Deportes", "descripcion": "Simulador de fútbol competitivo.", "dur_media": 40, "peso": 1.4},
    {"titulo": "Apex Rally Tour", "categoria": "Deportes", "descripcion": "Conducción arcade y simulación de rallies.", "dur_media": 32, "peso": 1.0},
    {"titulo": "Kingdom Architect", "categoria": "Estrategia", "descripcion": "Gestión de recursos y construcción medieval.", "dur_media": 80, "peso": 1.2},
]

NOMBRES = [
    "Carlos", "Lucía", "Javier", "Elena", "Miguel", "Sofía", "Pablo", "Marta",
    "Alejandro", "Paula", "David", "Laura", "Daniel", "Carmen", "Adrián", "Sara",
    "Álvaro", "Claudia", "Diego", "Irene", "Raúl", "Nerea", "Hugo", "Valeria"
]
APELLIDOS = [
    "García", "Rodríguez", "González", "Fernández", "López", "Martínez",
    "Sánchez", "Pérez", "Gómez", "Martín", "Jiménez", "Ruiz", "Hernández", "Díaz"
]


def limpiar_base_datos(db: Session):
    print("Limpiando datos previos...")
    db.query(models.SesionJuego).delete()
    db.query(models.Usuario).delete()
    db.query(models.Suscripcion).delete()
    db.query(models.Juego).delete()
    db.query(models.Empresa).delete()
    db.commit()


def poblar_datos():
    models.Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        limpiar_base_datos(db)

        # Pre-calculamos hashes para acelerar la inserción masiva
        hash_admin = get_password_hash("admin123")
        hash_demo = get_password_hash("123456")

        # 1. Crear Superadmin global (sin empresa asociada)
        superadmin = models.Usuario(
            nombre="Administrador Plataforma",
            email="admin@plataforma.com",
            hashed_password=hash_admin,
            rol="superadmin",
            empresa_id=None,
        )
        db.add(superadmin)
        db.commit()

        # 2. Crear Empresas, Suscripciones y Usuarios corporativos
        empresas_creadas = []
        usuarios_por_empresa = {}

        for emp_info in EMPRESAS_DATA:
            empresa = models.Empresa(nombre=emp_info["nombre"])
            db.add(empresa)
            db.flush()  # Obtiene empresa.id antes del commit

            suscripcion = models.Suscripcion(
                empresa_id=empresa.id,
                plan=emp_info["plan"],
                limite_licencias=emp_info["limite_licencias"],
            )
            db.add(suscripcion)

            slug = emp_info["nombre"].lower().replace(" ", "")
            usuarios_emp = []

            # Admin de empresa
            admin_emp = models.Usuario(
                nombre=f"Admin {emp_info['nombre']}",
                email=f"admin@{slug}.com",
                hashed_password=hash_demo,
                rol="admin_empresa",
                empresa_id=empresa.id,
            )
            db.add(admin_emp)
            usuarios_emp.append(admin_emp)

            # Trabajadores (dejamos 2 licencias libres para pruebas de alta en UI)
            num_trabajadores = max(4, emp_info["limite_licencias"] - 3)
            for i in range(1, num_trabajadores + 1):
                nombre_completo = f"{random.choice(NOMBRES)} {random.choice(APELLIDOS)}"
                trabajador = models.Usuario(
                    nombre=nombre_completo,
                    email=f"user{i}@{slug}.com",
                    hashed_password=hash_demo,
                    rol="trabajador",
                    empresa_id=empresa.id,
                )
                db.add(trabajador)
                usuarios_emp.append(trabajador)

            db.flush()
            empresas_creadas.append((empresa, emp_info["peso_actividad"]))
            usuarios_por_empresa[empresa.id] = usuarios_emp

        db.commit()
        print(f"Creadas {len(empresas_creadas)} empresas con sus suscripciones y usuarios.")

        # 3. Crear Catálogo de Juegos
        juegos_creados = []
        for j_info in JUEGOS_DATA:
            juego = models.Juego(
                titulo=j_info["titulo"],
                descripcion=j_info["descripcion"],
                categoria=j_info["categoria"],
            )
            db.add(juego)
            db.flush()
            juegos_creados.append((juego, j_info["dur_media"], j_info["peso"]))

        db.commit()
        print(f"Creados {len(juegos_creados)} títulos en el catálogo.")

        # 4. Generar 15.000 sesiones realistas en los últimos 180 días
        ahora = datetime.now(timezone.utc)
        total_sesiones = 15000
        sesiones_batch = []

        pesos_empresas = [e[1] for e in empresas_creadas]
        pesos_juegos = [j[2] for j in juegos_creados]

        for _ in range(total_sesiones):
            empresa, _ = random.choices(empresas_creadas, weights=pesos_empresas, k=1)[0]
            usuario = random.choice(usuarios_por_empresa[empresa.id])
            juego, dur_media, _ = random.choices(juegos_creados, weights=pesos_juegos, k=1)[0]

            # Distribución temporal con mayor peso en meses recientes (crecimiento de uso)
            dias_atras = int((random.random() ** 1.35) * 180)
            fecha_base = ahora - timedelta(days=dias_atras)

            # Repunte de actividad en fin de semana (viernes=4, sábado=5, domingo=6)
            if fecha_base.weekday() < 4 and random.random() < 0.35:
                fecha_base += timedelta(days=(4 - fecha_base.weekday()))

            # Hora habitual de juego (tarde/noche)
            hora = random.choices(
                population=list(range(24)),
                weights=[1, 1, 1, 1, 1, 1, 2, 3, 4, 5, 5, 6, 7, 7, 8, 9, 11, 14, 16, 18, 17, 14, 9, 4],
                k=1,
            )[0]
            minuto = random.randint(0, 59)
            fecha_inicio = fecha_base.replace(hour=hora, minute=minuto, second=random.randint(0, 59))

            # Duración realista centrada en la media del juego (mínimo 5 min)
            duracion = max(5, int(random.gauss(dur_media, dur_media * 0.35)))
            puntuacion = int(duracion * random.uniform(15, 45))

            sesiones_batch.append(
                models.SesionJuego(
                    usuario_id=usuario.id,
                    juego_id=juego.id,
                    empresa_id=empresa.id,
                    duracion_minutos=duracion,
                    puntuacion=puntuacion,
                    fecha_inicio=fecha_inicio,
                )
            )

        db.bulk_save_objects(sesiones_batch)
        db.commit()
        print(f"Insertadas {total_sesiones} sesiones históricas en PostgreSQL.")
        print("\nCredenciales de prueba listas:")
        print("  - Superadmin: admin@plataforma.com / admin123")
        print("  - Admin Empresa 1: admin@ubisoftbarcelona.com / 123456")
        print("  - Admin Empresa 2: admin@mercurysteam.com / 123456")

    finally:
        db.close()


if __name__ == "__main__":
    poblar_datos()