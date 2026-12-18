"""API web: las direcciones que podrá llamar la interfaz.

Encender:  uv run uvicorn app.main:app --reload
Probar:    http://127.0.0.1:8000/docs
"""

from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, FastAPI, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field

from app import almacenamiento, fuentes
from app.base_datos import conectar
from app.config import config
from app.extraccion import detectar_tipo


@asynccontextmanager
async def al_iniciar(_: FastAPI):
    almacenamiento.preparar_bucket()
    fuentes.marcar_interrumpidas()
    yield  # aquí la aplicación queda funcionando


app = FastAPI(title="Mi Notebook", lifespan=al_iniciar)


class CuadernoNuevo(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)


@app.post("/cuadernos", status_code=201)
def crear_cuaderno(datos: CuadernoNuevo):
    with conectar() as db:
        return db.execute(
            "INSERT INTO cuadernos (nombre) VALUES (%s) RETURNING *", (datos.nombre,)
        ).fetchone()


@app.get("/cuadernos")
def listar_cuadernos():
    with conectar() as db:
        return db.execute("SELECT * FROM cuadernos ORDER BY id").fetchall()


@app.get("/cuadernos/{cuaderno_id}/fuentes")
def listar_fuentes(cuaderno_id: int):
    with conectar() as db:
        return db.execute(
            """SELECT id, nombre, tipo, estado, error, creado_en
               FROM fuentes WHERE cuaderno_id = %s ORDER BY id""",
            (cuaderno_id,),
        ).fetchall()


# 202 = "recibido, aún trabajando": leer un escaneo puede tardar.
@app.post("/cuadernos/{cuaderno_id}/fuentes", status_code=202)
def subir_archivo(cuaderno_id: int, archivo: UploadFile, tareas: BackgroundTasks):
    with conectar() as db:
        if not db.execute(
            "SELECT 1 FROM cuadernos WHERE id = %s", (cuaderno_id,)
        ).fetchone():
            raise HTTPException(404, "Ese cuaderno no existe")

    limite = config.max_mb * 1024 * 1024
    contenido = archivo.file.read(limite + 1)
    if len(contenido) > limite:
        raise HTTPException(413, f"El archivo supera {config.max_mb} MB")
    tipo_mime = detectar_tipo(contenido)
    if tipo_mime is None:
        raise HTTPException(415, "Solo se aceptan PDF, JPG y PNG")

    fuente = fuentes.crear(
        cuaderno_id, archivo.filename or "sin nombre", contenido, tipo_mime
    )
    tareas.add_task(fuentes.procesar, fuente["id"])
    return fuente


@app.get("/fuentes/{fuente_id}")
def ver_fuente(fuente_id: int):
    """Estado de la fuente y su texto, página por página."""
    with conectar() as db:
        fuente = db.execute(
            "SELECT id, nombre, estado, error FROM fuentes WHERE id = %s", (fuente_id,)
        ).fetchone()
        if fuente is None:
            raise HTTPException(404, "Esa fuente no existe")
        fuente["paginas"] = db.execute(
            """SELECT numero, metodo, texto FROM paginas
               WHERE fuente_id = %s ORDER BY numero""",
            (fuente_id,),
        ).fetchall()
    return fuente


@app.get("/fuentes/{fuente_id}/original")
def ver_original(fuente_id: int):
    with conectar() as db:
        fuente = db.execute(
            "SELECT clave_s3, tipo_mime FROM fuentes WHERE id = %s", (fuente_id,)
        ).fetchone()
    if fuente is None:
        raise HTTPException(404, "Esa fuente no existe")
    return Response(
        almacenamiento.leer(fuente["clave_s3"]), media_type=fuente["tipo_mime"]
    )


@app.post("/fuentes/{fuente_id}/reintentar", status_code=202)
def reintentar(fuente_id: int, tareas: BackgroundTasks):
    """Continúa una fuente que falló, desde la página donde quedó."""
    with conectar() as db:
        fuente = db.execute(
            """UPDATE fuentes SET estado = 'pendiente', error = NULL
               WHERE id = %s AND estado = 'error'
               RETURNING id, nombre, estado""",
            (fuente_id,),
        ).fetchone()
    if fuente is None:
        raise HTTPException(409, "Solo se puede reintentar una fuente con error")
    tareas.add_task(fuentes.procesar, fuente_id)
    return fuente


@app.delete("/fuentes/{fuente_id}", status_code=204)
def borrar_fuente(fuente_id: int):
    if not fuentes.borrar(fuente_id):
        raise HTTPException(404, "Esa fuente no existe")
