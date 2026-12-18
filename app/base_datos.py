"""Conexión a PostgreSQL."""

import psycopg
from psycopg.rows import dict_row

from app.config import config


def conectar() -> psycopg.Connection:
    """Abre una conexión. Úsala con `with`: confirma los cambios al terminar
    o los deshace si ocurre un error, y después cierra la conexión."""
    return psycopg.connect(
        host=config.postgres_host,
        port=config.postgres_port,
        user=config.postgres_user,
        password=config.postgres_password,
        dbname=config.postgres_db,
        row_factory=dict_row,  # filas como diccionarios: fila["nombre"]
    )
