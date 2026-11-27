# Política local de privacidad y seguridad — Daikoku

## Alcance

Esta política describe el prototipo local y sus límites observados. No constituye una certificación ni una garantía para despliegue público. Antes de admitir usuarios externos, realizar una revisión de seguridad y definir responsable, alcance, retención y respuesta a incidentes.

## Datos y persistencia

- El agente procesa preguntas, fragmentos recuperados, historial activo y metadata necesaria para la sesión y la trazabilidad.
- Los índices creados por cargas de Gradio se mantienen en memoria y se asocian al `session_id`; se pierden al reiniciar el proceso.
- Historiales y trazas pueden persistirse en los volúmenes configurados. Evita registrar documentos completos, preguntas sensibles, claves y tokens.
- El corpus global de ejemplo debe limitarse a material permitido para distribución.
- El dashboard diferencia estado operativo reciente de métricas guardadas de evaluaciones; no presenta series ni trazas acumuladas.

## Aislamiento y autorización

La API actual emplea un token compartido y acepta un `session_id` del cliente. El identificador no autentica al usuario ni prueba que sea dueño de la sesión. Por tanto, la separación por sesión reduce mezclas accidentales, pero **no equivale a aislamiento de seguridad multiusuario**. No publicar como servicio compartido hasta implementar identidad, autorización por propietario de sesión y pruebas negativas de acceso cruzado.

MCP expone herramientas de lectura; no agregar mutaciones sin autorización explícita, validación, aprobación humana y justificación.

## Controles implementados y límites

El código incluye controles de sanitización/redacción de PII y secretos, detección de prompt injection, validación de estado y salida, política de herramientas, límites y fallback. Las pruebas de fases 10 y 14 son simulaciones locales; no evalúan todos los ataques posibles ni sustituyen pentesting externo.

| Riesgo | Control existente | Límite pendiente |
|---|---|---|
| Prompt injection en entradas/contexto | Detección y sanitización en el flujo | Cobertura parcial; requiere pruebas adicionales y revisión |
| Datos personales o secretos en logs | Redacción y minimización | No compartir logs/trazas sin revisar |
| Proveedor externo no disponible | Errores observables y fallback | Cuota, permiso y servicio deben verificarse aparte |
| Acceso a sesión ajena en API | Token compartido y validaciones actuales | Falta identidad y autorización de propiedad de sesión |
| Modelo o dependencia vulnerable | Dependencias declaradas y pruebas del proyecto | Auditoría de supply-chain y actualización periódica antes de release |
| Exposición pública | Stack local con configuración de desarrollo | TLS, secretos administrados, hardening y monitoreo externo pendientes |

## Uso responsable

- Las respuestas deben citar evidencia disponible y declarar cuando no sea suficiente.
- No ejecutar texto generado como comando ni convertirlo automáticamente en una acción externa.
- Revisar las fuentes originales antes de utilizar respuestas en trabajos académicos o decisiones importantes.
- No enviar documentos personales o sensibles a proveedores externos sin autorización y evaluación de privacidad.
- Red Team–Blue Team se limita a activos propios/locales, casos simulados y criterios de parada; no ejecutar pruebas contra sistemas reales sin autorización explícita.

## Credenciales

Mantén `.env` fuera de Git y nunca copies claves a capturas, prompts, informes o logs. Ollama local no requiere una API key. Mistral y los tokens API/MCP son credenciales separadas y deben tener permisos mínimos. Si una clave se expone, revócala en el proveedor y registra el resultado sin incluir su valor. El repositorio no puede revocar credenciales externas.
