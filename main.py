"""CLI para extraer información estructurada de CVs o bios desordenadas con Google Gemini."""

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import ValidationError

from schemas import CandidateProfile

DEFAULT_MODEL = "gemini-3.5-flash-lite"

SAMPLE_TEXTS: dict[str, dict[str, str]] = {
    "1": {
        "title": "Correo informal de candidata Backend / Data",
        "text": (
            "Hola equipo!! Soy Laura Gómez Morales, os escribo porque vi la oferta de backend.\n"
            "Llevo picando código desde 2019 más o menos (o sea unos 6 años ya), empecé con "
            "Python haciendo scripts y ahora estoy a tope con FastAPI y PostgreSQL en producción.\n"
            "También toco Docker a nivel decente para levantar los entornos y he hecho alguna cosilla "
            "suelta con Kubernetes y Terraform pero muy por encima todavía, nada pro. De frontend "
            "sé lo básico de React para apañarme si hace falta. Ah, y en el último curro montamos "
            "pipelines con Apache Airflow y dbt.\n"
            "Idiomas: español nativo, inglés fluido (tengo el C1 y curro con equipo de Londres a diario) "
            "y entiendo algo de francés pero oxidado.\n"
            "Un saludo! Laura"
        ),
    },
    "2": {
        "title": "Bio desordenada de perfil Full-Stack / IA",
        "text": (
            "Carlos Ruiz Pérez — Dev & AI tinkerer. Madrid / Remoto.\n"
            "Bio rápida: 4 años metido en desarrollo web. Empecé con JS/TypeScript (Node.js y Next.js, "
            "es lo que mejor manejo de lejos) y Tailwind. Últimamente llevo 1 año largo integrando "
            "LLMs con la API de Gemini y LangChain, haciendo RAGs con pgvector y algo de PyTorch "
            "básico en ratos libres. Git, CI/CD con GitHub Actions sin problema.\n"
            "Hablo castellano, inglés B2 técnico (leo docs y hago dailies sin problema) y portugués básico.\n"
            "Busco retos donde mezclar producto web con automatización inteligente."
        ),
    },
}


def build_prompt(raw_text: str) -> str:
    """Construye el prompt de extracción a partir del texto del candidato."""
    return (
        "Analiza el siguiente texto desordenado de un perfil profesional o currículum y "
        "extrae únicamente la información respaldada por el texto siguiendo el esquema JSON.\n\n"
        f"Texto del candidato:\n\"\"\"\n{raw_text.strip()}\n\"\"\""
    )


def extract_candidate_profile(
    client: genai.Client,
    model_name: str,
    raw_text: str,
) -> tuple[CandidateProfile, types.GenerateContentResponse]:
    """Llama a Gemini con structured outputs y valida la respuesta con Pydantic."""
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=CandidateProfile,
        temperature=0.1,
        system_instruction=(
            "Eres un especialista en selección técnica y extracción de datos. "
            "Convierte textos informales o desordenados de currículums en JSON válido. "
            "Responde en español, estima los años de experiencia como entero y clasifica "
            "cada tecnología en 'básico', 'intermedio' o 'avanzado' según la evidencia del texto."
        ),
    )

    response = client.models.generate_content(
        model=model_name,
        contents=build_prompt(raw_text),
        config=config,
    )

    if not response.text:
        raise ValueError("La respuesta del modelo no contiene texto JSON.")

    profile = CandidateProfile.model_validate_json(response.text)
    return profile, response


def read_multiline_input() -> str:
    """Lee texto multilínea pegado por consola hasta recibir dos líneas vacías seguidas o EOF."""
    print("\nPega o escribe el texto del perfil/CV.")
    print("Pulsa Enter dos veces seguidas en líneas vacías (o Ctrl+Z + Enter en Windows / Ctrl+D) para terminar:\n")

    lines: list[str] = []
    empty_streak = 0
    while True:
        try:
            line = input()
        except EOFError:
            break

        if line == "":
            empty_streak += 1
            if empty_streak >= 2:
                break
            lines.append(line)
        else:
            empty_streak = 0
            lines.append(line)

    return "\n".join(lines).strip()


def select_input_text() -> tuple[str, str]:
    """Muestra el menú interactivo y devuelve (etiqueta, texto_a_procesar)."""
    print("=== Structured CV Extractor (Google Gemini) ===\n")
    print("Elige una fuente de entrada:")
    for key, sample in SAMPLE_TEXTS.items():
        print(f"  [{key}] Ejemplo {key}: {sample['title']}")
    print("  [3] Pegar mi propio texto por consola")

    while True:
        choice = input("\nSelecciona una opción (1, 2 o 3): ").strip()
        if choice in SAMPLE_TEXTS:
            sample = SAMPLE_TEXTS[choice]
            return f"Ejemplo {choice}: {sample['title']}", sample["text"]
        if choice == "3":
            custom_text = read_multiline_input()
            if not custom_text:
                print("El texto no puede estar vacío. Inténtalo de nuevo.")
                continue
            return "Texto personalizado", custom_text
        print("Opción no válida. Por favor, introduce 1, 2 o 3.")


def print_usage_metadata(response: types.GenerateContentResponse) -> None:
    """Imprime el desglose del consumo de tokens de la llamada a la API."""
    usage = response.usage_metadata
    print("\n--- Consumo de tokens (usage_metadata) ---")
    if usage is None:
        print("No disponible en la respuesta.")
        return

    prompt_tokens = usage.prompt_token_count if usage.prompt_token_count is not None else "N/D"
    output_tokens = usage.candidates_token_count if usage.candidates_token_count is not None else "N/D"
    total_tokens = usage.total_token_count if usage.total_token_count is not None else "N/D"

    print(f"Tokens de entrada (prompt):     {prompt_tokens}")
    print(f"Tokens de salida (candidates):  {output_tokens}")
    if getattr(usage, "thoughts_token_count", None) is not None:
        print(f"Tokens de razonamiento:         {usage.thoughts_token_count}")
    print(f"Tokens totales:                 {total_tokens}")


def main() -> int:
    """Punto de entrada principal de la herramienta CLI."""
    # Carga variables desde .env en la raíz del proyecto sin sobrescribir entorno existente.
    env_path = Path(__file__).resolve().parent / ".env"
    load_dotenv(dotenv_path=env_path)

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model_name = os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_MODEL

    if not api_key or api_key == "tu_clave_aqui":
        print(
            "Error: falta GEMINI_API_KEY. Copia '.env.example' a '.env' y configura tu clave real de Gemini.",
            file=sys.stderr,
        )
        return 1

    try:
        source_label, raw_text = select_input_text()
    except KeyboardInterrupt:
        print("\nOperación cancelada por el usuario.")
        return 130

    print(f"\nEntrada seleccionada: {source_label}")
    print(f"Modelo: {model_name}")
    print("Extrayendo perfil estructurado con Gemini...\n")

    client = genai.Client(api_key=api_key)

    try:
        profile, response = extract_candidate_profile(client, model_name, raw_text)
    except ValidationError as exc:
        print(f"Error de validación Pydantic al procesar la respuesta:\n{exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Error al comunicarse con la API de Gemini: {exc}", file=sys.stderr)
        return 1

    formatted_json = json.dumps(profile.model_dump(), indent=2, ensure_ascii=False)
    print("--- Perfil extraído (JSON validado) ---")
    print(formatted_json)
    print_usage_metadata(response)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
