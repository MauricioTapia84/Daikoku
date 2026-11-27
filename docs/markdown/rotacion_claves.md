# Procedimiento de rotación de claves externas

## Alcance

Este procedimiento es obligatorio para GOOGLE_API_KEY, MISTRAL_API_KEY, DAIKOKU_API_TOKEN y cualquier token MCP/LangSmith/Langfuse.

## Pasos

1. Revocar la clave antigua en el proveedor externo.
2. Crear una clave nueva con permisos mínimos.
3. Guardarla únicamente en el secret manager o `.env` local excluido de Git.
4. Reiniciar los servicios Docker sin incluir secretos en comandos/logs.
5. Validar una llamada controlada y registrar solo estado, no clave.
6. Confirmar que logs, terminales, imágenes y historial Git no contienen la clave antigua.
7. Documentar fecha, responsable, proveedor y resultado.

## Verificación local

Daikoku mantiene `.env` excluido de Git y sanitiza claves en trazas. Una clave expuesta previamente debe considerarse comprometida hasta que el proveedor confirme revocación externa.

Este workspace no puede revocar una clave externa por sí mismo.

## Estado confirmado el 2026-11-24

- Revocación de claves antiguas de Google confirmada por el usuario.
- Las claves antiguas no deben volver a activarse.
- Las claves nuevas deben guardarse fuera de Git y verificarse con una llamada controlada.
