from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, ForeignKey, DateTime
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

class Empresa(Base):
    __tablename__ = "empresas"
    
    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String, index=True)
    
    usuarios = relationship("Usuario", back_populates="empresa")
    suscripcion = relationship("Suscripcion", back_populates="empresa", uselist=False)
    sesiones = relationship("SesionJuego", back_populates="empresa")

class Usuario(Base):
    __tablename__ = "usuarios"
    
    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String)
    email = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    rol = Column(String)
    empresa_id = Column(Integer, ForeignKey("empresas.id"), nullable=True)

    empresa = relationship("Empresa", back_populates="usuarios")
    sesiones = relationship("SesionJuego", back_populates="usuario")

class Suscripcion(Base):
    __tablename__ = "suscripciones"
    
    id = Column(Integer, primary_key=True, index=True)
    empresa_id = Column(Integer, ForeignKey("empresas.id"), unique=True)
    plan = Column(String)
    limite_licencias = Column(Integer, default=10)
    
    empresa = relationship("Empresa", back_populates="suscripcion")

class Juego(Base):
    __tablename__ = "juegos"

    id = Column(Integer, primary_key=True, index=True)
    titulo = Column(String, index=True)
    descripcion = Column(String, nullable=True)
    categoria = Column(String, default="General")

    sesiones = relationship("SesionJuego", back_populates="juego")
    
class SesionJuego(Base):
    __tablename__ = "sesiones_juego"

    id = Column(Integer, primary_key=True, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    juego_id = Column(Integer, ForeignKey("juegos.id"), nullable=False)
    empresa_id = Column(Integer, ForeignKey("empresas.id"), nullable=True)
    duracion_minutos = Column(Integer, nullable=False)
    puntuacion = Column(Integer, default=0)
    fecha_inicio = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    usuario = relationship("Usuario", back_populates="sesiones")
    juego = relationship("Juego", back_populates="sesiones")
    empresa = relationship("Empresa", back_populates="sesiones")