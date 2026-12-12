"""Esquemas Pydantic para la extracción estructurada de perfiles profesionales."""

from typing import Literal

from pydantic import BaseModel, Field

SkillLevel = Literal["básico", "intermedio", "avanzado"]


class SkillItem(BaseModel):
    """Tecnología o herramienta detectada junto con su nivel de dominio estimado."""

    name: str = Field(
        description="Nombre de la tecnología, lenguaje de programación, framework o herramienta detectada."
    )
    level: SkillLevel = Field(
        description=(
            "Nivel estimado de dominio según el contexto del texto. "
            "Valores permitidos: 'básico', 'intermedio' o 'avanzado'."
        )
    )


class CandidateProfile(BaseModel):
    """Perfil profesional estructurado extraído de un currículum o bio informal."""

    full_name: str = Field(
        description="Nombre completo del candidato tal como aparece o se infiere del texto."
    )
    primary_role: str = Field(
        description="Rol profesional principal o puesto objetivo del candidato."
    )
    years_of_experience: int = Field(
        ge=0,
        description=(
            "Años totales estimados de experiencia profesional relevante como número entero. "
            "Si se mencionan rangos o fechas, calcula un entero aproximado."
        ),
    )
    skills: list[SkillItem] = Field(
        default_factory=list,
        description="Lista de tecnologías, lenguajes y herramientas detectadas con su nivel estimado.",
    )
    languages: list[str] = Field(
        default_factory=list,
        description="Idiomas que domina el candidato, incluyendo nivel si se indica (ej. 'Inglés B2').",
    )
    professional_summary: str = Field(
        description="Resumen profesional claro y objetivo del candidato en un máximo de 2 frases."
    )
