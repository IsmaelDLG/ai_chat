import ssl
from collections.abc import AsyncGenerator
from typing import Any

from sqlalchemy import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import Settings, get_settings

settings = get_settings()


def build_database_url(settings: Settings) -> URL:
    # Usuario y contraseña se asignan aparte para admitir caracteres como @ : / %
    return make_url(f"postgresql+asyncpg://{settings.db_host}/{settings.db_name}").set(
        username=settings.db_user, password=settings.db_password
    )


def build_connect_args(settings: Settings) -> dict[str, Any]:
    if not settings.db_ssl_verify:
        return {}
    # Valida la cadena con las CA del sistema y que el nombre coincida con el host
    return {"ssl": ssl.create_default_context()}


DATABASE_URL = build_database_url(settings)
CONNECT_ARGS = build_connect_args(settings)

# 1. Motor asíncrono
engine = create_async_engine(DATABASE_URL, connect_args=CONNECT_ARGS, echo=False)

# 2. Creador de sesiones asíncronas
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


# 3. Base declarativa (Sintaxis moderna de SQLAlchemy 2.0)
class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
