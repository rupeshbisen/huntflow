import asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from backend.app.core.config import settings
from backend.app.models import Base

async def init_database():
    print(f"Connecting to database: {settings.DATABASE_URL}...")
    engine = create_async_engine(settings.DATABASE_URL, echo=True)

    async with engine.begin() as conn:
        print("Ensuring pgvector extension is enabled...")
        try:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
            await conn.execute(text('CREATE EXTENSION IF NOT EXISTS "uuid-ossp";'))
        except Exception as e:
            print(f"Notice enabling extension: {e}")

        print("Creating all database tables (models)...")
        await conn.run_sync(Base.metadata.create_all)
        print("✅ Database tables created successfully!")

    await engine.dispose()

if __name__ == "__main__":
    asyncio.run(init_database())
