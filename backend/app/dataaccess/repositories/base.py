from sqlalchemy.ext.asyncio import AsyncSession


class BaseRepository:
    def __init__(self, db: AsyncSession):
        self.session = db

    async def release_connection(self) -> None:
        """Devuelve la conexión al pool; la sesión se puede seguir usando después.

        Se llama antes de esperar al LLM, que puede tardar minutos.
        """
        await self.session.close()
