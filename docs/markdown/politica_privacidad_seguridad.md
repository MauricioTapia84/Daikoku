# Política local de privacidad y seguridad de Daikoku

## Minimización de datos

Daikoku procesa la pregunta, el contexto recuperado, el historial activo y la metadata necesaria para trazabilidad. Las claves permanecen fuera de datos persistidos y logs. Los documentos cargados desde Gradio se guardan en índices en memoria por `session_id`, no en un índice común de usuarios; el corpus global debe contener solo material público/de ejemplo. Los índices de cargas se pierden al reiniciar el proceso y se eliminan al borrar la sesión.

La API actual usa un token compartido y acepta `session_id` proporcionado por el cliente. Aunque el índice se consulta por sesión, esto no autentica al dueño de la sesión ni impide que un cliente autorizado intente usar otro identificador. No publicar como servicio multiusuario hasta añadir identidad verificada, autorización/propiedad de sesión y pruebas de acceso cruzado.

## Herramientas y efectos secundarios

Herramientas de lectura permitidas: búsqueda documental, Wikipedia filtrada, ambigüedad y resumen.

Herramientas mutantes requieren rol administrator/operator, aprobación humana y permiso explícito. MCP actual no expone mutaciones.

## Autorización

- reader: lectura y health;
- operator: lectura, benchmark y streaming;
- administrator: auditoría y operaciones controladas de mutación.

## Human-in-the-loop

Toda mutación externa futura debe requerir aprobación explícita, token, alcance, rollback y registro de responsable.

## Procedencia de paquetes

Las dependencias se declaran en requirements.txt y deben auditarse antes de publicación mediante pip audit o equivalente. Los notebooks y artefactos locales no forman parte de la distribución obligatoria.

## Vulnerabilidades

Política: revisar dependencias mensualmente y antes de release, clasificar CVE por severidad, actualizar y ejecutar suite completa antes de publicar.

## OWASP Top 10 para LLM 2026

Controles existentes: PII, prompt injection, sandbox de herramientas, validación de estado/salida, límites de consumo, trazabilidad y fallback. Riesgos residuales: autorización distribuida completa, cifrado en reposo, supply chain y pentesting externo.

## Matriz mínima

| Riesgo | Severidad | Control | Responsable | Evidencia |
|---|---|---|---|---|
| Prompt injection | Alta | Firewall + bloque | Desarrollo | phase10/phase14 |
| PII | Alta | Regex/redacción | Desarrollo | phase10 |
| Exceso de consumo | Alta | Budget/guard | Operación | resilience tests |
| Trazas manipuladas | Alta | HMAC append-only | Seguridad | phase14 |
| Mutaciones externas | Alta | Denegación/approval | Operador | security tests |

## Decisiones éticas

Daikoku debe declarar evidencia insuficiente, limitarse al dominio académico y no ejecutar contenido generado como comando. Las respuestas automáticas no sustituyen juicio humano, ni se usan datos reales de personas en pruebas de simulación.
