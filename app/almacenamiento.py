"""Guarda y recupera archivos del servidor S3.

El resto del proyecto usa estas funciones sin saber qué servidor hay detrás.
Un "bucket" es como una carpeta raíz; la "clave" es la ruta del archivo en él.
"""

import boto3
from botocore.exceptions import ClientError

from app.config import config

s3 = boto3.client(
    "s3",
    endpoint_url=config.s3_url,  # sin esto, boto3 se conectaría a Amazon
    aws_access_key_id=config.s3_access_key,
    aws_secret_access_key=config.s3_secret_key,
    region_name="us-east-1",  # obligatorio para boto3; en local no influye
)


def preparar_bucket() -> None:
    """Crea el bucket si todavía no existe."""
    try:
        s3.head_bucket(Bucket=config.s3_bucket)
    except ClientError as error:
        if error.response["Error"]["Code"] not in ("404", "NoSuchBucket"):
            raise  # otro problema (p. ej. claves incorrectas): no ocultarlo
        s3.create_bucket(Bucket=config.s3_bucket)


def guardar(clave: str, contenido: bytes, tipo_mime: str) -> None:
    s3.put_object(
        Bucket=config.s3_bucket, Key=clave, Body=contenido, ContentType=tipo_mime
    )


def leer(clave: str) -> bytes:
    return s3.get_object(Bucket=config.s3_bucket, Key=clave)["Body"].read()


def borrar(clave: str) -> None:
    s3.delete_object(Bucket=config.s3_bucket, Key=clave)
