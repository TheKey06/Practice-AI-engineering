-- Texto extraído, una fila por página: así las citas podrán indicar el número.
CREATE TABLE paginas (
    fuente_id BIGINT NOT NULL REFERENCES fuentes(id) ON DELETE CASCADE,
    numero    INT NOT NULL CHECK (numero > 0),
    texto     TEXT NOT NULL,
    metodo    TEXT NOT NULL CHECK (metodo IN ('digital', 'gemini')),
    PRIMARY KEY (fuente_id, numero)
);

-- El texto completo ya no va en "fuentes": estaría duplicado.
ALTER TABLE fuentes DROP COLUMN texto;
ALTER TABLE fuentes ADD COLUMN tipo_mime TEXT NOT NULL; -- p. ej. application/pdf
