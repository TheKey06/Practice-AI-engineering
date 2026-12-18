-- Activa el tipo de dato "vector" (lo usaremos en la etapa 4).
CREATE EXTENSION IF NOT EXISTS vector;

-- Un cuaderno agrupa fuentes sobre un mismo tema.
CREATE TABLE cuadernos (
    id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre    TEXT NOT NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Una fuente es un archivo subido o una página web.
-- Aquí va su información; el archivo original vive en el servidor S3.
CREATE TABLE fuentes (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    cuaderno_id BIGINT NOT NULL REFERENCES cuadernos(id) ON DELETE CASCADE,
    tipo        TEXT NOT NULL CHECK (tipo IN ('archivo', 'web')),
    nombre      TEXT NOT NULL,
    url         TEXT,                 -- solo para páginas web
    clave_s3    TEXT NOT NULL UNIQUE, -- "ruta" del original en el servidor
    estado      TEXT NOT NULL DEFAULT 'pendiente'
                CHECK (estado IN ('pendiente', 'procesando', 'lista', 'error')),
    texto       TEXT,                 -- texto extraído (etapa 2)
    error       TEXT,                 -- motivo, si el procesamiento falla
    creado_en   TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (tipo <> 'web' OR url IS NOT NULL)
);

CREATE INDEX ON fuentes (cuaderno_id);
