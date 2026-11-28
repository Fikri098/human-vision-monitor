from __future__ import with_statement
import os
import sys

# Ensure the project root is on the path so `app` can be imported
sys.path.insert(0, os.getcwd())

from alembic import context
from sqlalchemy import engine_from_config, pool
from logging.config import fileConfig

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
from app.db.models import Base as BaseModel

target_metadata = BaseModel.metadata


def run_migrations_offline():
    """Run migrations in 'offline mode'.
    This is useful to generate SQL scripts without
    needing a connection to the database.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    """Run migrations in 'online mode'.
    In this scenario we need to create an Engine
    and associate a connection with the migration context.
    """
    # DATABASE_URL mengesampingkan nilai di alembic.ini agar migrasi dan
    # engine aplikasi selalu menunjuk database yang sama.
    section = config.get_section(config.config_ini_section) or {}
    url_dari_env = os.getenv("DATABASE_URL")
    if url_dari_env:
        section["sqlalchemy.url"] = url_dari_env

    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
