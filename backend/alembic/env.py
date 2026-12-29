from logging.config import fileConfig

from alembic import context
from app.core.config import get_settings
from app.db import models as _models  # noqa: F401
from app.db.base import APP_SCHEMA, Base
from sqlalchemy import engine_from_config, pool, text

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_database_urls() -> list[str]:
    """Resolve primary (Azure) and optional fallback (Supabase) URLs."""
    settings = get_settings()
    urls = settings.migration_database_urls
    if not urls:
        raise RuntimeError(
            "DATABASE_URL / AZURE_DATABASE_URL is not configured. "
            "Set it in backend/.env before running migrations."
        )
    return urls


def get_database_url() -> str:
    """Resolve the primary database URL from backend Settings."""
    return get_database_urls()[0]


def include_object(object_, name, type_, reflected, compare_to):  # type: ignore[no-untyped-def]
    """Restrict Alembic autogenerate to the dedicated application schema."""
    if type_ == "table":
        return object_.schema == APP_SCHEMA
    return True


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = get_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        include_schemas=True,
        include_object=include_object,
        version_table_schema=APP_SCHEMA,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode against primary and fallback databases."""
    section = config.get_section(config.config_ini_section, {})
    for database_url in get_database_urls():
        section["sqlalchemy.url"] = database_url
        connectable = engine_from_config(
            section,
            prefix="sqlalchemy.",
            poolclass=pool.NullPool,
        )
        with connectable.connect() as connection:
            connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {APP_SCHEMA}"))
            connection.commit()
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
                include_schemas=True,
                include_object=include_object,
                version_table_schema=APP_SCHEMA,
            )
            with context.begin_transaction():
                context.run_migrations()
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
