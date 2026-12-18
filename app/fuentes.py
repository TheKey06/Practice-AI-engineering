"""Ciclo de vida de una fuente: crear, procesar y borrar."""

import logging
from threading import Lock
from uuid import uuid4

from psycopg.errors import ForeignKeyViolation

from app import almacenamiento
from app.base_datos import conectar
from app.extraccion import extraer

registro = logging.getLogger("uvicorn.error")

# La librería de PDF no admite varios hilos a la vez: procesamos de uno en uno.
turno = Lock()


def crear(cuaderno_id: int, nombre: str, contenido: bytes, tipo_mime: str) -> dict:
    """Guarda el original y lo registra como 'pendiente'."""
    # Un identificador único evita que dos "tarea.pdf" se sobrescriban.
    clave = f"cuadernos/{cuaderno_id}/{uuid4()}"
    almacenamiento.guardar(clave, contenido, tipo_mime)
    try:
        with conectar() as db:
            return db.execute(
                """INSERT INTO fuentes (cuaderno_id, tipo, nombre, clave_s3, tipo_mime)
                   VALUES (%s, 'archivo', %s, %s, %s)
                   RETURNING id, nombre, estado""",
                (cuaderno_id, nombre, clave, tipo_mime),
            ).fetchone()
    except Exception:
        almacenamiento.borrar(clave)  # no dejar un archivo sin registro
        raise


def procesar(fuente_id: int) -> None:
    """Extrae el texto. Corre en segundo plano, después de responder."""
    with turno:
        with conectar() as db:
            fuente = db.execute(
                """UPDATE fuentes SET estado = 'procesando', error = NULL
                   WHERE id = %s RETURNING clave_s3, tipo_mime""",
                (fuente_id,),
            ).fetchone()
        if fuente is None:
            return  # la borraron mientras esperaba

        try:
            with conectar() as db:
                filas = db.execute(
                    "SELECT numero FROM paginas WHERE fuente_id = %s", (fuente_id,)
                ).fetchall()
            ya_hechas = {fila["numero"] for fila in filas}

            contenido = almacenamiento.leer(fuente["clave_s3"])
            for p in extraer(contenido, fuente["tipo_mime"], ya_hechas):
                # Cada página se confirma al terminarla: si la siguiente falla,
                # al reintentar no se vuelve a gastar cuota de Gemini en esta.
                with conectar() as db:
                    db.execute(
                        """INSERT INTO paginas (fuente_id, numero, texto, metodo)
                           VALUES (%s, %s, %s, %s)""",
                        # PostgreSQL no admite el carácter nulo en los textos.
                        (fuente_id, p.numero, p.texto.replace("\x00", ""), p.metodo),
                    )
            with conectar() as db:
                db.execute(
                    "UPDATE fuentes SET estado = 'lista' WHERE id = %s", (fuente_id,)
                )
        except ForeignKeyViolation:
            return  # la borraron mientras se procesaba
        except Exception as error:
            registro.exception("Falló la fuente %s", fuente_id)
            with conectar() as db:
                db.execute(
                    "UPDATE fuentes SET estado = 'error', error = %s WHERE id = %s",
                    (str(error)[:500], fuente_id),
                )


def borrar(fuente_id: int) -> bool:
    with conectar() as db:
        fuente = db.execute(
            "DELETE FROM fuentes WHERE id = %s RETURNING clave_s3", (fuente_id,)
        ).fetchone()  # sus páginas se borran solas (ON DELETE CASCADE)
    if fuente is None:
        return False
    almacenamiento.borrar(fuente["clave_s3"])
    return True


def marcar_interrumpidas() -> None:
    """Si el programa se cerró a mitad de un trabajo, permite reintentarlo."""
    with conectar() as db:
        db.execute(
            """UPDATE fuentes SET estado = 'error',
                      error = 'Se interrumpió el procesamiento; reinténtalo'
               WHERE estado IN ('pendiente', 'procesando')"""
        )
