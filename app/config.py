"""Lee la configuración del archivo .env y la valida al arrancar."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    # Cada atributo se llena con la variable del mismo nombre en .env
    # (postgres_user <- POSTGRES_USER). Si falta una obligatoria, da error.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_user: str
    postgres_password: str
    postgres_db: str
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5433

    s3_url: str = "http://127.0.0.1:8333"
    s3_access_key: str
    s3_secret_key: str
    s3_bucket: str = "documentos"

    gemini_api_key: str
    gemini_modelo: str = "gemini-3.8-flash"  # transcribe escaneos y manuscritos

    max_mb: int = 50  # tamaño máximo de un archivo


config = Config()
