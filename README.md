# Mi Notebook

RAG personal para documentos (incluidos manuscritos escaneados) y páginas web.

## Uso diario

```bash
docker compose up -d --wait   # encender
uv run uvicorn app.main:app --reload   # API en http://127.0.0.1:8000/docs
docker compose ps             # ver estado
docker compose logs archivos  # ver mensajes de un servicio
docker compose down           # apagar (los datos se conservan)
```

**Cuidado:** `docker compose down -v` borra también los volúmenes, es decir, todos tus datos.

Si los volúmenes ya existían, los `.sql` nuevos se aplican a mano (una sola vez cada uno):

```bash
docker compose exec -T db psql -v ON_ERROR_STOP=1 -1 -U notebook -d notebook < sql/ARCHIVO.sql
```

## Etapas

- [x] 1. Almacenamiento y base de datos
- [x] 2. Subir documentos y extraer texto (OCR con Gemini)
- [ ] 3. Páginas web por enlace
- [ ] 4. Embeddings y búsqueda
- [ ] 5. Respuestas con citas
- [ ] 6. Interfaz
