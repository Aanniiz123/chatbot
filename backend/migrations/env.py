import os
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from dotenv import load_dotenv
from sqlalchemy import engine_from_config, pool
from sqlalchemy.engine import make_url

from app.models.model import ChatMessageRecord, ChatThread, User
from core.base import Base



config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

database_url = os.getenv("DATABASE_URL")
if not database_url:
    raise RuntimeError("DATABASE_URL is missing from the environment or backend/.env.")

parsed_database_url = make_url(database_url)
if parsed_database_url.drivername in {"postgres", "postgresql"}:
    parsed_database_url = parsed_database_url.set(drivername="postgresql+psycopg")
elif parsed_database_url.drivername != "postgresql+psycopg":
    raise RuntimeError("DATABASE_URL must use PostgreSQL with the psycopg driver.")

config.set_main_option(
    "sqlalchemy.url",
    parsed_database_url.render_as_string(hide_password=False).replace("%", "%%"),
)

target_metadata = Base.metadata
_ = (ChatMessageRecord, ChatThread, User)


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
