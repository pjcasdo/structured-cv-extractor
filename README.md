# Structured CV Extractor

Herramienta CLI en Python que transforma textos desordenados de perfiles profesionales, correos de candidatos o bios informales en JSON estrictamente estructurado y validado utilizando **Google Gemini** (`google-genai`) y **Pydantic**.

## El problema que resuelve

En procesos de selección, bases de talento o flujos de automatización (ATS, CRM, pipelines de datos), la información de los candidatos suele llegar en formatos heterogéneos y sin estructura: correos informales, mensajes de LinkedIn, notas rápidas o currículums con redacción libre.

Pedirle a un LLM que "devuelva un JSON" únicamente mediante texto en el *prompt* es frágil: puede añadir texto conversacional alrededor, omitir campos, cambiar tipos de datos (por ejemplo, devolver `"6 años"` en lugar de `6`) o inventar niveles fuera de un catálogo esperado.

**Structured CV Extractor** elimina esa fragilidad combinando:
1. **Salidas estructuradas nativas de Gemini (`response_schema`)** para forzar la estructura desde la generación.
2. **Validación estricta en Python con Pydantic** antes de entregar o almacenar el resultado.

---

## Arquitectura del proyecto

El proyecto separa explícitamente la definición del contrato de datos de la lógica de ejecución e integración con la API:

```text
structured-cv-extractor/
├── .env.example        # Plantilla de variables de entorno (sin claves reales)
├── .gitignore          # Exclusiones (.env, .venv/, venv/, __pycache__/)
├── requirements.txt    # Dependencias del proyecto
├── schemas.py          # Contrato de datos (modelos Pydantic y descripciones semánticas)
├── main.py             # CLI, carga de configuración, llamada a Gemini y reporte de tokens
└── README.md           # Documentación del proyecto
```

### `schemas.py` vs `main.py`

- **`schemas.py` (Capa de esquema y validación):**
  Define exclusivamente los modelos `SkillItem` y `CandidateProfile` heredando de `pydantic.BaseModel`. Cada atributo incluye `Field(description=...)` para documentar tanto el significado del campo como las reglas de extracción (por ejemplo, valores permitidos para el nivel de habilidad o límite de frases del resumen). Esta capa no conoce la API de Gemini ni la consola: es reutilizable en una API REST, un worker o pruebas unitarias.

- **`main.py` (Capa de aplicación e integración):**
  Orquesta la ejecución CLI: carga las variables de entorno con `python-dotenv` (usando `GEMINI_MODEL` con valor por defecto `"gemini-3.5-flash-lite"`), presenta los textos de ejemplo o captura entrada personalizada por consola, instancia `genai.Client`, configura `types.GenerateContentConfig`, valida el JSON recibido con `CandidateProfile.model_validate_json(...)` y muestra tanto el JSON formateado como el consumo de tokens (`usage_metadata`).

---

## Cómo funciona `response_schema`

En `main.py`, la llamada al modelo se configura mediante `types.GenerateContentConfig`:

```python
config = types.GenerateContentConfig(
    response_mime_type="application/json",
    response_schema=CandidateProfile,
    temperature=0.1,
)
```

1. **Conversión del modelo Pydantic a esquema JSON:** El SDK oficial `google-genai` inspecciona `CandidateProfile` (incluidos sus submodelos como `SkillItem`, tipos como `int`, `list[str]`, `Literal["básico", "intermedio", "avanzado"]` y las descripciones de `Field(description=...)`) y lo traduce al formato de esquema que espera la API de Gemini.
2. **Decodificación restringida (*Constrained Decoding*):** Al combinar `response_mime_type="application/json"` con `response_schema=CandidateProfile`, el servidor restringe los tokens que el modelo puede emitir para garantizar sintaxis JSON válida y adherencia al esquema (nombres de claves, tipos, valores `Literal` y campos requeridos).
3. **Baja temperatura (`temperature=0.1`):** Reduce la aleatoriedad para priorizar extracción fiel y determinista sobre creatividad.
4. **Doble garantía en cliente:** Aunque Gemini ya respeta el esquema, `main.py` ejecuta `CandidateProfile.model_validate_json(response.text)` para asegurar integridad de tipos y restricciones (como `years_of_experience >= 0`) en el entorno Python antes de usar los datos.

---

## Requisitos previos

- Python 3.10 o superior
- Una clave de API de Google Gemini (`GEMINI_API_KEY`)

---

## Instalación y configuración

1. **Activa el entorno virtual e instala las dependencias** (si aún no está creado):

   En Windows (PowerShell):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

   En Linux / macOS:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Configura las variables de entorno:**

   Copia `.env.example` a `.env` y añade tu clave real:

   ```powershell
   Copy-Item .env.example .env
   ```

   Contenido de `.env`:
   ```env
   GEMINI_API_KEY=tu_clave_real_de_gemini
   GEMINI_MODEL=gemini-3.5-flash-lite
   ```

---

## Ejecución

Con el entorno virtual activado, ejecuta:

```powershell
python main.py
```

El programa mostrará un menú interactivo para:
- **[1]** Probar con un correo informal de candidata Backend / Data.
- **[2]** Probar con una bio desordenada de perfil Full-Stack / IA.
- **[3]** Pegar tu propio texto por consola (finalizando con dos pulsaciones de `Enter` en líneas vacías o `Ctrl+Z` + `Enter` en Windows / `Ctrl+D` en Linux/macOS).

Al finalizar la llamada a Gemini, imprimirá en consola:
1. El JSON validado con indentación limpia.
2. El desglose de consumo de tokens extraído de `response.usage_metadata` (tokens de entrada, salida y total).
