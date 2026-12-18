"""Comprueba la base de datos, el servidor de archivos y la persistencia.

uv run python -m scripts.probar_etapa1 guardar
docker compose down && docker compose up -d --wait
uv run python -m scripts.probar_etapa1 verificar   (comprueba y limpia)
"""

import sys

from app import almacenamiento
from app.base_datos import conectar

CLAVE = "pruebas/hola.txt"
CONTENIDO = "¡Hola! Este archivo debe sobrevivir a un reinicio.".encode()
NOMBRE = "__prueba_etapa1__"


def guardar() -> None:
    almacenamiento.preparar_bucket()
    almacenamiento.guardar(CLAVE, CONTENIDO, "text/plain")
    with conectar() as db:
        # %s evita la inyección SQL: nunca armes consultas pegando textos.
        db.execute("INSERT INTO cuadernos (nombre) VALUES (%s)", (NOMBRE,))
    print("OK: guardados un archivo y un cuaderno de prueba")


def verificar() -> None:
    if almacenamiento.leer(CLAVE) != CONTENIDO:
        sys.exit("ERROR: el archivo no coincide")
    with conectar() as db:
        borrados = db.execute(
            "DELETE FROM cuadernos WHERE nombre = %s", (NOMBRE,)
        ).rowcount
    if borrados == 0:
        sys.exit("ERROR: el cuaderno no existe; ejecuta antes 'guardar'")
    almacenamiento.borrar(CLAVE)
    print("OK: los datos persistieron; prueba limpiada")


if __name__ == "__main__":
    acciones = {"guardar": guardar, "verificar": verificar}
    if len(sys.argv) != 2 or sys.argv[1] not in acciones:
        sys.exit("Uso: python -m scripts.probar_etapa1 guardar|verificar")
    acciones[sys.argv[1]]()
