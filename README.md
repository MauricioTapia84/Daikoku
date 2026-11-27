# Daikoku

## Estado actual verificado

La versión local incluye flujo RAG con LangGraph, memoria SQLite, FastAPI/SSE, MCP read-only, dashboards Streamlit/HTML y despliegue Docker reproducible.

La verificación del rebuild del 27 de noviembre dejó los seis servicios principales activos y sanos. Los endpoints locales respondieron: Gradio `7860`, API `8000`, Streamlit `8501` y dashboard HTML `8080`; Ollama conservaba el modelo `qwen3:4b`. Esto confirma disponibilidad de los contenedores, no una inferencia nueva exitosa. Ambos dashboards separan la salud HTTP/API, la configuración de proveedores, sus últimos resultados con timestamp y los benchmarks históricos.

Validación local:

```powershell
docker compose config --quiet
docker compose up -d --build
python -m unittest tests.test_daikoku -q
```

La suite principal contiene 124 pruebas; ejecutar de nuevo para confirmar el estado del código actual. Evidencia HTTP/UI histórica: `docs/data/evidence/captures/docker_http_evidence.json` y `docs/data/evidence/captures/ui_evidence.json`.

Resultados de proveedor registrados antes del último rebuild: Ollama agotó un timeout de 120 s y Mistral respondió HTTP 402; Gemini es un estado histórico. El modelo está instalado, pero falta comprobar una inferencia Ollama posterior al rebuild. También están pendientes la disponibilidad/cuota Mistral, la revocación externa de credenciales históricas, el video final y la firma institucional.

La documentación está ordenada por tipo de archivo en [docs/README.md](docs/README.md).

---

## Descripción general

Daikoku es un asistente académico inteligente orientado a responder preguntas sobre documentos propios del usuario, combinando recuperación semántica local, memoria contextual y contexto externo. La idea principal es permitir que un estudiante, investigador o docente consulte material académico sin tener que revisar manualmente todo el contenido de un archivo largo.

Este proyecto se define como un caso de uso académico y documental: asistente de consulta para material universitario, apuntes, resúmenes, bibliografía y documentos de estudio. La intención del sistema es apoyar la comprensión del contenido, no reemplazar la lectura crítica de la fuente original.

El sistema integra varias capas:

- ingreso de documentos y textos
- extracción y normalización de contenido
- almacenamiento vectorial local con metadata documental enriquecida
- recuperación por similitud semántica
- orquestación con LangGraph
- memoria de sesión por conversación
- resumen persistente para memoria a largo plazo
- trazabilidad y auditoría del flujo
- respuesta final contextualizada

En su versión actual, el proyecto funciona como un agente RAG (Retrieval-Augmented Generation) con router, recuperación local, recuperación externa y finalización de la respuesta. Este enfoque lo acerca a un patrón de agente profesional con flujo estructurado y decisiones explícitas.

## Estado actual y siguiente paso

La implementación ya consolidó los componentes clave del flujo académico del agente: estado formal con validación, memoria por sesión, router y finalizer, recuperación local y externa, trazabilidad por evento y métricas básicas de calidad de recuperación. Además, el proyecto incorporó la validación de flujo más precisa para rutas externas válidas y un ajuste explícito del finalizador para que la respuesta final esté apoyada por evidencia documental y por el dominio académico definido.

En este momento, el proyecto ya tiene una política de backend definida:

- FAISS se usa como backend vectorial principal cuando está disponible
- Chroma queda como alternativa opcional o experimental
- el backend activo se expone en metadata y observabilidad
- la capa local mantiene un fallback robusto basado en similitud semántica y solapamiento léxico
- la respuesta final incorpora evidencia recuperada y un dominio documental más preciso

El bloque actual de mejora técnica es el benchmark formal y la observabilidad de producción: se requiere comparar resultados por backend, top_k, chunk_size y latencia, y mantener una trazabilidad más formal de cada ejecución del flujo.

En esta etapa, la prioridad es cerrar la madurez operativa del sistema con medición de calidad, métricas reproducibles y validación del comportamiento real del agente bajo distintos escenarios académicos.

---

## Arquitectura formal del agente

La implementación actual está pensada para acercarse a la estructura de un sistema de agentes académico y reproducible, con separación clara entre componentes:

### 1. Estado del grafo

El estado del agente queda definido en `AgentState`, con validación estricta y campos operativos para:

- pregunta del usuario
- ruta seleccionada por el router
- contexto local y externo
- historial de conversación
- resumen de memoria persistente
- `trace_id` para trazabilidad
- `metadata` del flujo de ejecución

Esto formaliza el flujo para que cada nodo reciba un contrato conocido y no dependa de datos inconsistentes.

### 2. Memoria de corto plazo (STM)

La `ShortTermMemory` mantiene el historial reciente de la sesión y evita que la conversación crezca sin control. La memoria activa conserva la continuidad del diálogo más inmediato.

### 3. Memoria de largo plazo (LTM)

La `LongTermMemory` sintetiza el historial pasado en un resumen compacto, lo que permite conservar el contexto conceptual sin saturar la ventana de trabajo del agente. Esto aproxima el comportamiento de una memoria persistente y resumida, muy cercana a la lógica de un sistema más formal y académico.

### 4. Índice vectorial local

El almacenamiento vectorial local en `VectorStore` actúa como índice semántico de documentos. Se distingue claramente entre:

- texto documental original
- metadata asociada al documento
- relevancia calculada por similitud y solapamiento léxico
- resumen de la colección para auditoría y evaluación

Este patrón hace más explícito el modelo de recuperación.

### 5. Trazabilidad y auditoría

Cada decisión del grafo queda registrada en logs con eventos como:

- `router_decision`
- `local_retrieval`
- `external_retrieval`
- `finalizer_output`

Esto permite no solo ejecutar el agente, sino también explicarlo y revisarlo como un sistema observable y verificable.

---

## Diferencia entre routing, retrieval, memory y final answer

### Router

El router decide si la consulta debe dirigirse a contexto local o externo. Esta capa no responde la pregunta; solo elige la estrategia de recuperación más adecuada.

### Retrieval

La capa de recuperación obtiene documentos o fragmentos relevantes. Existen dos tipos principales:

- local: material documentado que ya ha sido ingestado
- externo: información complementaria, en este caso desde Wikipedia

Los documentos cargados se extraen e indexan en un índice asociado a la sesión de Gradio; las consultas posteriores recuperan solo documentos de esa sesión y el corpus global de ejemplo. La recuperación conserva fuente, fragmento y ubicación cuando el formato la proporciona. Si la evidencia local no alcanza el umbral de relevancia, el agente consulta Wikipedia en español y luego en inglés, identificándose con un `User-Agent`; Ollama genera la respuesta primero y Mistral se intenta como respaldo si está configurado. La respuesta muestra referencias y la API devuelve la lista de fuentes en `sources`.

### Memory

La memoria es la capa que preserva el hilo de la conversación. Tiene dos niveles:

- STM: historial acotado y reciente
- LTM: resumen persistente del contexto y las interacciones previas

### Final answer

El `finalizer` es quien sintetiza la respuesta final a partir del contexto recuperado y del estado validado. Su tarea es producir una respuesta útil, contextualizada y consistente con la sesión actual.

---

## Metadata documental enriquecida

Se ha reforzado el uso de metadata documental con campos como:

- `source`
- `title`
- `chunk_id`
- `document_type`
- `ingested_at`
- `location` cuando se puede identificar (página PDF, hoja/rango de filas, diapositiva o filas CSV)

Esto permite que cada fragmento tenga mejor trazabilidad, identificación y explicación dentro del flujo de recuperación semántica. En DOCX no se inventa una página: la paginación depende del renderizador y se conserva la referencia al archivo y al fragmento.

---

## Módulos principales del agente

El agente está dividido en cuatro bloques funcionales principales:

- `router`: toma la decisión inicial sobre si la consulta debe resolverse con contexto local o externo.
- `retrieve_context`: busca fragmentos relevantes en el corpus del usuario usando similitud semántica.
- `retrieve_external`: consulta una fuente externa, normalmente Wikipedia, para complementar la respuesta cuando la pregunta es conceptual o no está cubierta por el material local.
- `finalizer`: compone la respuesta final, persiste el historial y prepara la salida para el usuario.

Además, el sistema dispone de:

- `VectorStore`: índice local con embeddings y metadata enriquecida
- `AgentState`: estructura formal que valida el flujo entre nodos
- `ShortTermMemory`: historial reciente por sesión
- `LongTermMemory`: resumen persistente de la conversación
- `trace_id`: identificador de auditoría por ejecución
- `generate_answer`: función que compone la respuesta final con contexto recuperado
- `retrieval_mode` y `tool_name`: metadatos explícitos del camino elegido por el router
- `memory_summary`: resumen compacto de la conversación, separado de la memoria activa de corto plazo

---

## Flujo de ejecución

### 1. Carga de documentos

El usuario puede:

- añadir documentos al sistema mediante la API del agente
- usar la interfaz Gradio, pegar texto adicional o subir documentos académicos
- invocar `agent.ingest_file()` o `agent.ingest_files()` desde código

### 2. Recuperación local

Cuando el usuario hace una consulta, el sistema:

- transforma la pregunta en un vector
- compara la consulta contra los documentos ya indexados
- selecciona los fragmentos más relevantes

### 3. Enrutamiento

El agente decide si la consulta debe ir por:

- contexto local si hay documentos relevantes
- contexto externo si la pregunta es conceptual o no tiene correspondencia local

Esto se hace en el nodo `router` del grafo de LangGraph.

### 4. Recuperación externa

Si el sistema decide usar contexto externo, consulta la API de Wikipedia en español o inglés y extrae resúmenes breves relevantes para la consulta.

### 5. Finalización

El nodo `finalizer`:

- combina contexto interno + externo
- genera la respuesta final
- agrega la interacción al historial de la sesión
- persiste la memoria resumida y la traza de ejecución

---

## Caso de uso del proyecto

Daikoku está pensado como asistente académico para documentos de estudio, apuntes, textos de referencia y material docente. Su dominio principal es la consulta eficiente sobre documentación académica, no un dominio clínico o empresarial específico.

Esto es importante porque define una especialización real, aunque más general que el ejemplo del profesor: la intención del sistema es servir como agente de estudio y recuperación documental para escenarios universitarios y de investigación.

---

## Observabilidad y trazabilidad en producción

La arquitectura del sistema incluye trazas por evento para mantener observabilidad básica del flujo:

- decisión del router
- contexto local recuperado
- contexto externo recuperado
- finalización de respuesta
- persistencia de sesión

Estas trazas permiten auditar el comportamiento del agente sin necesidad de instrumentar todo el código a mano, y se vuelven útiles al comparar ejecuciones del mismo caso de uso en distintas sesiones.

---

## Evaluación formal de calidad de recuperación

La recuperación semántica debe evaluarse de forma sistemática. Para ello, el proyecto incorpora una mínima batería de validación de calidad a través de evaluaciones de consulta, con métricas como:

- `result_count`
- `top_score`
- `avg_score`
- `relevant`
- `index_summary`

La metodología es útil para comprobar si la recuperación está respondiendo efectivamente a la intención del usuario y si la colección local tiene suficiente calidad para sustentar la respuesta final.

---

## Cómo ejecutar el proyecto

### 1. Crear y activar el entorno virtual

Desde la raíz del proyecto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Si el terminal del editor está en modo Python/REPL y no reconoce comandos de shell, usa esta ruta alternativa desde Python:

```python
import subprocess
py = r"C:\Users\admin\Documents\GitHub\Daikoku\.venv\Scripts\python.exe"
subprocess.run([py, "-m", "pip", "install", "-r", "requirements.txt"], cwd=r"C:\Users\admin\Documents\GitHub\Daikoku")
```

### 2. Instalar dependencias

```powershell
pip install -r requirements.txt
```

### 3. Ejecutar la suite de pruebas

```powershell
python -m unittest tests.test_daikoku -q
```

Si el terminal del editor falla, usa esta ejecución desde Python:

```python
import subprocess
py = r"C:\Users\admin\Documents\GitHub\Daikoku\.venv\Scripts\python.exe"
subprocess.run([py, "-m", "unittest", "tests.test_daikoku", "-q"], cwd=r"C:\Users\admin\Documents\GitHub\Daikoku")
```

### 4. Ejecutar un ejemplo básico del agente

```python
from src.agente import DaikokuAgent

agent = DaikokuAgent()
agent.add_documents([
    "Neural networks learn patterns from data using layers and weights.",
    "Machine learning uses examples to detect patterns and make predictions.",
])

print(agent.answer("What are neural networks?", session_id="demo_session"))
```

### 5. Nota sobre el terminal en VS Code

Si el terminal activo del editor parece interpretar comandos como Python en vez de shell, se recomienda abrir una terminal nueva en PowerShell o ejecutar la misma lógica con `subprocess` desde Python. Esa ruta es más fiable en esta sesión.

---

## Diagrama del flujo general del sistema

```mermaid
flowchart TD
    A[Usuario pregunta] --> B[router]
    B --> C{¿Hay contexto local relevante?}
    C -->|Sí| D[retrieve_context]
    C -->|No| E[retrieve_external]
    D --> F[finalizer]
    E --> F
    F --> G[Respuesta final + memoria persistente + trazabilidad]
```

---

## Estructura del repositorio

```text
Daikoku/
├── README.md
├── requirements.txt
├── src/
│   ├── agente.py
│   ├── embeddings.py
│   ├── generacion.py
│   ├── ingesta.py
│   └── retrieval.py
├── tests/
│   ├── test_daikoku.py
│   └── ejemplos/
│       └── preguntas_prueba.txt
├── docs/
│   ├── benchmark_retrieval.md
│   ├── observabilidad_produccion.md
│   └── (material de apoyo del proyecto)
└── .venv/   (si se crea localmente)
```

---

## Validación y pruebas

La validación del sistema se realiza con pruebas unitarias y de integración automatizadas en `tests/test_daikoku.py`. Estas pruebas cubren el flujo completo del agente y sirven como evidencia de que cada componente funciona de forma consistente en condiciones reales.

### Benchmark formal y comparativo

El proyecto incluye evaluaciones comparativas para:

- backend activo: `compare_backends(...)`
- top_k: `compare_top_k(...)`
- tamaños de chunk: `compare_chunk_sizes(...)`
- consultas repetidas: `benchmark_retrieval(...)`

Estas comparaciones permiten medir calidad, latencia y estabilidad del índice con la misma batería de consultas del dominio académico.

### Observabilidad de producción

El flujo del agente registra trazas por sesión mediante `trace_id` y `session_id`, junto con eventos en cada nodo del grafo. Esto permite verificar la ruta elegida por el router, la fuente del contexto, la memoria usada y la respuesta final generada.

La documentación de observabilidad se encuentra en [docs/markdown/observabilidad_produccion.md](docs/markdown/observabilidad_produccion.md).

### Casos validados

---

## Objetivo del proyecto

El proyecto busca ayudar a usuarios a comprender documentos complejos mediante un asistente que:

- responde preguntas sobre documentos cargados
- identifica contenido relevante dentro del material
- recupera información complementaria desde Wikipedia cuando la consulta lo requiere
- mantiene historial de la conversación por sesión
- ofrece una interfaz simple para usar el sistema sin necesidad de programación

---

## Casos de uso

Daikoku es útil para:

- estudiantes revisando apuntes, PDFs o resúmenes
- docentes buscando conceptos clave en material de clase
- usuarios que quieren consultar información sin leer todo el documento
- prototipos académicos de sistemas de IA orientados a documentación

---

## Arquitectura del sistema

El proyecto está estructurado en capas funcionales:

1. Interfaz de usuario

   - Gradio
   - Permite enviar preguntas e interactuar con el agente
2. Capa de ingreso de información

   - Documentos y texto libre
   - Se almacenan y luego se indexan para recuperación
3. Capa de extracción y normalización

   - `src/ingesta.py`
   - Convierte textos de entrada en chunks procesables
4. Capa de embeddings y similitud

   - `src/embeddings.py`
   - Genera vectores de representación del texto
   - Calcula similitud por coseno
5. Capa de almacenamiento vectorial

   - `src/retrieval.py`
   - Mantiene una colección local de documentos con embeddings
   - Permite buscar el contenido más similar a una consulta
6. Capa de orquestación del agente

   - `src/agente.py`
   - Implementa un flujo con LangGraph
   - Tiene un router, recuperación local, recuperación externa y finalizer
7. Capa de generación de respuesta

   - `src/generacion.py`
   - Produce la respuesta final usando el contexto recuperado
8. Persistencia de sesión

   - Se guarda historial de conversación por `session_id`
   - Permite continuidad dentro de la misma sesión

---

## Flujo de ejecución

### 1. Carga de documentos

El usuario puede:

- añadir documentos al sistema mediante la API del agente
- usar la interfaz Gradio, pegar texto adicional o subir documentos académicos
- invocar `agent.ingest_file()` o `agent.ingest_files()` desde código

### 2. Recuperación local

Cuando el usuario hace una consulta, el sistema:

- transforma la pregunta en un vector
- compara la consulta contra los documentos ya indexados
- selecciona los fragmentos más relevantes

### 3. Enrutamiento

El agente decide si la consulta debe ir por:

- contexto local si hay documentos relevantes
- contexto externo si la pregunta es conceptual o no tiene correspondencia local

Esto se hace en el nodo `router` del grafo de LangGraph.

### 4. Recuperación externa

Si el sistema decide usar contexto externo, consulta la API de Wikipedia en español o inglés y extrae resúmenes breves relevantes para la consulta.

### 5. Finalización

El nodo `finalizer`:

- combina contexto interno + externo
- genera la respuesta final
- agrega la interacción al historial de la sesión
- persiste la memoria resumida y la traza de ejecución

---

## Módulos principales del agente

El agente está dividido en cuatro bloques funcionales principales:

- `router`: toma la decisión inicial sobre si la consulta debe resolverse con contexto local o externo.
- `retrieve_context`: busca fragments relevantes en el corpus del usuario usando similitud semántica.
- `retrieve_external`: consulta una fuente externa, normalmente Wikipedia, para complementar la respuesta cuando la pregunta es conceptual o no está cubierta por el material local.
- `finalizer`: compone la respuesta final, persiste el historial y prepara la salida para el usuario.

Además, el sistema dispone de:

- `VectorStore`: índice local con embeddings y metadata
- `AgentState`: estructura formal que valida el flujo entre nodos
- `session_memory`: historial persistente por `session_id`
- `generate_answer`: función que compone la respuesta final con contexto recuperado
- `retrieval_mode` y `tool_name`: metadatos explícitos del camino elegido por el router, para hacer el flujo más auditable
- `memory_summary`: resumen compacto de la conversación, separado de la memoria activa de corto plazo

La diferencia entre memoria activa y resumen persistente se hace explícita para alinear el proyecto con el enfoque académico del profesor: el historial corto conserva el hilo reciente, mientras que el resumen sirve como memoria de contexto más estable y compacta.

---

## Conceptos clave del sistema

### ¿Qué es un RAG?

Un RAG (Retrieval-Augmented Generation) es un patrón de IA en el que el modelo no responde solo desde su conocimiento interno, sino que primero recupera información relevante de una fuente externa y luego genera la respuesta utilizando esa evidencia.

En Daikoku, esto se usa para:

- responder con base documental real
- reducir alucinaciones
- aprovechar el material del usuario y, si hace falta, información externa
- mantener la respuesta anclada a fuentes verificables

### ¿Qué es un embedding?

Un embedding es una representación numérica de un texto que captura su significado en un espacio vectorial. Dos textos con significados parecidos suelen estar cerca en ese espacio.

En este proyecto, los embeddings sirven para:

- convertir preguntas y chunks en vectores
- comparar consultas con documentos almacenados
- recuperar los fragmentos más similares por semántica, no solo por palabras exactas

### ¿Qué es el router y por qué es importante?

El router es el nodo encargado de decidir el camino que seguirá la consulta dentro del grafo. Es importante porque evita que el agente haga siempre lo mismo y permite separar dos tipos de evidencia:

- local: documentos cargados por el usuario
- externo: fuentes complementarias como Wikipedia

Esto mejora la calidad, la trazabilidad y la comprensión del flujo del agente.

### ¿Qué es la memoria del agente?

La memoria del agente permite mantener el contexto de la conversación entre interacciones. En este proyecto, la memoria se guarda por sesión usando un identificador único (`session_id`) y se mantiene persistente en disco en la carpeta `data/sessions`.

Su objetivo es:

- conservar el hilo de la conversación
- reutilizar contexto histórico
- evitar repetir preguntas sin tener en cuenta la interacción previa
- limitar el historial para que no crezca indefinidamente

### ¿Qué es la herramienta externa y por qué se usa?

La herramienta externa es la consulta a Wikipedia. Se usa cuando la consulta es conceptual, muy general o no tiene suficiente cobertura en el corpus local. Esto permite enriquecer la respuesta con definiciones o explicaciones generales sin depender únicamente del material subido por el usuario.

----

## Diagrama del flujo general del sistema

```mermaid
flowchart TD
    A[Usuario pregunta] --> B[router]
    B --> C{¿Hay contexto local relevante?}
    C -->|Sí| D[retrieve_context]
    C -->|No| E[retrieve_external]
    D --> F[finalizer]
    E --> F
    F --> G[Respuesta final + memoria persistente]
```

El flujo puede resumirse así:

1. el usuario hace una pregunta
2. el `router` decide si la respuesta requiere contexto local, externo o ambos
3. la capa de recuperación obtiene los documentos o fragmentos más relevantes
4. el `finalizer` genera la respuesta final y guarda el historial en sesión

---

## Estructura del repositorio

```text
Daikoku/
├── README.md
├── requirements.txt
├── main.py
├── docs/
│   └── (material de apoyo del proyecto)
├── src/
│   ├── agente.py
│   ├── embeddings.py
│   ├── generacion.py
│   ├── ingesta.py
│   └── retrieval.py
├── tests/
│   ├── test_daikoku.py
│   └── ejemplos/
│       └── preguntas_prueba.txt
└── .venv/   (si se crea localmente)
```

### Descripción de archivos clave

- `main.py`: punto de entrada de la interfaz Gradio
- `src/agente.py`: lógica del agente, router, finalizer, memoria y LangGraph
- `src/retrieval.py`: sistema de búsqueda vectorial local
- `src/embeddings.py`: generación de embeddings y similitud
- `src/generacion.py`: construcción de respuesta final
- `src/ingesta.py`: preparación y extracción de texto
- `tests/test_daikoku.py`: validaciones funcionales del proyecto

---

## Validación y pruebas

La validación del sistema se realiza con pruebas unitarias y de integración automatizadas en `tests/test_daikoku.py`. Estas pruebas cubren el flujo completo del agente y sirven como evidencia de que cada componente funciona de forma consistente en condiciones reales.

### Casos validados

- Lógica del router: comprueba que la decisión de ruta siga una política clara entre contexto local y externo.
- Comportamiento sin contexto local: confirma que el agente responde sin romper el flujo cuando no hay documentos indexados.
- Comportamiento con contexto local: valida que la recuperación semántica devuelve contenido útil y genera una respuesta basada en el corpus del usuario.
- Comportamiento con contexto externo: comprueba que la búsqueda externa es accesible y produce resultados normalizados para complementar la respuesta.
- Memoria por sesión: comprueba que el historial se persiste y se mantiene acotado por sesión.
- Repetición y continuidad: asegura que la respuesta repetida y la conversación histórica se comportan de forma coherente.
- Caso de error o respuesta vacía: valida que la entrada vacía o ambigua devuelve un mensaje útil y no rompe la ejecución.
- Documentación de pruebas: cada caso se mantiene en el informe y en los tests para dejar trazabilidad del comportamiento del sistema.

Estas comprobaciones se ejecutan con:

```bash
python -m unittest tests.test_daikoku -q
```

> El proyecto mantiene una política de validación por evidencia: se considera correcta una funcionalidad cuando la prueba real del flujo pasa y no rompe la ejecución del agente.

---

## Requisitos

### Requisitos mínimos

- Python 3.10 o superior
- Internet para consultas a Wikipedia
- Acceso a consola o terminal
- Dependencias del proyecto (se instalan desde `requirements.txt`)

### Dependencias principales

El proyecto usa:

- `gradio`
- `requests`
- `langgraph`
- `langchain`
- `langchain-core`
- `markitdown`
- `pypdf`
- `sentence-transformers`
- `unittest` para validaciones

La lista completa puede verse en [requirements.txt](requirements.txt).

---

## Instalación

### 1. Clonar el repositorio

```bash
git clone <url-del-repositorio>
cd Daikoku
```

### 2. Preparar el entorno local

El proyecto y CI usan Python 3.12. En Windows PowerShell, desde la raíz:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Si PowerShell bloquea la activación, permite scripts solo en la terminal actual y vuelve a activarlo:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

`.env.example` selecciona Ollama como generador principal local y Mistral como respaldo opcional. Instala Ollama en Windows y descarga el modelo indicado por `OLLAMA_MODEL`; solo necesitas `MISTRAL_API_KEY` si usarás ese respaldo. Mantén `.env` privado: está excluido de Git.

---

## Ejecución y validación

### Stack completo con Docker (recomendado)

Docker Compose usa `.env`; créalo desde `.env.example` antes de iniciar el stack si aún no existe.

```powershell
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Interfaces disponibles:

- Gradio: <http://localhost:7860>
- API y Swagger: <http://localhost:8000/docs>
- API health: <http://localhost:8000/health>
- Dashboard Streamlit: <http://localhost:8501>
- Dashboard web: <http://localhost:8080>
- MCP: proceso stdio, no tiene página HTTP.

Ver logs o detener los servicios:

```powershell
docker compose logs -f
docker compose down
```

`docker compose down` conserva los volúmenes de sesión y trazas. No uses `docker compose down -v` salvo que quieras eliminar esos datos.

### Ejecutar solo la interfaz Gradio sin Docker

```powershell
.\.venv\Scripts\Activate.ps1
$env:DAIKOKU_LLM_PROVIDER = "ollama"
$env:OLLAMA_BASE_URL = "http://localhost:11434"
$env:OLLAMA_MODEL = "qwen3:4b"
ollama pull qwen3:4b
python main.py
```

Abre <http://localhost:7860>. En la interfaz puedes pegar texto académico o adjuntar varios archivos PDF, DOCX, Markdown, TXT, RST, CSV, XLSX, XLS y PPTX (máximo 20 MB por archivo); escribe la consulta y envíala. El índice de cargas queda en memoria y separado por sesión mientras el proceso está activo. Detén el servidor con `Ctrl+C`.

Para OCR local opcional de páginas PDF sin texto, instala `pypdfium2`, `pytesseract` y Tesseract con los paquetes de idioma requeridos; configura `DAIKOKU_ENABLE_OCR=true` y, si corresponde, `DAIKOKU_OCR_LANG=spa+eng`. Sin esa opción, los PDF escaneados se informan como archivos sin texto extraíble.

La API y el dashboard también pueden ejecutarse individualmente en terminales separadas:

```powershell
uvicorn api:app --reload
streamlit run dashboard.py --server.address=0.0.0.0 --server.port=8501
```

### Pruebas y demo de extremo a extremo

```powershell
python -m unittest tests.test_daikoku -q
python -m unittest tests.test_daikoku.TestDaikoku.test_agent_answer -v
python tools/run_demo_presentation.py
```

La demo usa el proveedor local, prueba una consulta con documentos de muestra y exporta respuesta, historial y traza a `docs/data/evidence/demo_ep3.json`.

---

## Prompts de prueba

A continuación, algunos ejemplos de preguntas para validar el comportamiento del sistema con documentos académicos o de estudio.

### Preguntas generales

```text
¿De qué trata este documento?
¿Qué es un modelo de redes neuronales?
Resume en pocas palabras la idea principal del contenido.
Explica este concepto de forma sencilla.
¿Hay alguna definición clara de este tema?
```

### Preguntas orientadas a recuperación local

```text
¿Cuál es la diferencia entre machine learning y deep learning?
¿Qué mencionan los documentos sobre redes neuronales?
¿Dónde se habla del concepto principal del texto?
¿Qué ideas clave aparecen en el material?
¿Puedes resumir los puntos más relevantes?
```

### Preguntas de validación de memoria

```text
¿Qué acabamos de discutir?
Repite la respuesta anterior en una versión más breve.
¿Puedes explicarlo con un ejemplo?
```

### Preguntas para activar contexto externo

```text
¿Qué es una red neuronal?
Define aprendizaje automático.
¿Quién fue el creador de la inteligencia artificial moderna?
¿Qué es un concepto clave relacionado con este tema?
```

Estas preguntas permiten comprobar que el agente:

- recupera información del corpus local
- usa contexto externo cuando es necesario
- mantiene memoria en la misma sesión
- responde en un estilo útil para estudio y consulta académica

---

## Uso desde Python

También puede instanciar el agente directamente desde código:

```python
from src.agente import DaikokuAgent

agent = DaikokuAgent()
agent.add_documents([
    "Neural networks are computational models inspired by biological brains.",
    "Machine learning uses algorithms to detect patterns from examples."
])

respuesta = agent.answer("What are neural networks?", session_id="session_1")
print(respuesta)
```

También puede recuperar contexto externo manualmente:

```python
from src.agente import DaikokuAgent

agent = DaikokuAgent()
print(agent.buscar_contexto_externo("machine learning", top_k=2))
```

---

## Modo de funcionamiento del agente

El agente actual trabaja con un patrón de flujo tipo LangGraph:

```text
router
  ├── retrieve_context  → finalizer
  └── retrieve_external → finalizer
```

### Nodo router

Decide si la consulta debe resolverse:

- con documentos locales del sistema
- con un contexto externo adicional

### Nodo retrieve_context

Busca los textos semánticamente más similares en la base local.

### Nodo retrieve_external

Consulta Wikipedia para complementar la respuesta.

### Nodo finalizer

Genera la respuesta final y preserva la memoria de la sesión.

---

## Memoria persistente por sesión

El agente mantiene un historial por `session_id`:

```python
agent.answer("¿Qué es aprendizaje automático?", session_id="alumno_1")
agent.answer("Repite la respuesta anterior", session_id="alumno_1")
```

Esto permite que el sistema conserve el contexto de la conversación dentro de la misma sesión sin necesidad de resolverla desde cero.

---

## Variables de entorno y proveedores LLM

Ollama es el generador principal; Mistral se usa como respaldo. Gemini ya no forma parte del runtime ni es una dependencia del proyecto.

```dotenv
DAIKOKU_LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://host.docker.internal:11434
OLLAMA_MODEL=qwen3:4b
OLLAMA_TIMEOUT_MS=120000
MISTRAL_API_KEY=
DAIKOKU_USE_SEMANTIC_MODEL=true
```

Valores admitidos para `DAIKOKU_LLM_PROVIDER`:

- `ollama`: genera localmente con el modelo definido por `OLLAMA_MODEL`; si el servicio o modelo falla, intenta Mistral y luego usa el fallback basado en evidencia.
- `mistral`: intenta Mistral primero y Ollama después. Úsalo solo para forzar Mistral como primera opción.
- `local`: responde con evidencia local sin síntesis cuando coincide; si no alcanza o debe traducir evidencia al español, prueba Ollama y luego Mistral. La ruta del agente también busca en Wikipedia cuando falta contexto.

`OLLAMA_BASE_URL` es `http://host.docker.internal:11434` para Docker Desktop en Windows y normalmente `http://localhost:11434` al ejecutar Python directamente en Windows. `OLLAMA_TIMEOUT_MS` permite que Ollama cargue y ejecute el modelo local; el valor predeterminado es `120000` ms. `DAIKOKU_MAX_OUTPUT_TOKENS` limita Ollama y Mistral (por defecto `512`, rango `1`–`8192`). Si la consulta a Ollama falla, Mistral solo se usa si hay una clave válida y cuota disponible; si ambos fallan, Daikoku mantiene el fallback local/Wikipedia.

**Education y API son accesos distintos.** El plan Education de Mistral ofrece un descuento del plan Pro para estudiantes/docentes con correo institucional verificado; no habilita automáticamente la API. Para desarrollo, crea una clave de API en Mistral AI Studio (no una clave de plan Vibe Code CLI), activa pay-as-you-go y revisa saldo, facturas y límites de gasto de la organización. Un HTTP 402 suele indicar un problema de saldo o facturación; un 429 corresponde a límites de solicitudes/tokens. Comprar créditos no aumenta por sí solo el nivel de rate limit. Consulta la [elegibilidad Education](https://help.mistral.ai/en/articles/698530-i-m-a-student-or-a-teacher-am-i-eligible-for-a-discount), el [panel de facturación](https://admin.mistral.ai/organization/billing) y el artículo de [límites de API](https://help.mistral.ai/en/articles/698531-why-am-i-hitting-api-rate-limits-and-how-do-i-increase-them). Para problemas de cuenta, contacta soporte desde el widget del [Help Center](https://help.mistral.ai/en/articles/347458-how-do-i-contact-support). Nunca envíes una API key al soporte.

Para usar Ollama en Windows, instala la aplicación, descarga el modelo seleccionado (`ollama pull qwen3:4b`) y comprueba el servicio con `ollama list`. En Compose, la aplicación usa el host `host.docker.internal`. Si Ollama está inactivo, el dashboard reporta el error del módulo y Daikoku prueba Mistral antes del fallback local.

Estado conocido de pruebas anteriores y de esta integración:

- Mistral recibió HTTP 402 en su última solicitud registrada; en una prueba anterior recibió HTTP 429. Su disponibilidad depende de acceso, facturación y límites de la organización;
- Ollama y `qwen3:4b` están instalados en el servicio Docker; una generación reciente posterior al rebuild sigue pendiente. La suite normal simula la API y no descarga modelos;
- Gemini fue retirado del código de generación y de las dependencias.

Las claves deben mantenerse fuera de Git. El archivo `.env` está excluido mediante `.gitignore`.

---

## Limitaciones actuales

El proyecto es un prototipo técnico local; sus límites importantes son:

- el corpus de evaluación es pequeño y falta una evaluación humana formal;
- la disponibilidad de Ollama/Mistral debe confirmarse por ejecución, no solo por configuración;
- Wikipedia requiere Internet y solo complementa el material cargado;
- el índice documental de Gradio es volátil y se pierde al recrear contenedores, aunque sesiones/trazas usan SQLite/volúmenes;
- OCR es opcional; formatos y ubicaciones se procesan según lo que pueda extraerse;
- falta endurecer identidad y aislamiento de usuarios de API antes de ofrecer el servicio públicamente.

---

## Extensiones recomendadas

Prioridades futuras:

- ampliar el dataset y realizar evaluación humana;
- medir una generación real de Ollama y resolver cuota/acceso de Mistral;
- reforzar aislamiento por usuario y autenticación de sesiones;
- reducir la latencia del finalizer y revalidar el rendimiento;
- validar OCR y extracción tabular con documentos representativos;
- añadir HTTPS y gestión de secretos si el despliegue deja de ser local.

---

## Validación

El proyecto cuenta con 124 pruebas funcionales en:

- `tests/test_daikoku.py`

Se verifican elementos como:

- recuperación local
- manejo de sesión
- agente con flujo de respuesta
- integración de contexto externo

Comando de validación:

```bash
python -m unittest tests.test_daikoku -q
```

---

## Resumen ejecutivo

Daikoku es un proyecto de asistente académico basado en RAG y LangGraph, pensado para responder preguntas sobre documentos del usuario con un enfoque práctico y docente. Su principal fortaleza es combinar:

- recuperación local semántica
- enrutamiento inteligente
- contexto externo de Wikipedia
- memoria de sesión
- interfaz simple con Gradio

Esto convierte al proyecto en una base sólida para aplicaciones de IA orientadas a documentación, educación y soporte de análisis de contenidos complejos.

---

## Licencia y uso

Este proyecto se entrega como base académica y técnica para investigación, aprendizaje y desarrollo. Puede ser reutilizado y extendido conforme a la intención del proyecto y la normativa de uso del entorno en el que se despliegue.

## Servidor MCP local

Daikoku incluye un servidor MCP read-only basado en el SDK de Model Context Protocol:

```powershell
.\.venv\Scripts\python.exe mcp_server.py
```

Herramientas disponibles:

- `buscar_documentos`
- `obtener_historial_sesion`
- `obtener_observabilidad`
- `obtener_health`
- `benchmark_retrieval`

Estas herramientas no permiten eliminar, guardar ni ejecutar comandos mutantes. La orquestación continúa en LangGraph y MCP actúa como capa reutilizable de consulta.

Docker Compose también define el servicio `daikoku-mcp`.
