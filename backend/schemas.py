from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr
from typing import Optional

#EMPRESAS
class EmpresaBase(BaseModel):
    nombre: str

class EmpresaCreate(EmpresaBase):
    pass

class Empresa(EmpresaBase):
    id: int
    model_config = ConfigDict(from_attributes=True)

#USUARIOS
class UsuarioBase(BaseModel):
    nombre: str
    email: EmailStr
    rol: str
    empresa_id: int | None = None

class UsuarioCreate(UsuarioBase):
    password: str

class Usuario(UsuarioBase):
    id: int
    model_config = ConfigDict(from_attributes=True)

#SUSCRIPCIONES 
class SuscripcionBase(BaseModel):
    plan: str
    limite_licencias: int

class SuscripcionCreate(SuscripcionBase):
    empresa_id: int

class Suscripcion(SuscripcionBase):
    id: int
    empresa_id: int
    model_config = ConfigDict(from_attributes=True)

# JUEGOS
class JuegoBase(BaseModel):
    titulo: str
    descripcion: str | None = None
    categoria: str = "General"

class JuegoCreate(JuegoBase):
    pass

class Juego(JuegoBase):
    id: int
    model_config = ConfigDict(from_attributes=True)

# Gestión de empresas y licencias
class EmpresaUsuarioCreate(BaseModel):
    nombre: str
    email: EmailStr
    password: str
    rol: str = "trabajador"

class EmpresaResumen(BaseModel):
    id: int
    nombre: str
    plan: str | None = None
    limite_licencias: int = 0
    licencias_ocupadas: int = 0
    licencias_disponibles: int = 0
    usuarios: list[Usuario] = []

# SESIONES DE JUEGO (TELEMETRÍA)
class SesionJuegoCreate(BaseModel):
    juego_id: int
    duracion_minutos: int
    puntuacion: int = 0

class SesionJuego(BaseModel):
    id: int
    usuario_id: int
    juego_id: int
    empresa_id: int | None = None
    duracion_minutos: int
    puntuacion: int
    fecha_inicio: datetime
    juego: Juego | None = None
    model_config = ConfigDict(from_attributes=True)

class MetabaseEmbedResponse(BaseModel):
    token: str
    iframe_url: str
    empresa_id_filtrada: Optional[int] = None
    es_global: bool