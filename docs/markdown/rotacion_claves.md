# Procedimiento de rotación de credenciales externas

## Credenciales dentro del alcance

- `MISTRAL_API_KEY`: acceso opcional al proveedor secundario Mistral.
- `DAIKOKU_API_TOKEN` y `DAIKOKU_MCP_ADMIN_TOKEN`: control de acceso local a API/MCP según la configuración.
- Otras credenciales externas solo si el código o entorno efectivamente las utiliza.

Ollama local no necesita API key. Gemini fue retirado del runtime actual; cualquier nota de Google/Gemini es histórica y no describe el proveedor activo.

## Procedimiento

1. Identificar qué credencial pudo exponerse, sin copiarla a tickets, logs ni comandos.
2. Revocarla en el panel o sistema de origen; emitir un reemplazo con privilegios mínimos.
3. Guardar el reemplazo únicamente en un gestor de secretos o `.env` excluido de Git.
4. Reiniciar los servicios afectados y comprobar una llamada controlada. Registrar solo proveedor, fecha y resultado/error.
5. Revisar Git, logs, capturas y archivos compartidos para evitar volver a distribuir el valor antiguo.
6. Confirmar por separado que la credencial anterior quedó revocada y que la nueva funciona.

Una clave presente en el entorno solo indica configuración: no confirma permisos, saldo, cuota ni disponibilidad del proveedor. HTTP 402/403/429 requieren revisar la cuenta y límites aplicables.

## Estado conocido y límite de verificación

El registro del 2026-11-24 menciona que el usuario confirmó la revocación de claves antiguas de Google. Ese registro es histórico y no prueba el estado de las credenciales Mistral o Daikoku actuales. La rotación/revocación externa no puede ejecutarse ni confirmarse desde este repositorio; debe hacerla el titular desde el proveedor.
