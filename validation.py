import json
from typing import Awaitable, Callable, Optional, Type, TypeVar
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


async def appeler_llm_structure(
    generer_texte_fn: Callable[[str], Awaitable[str]],
    prompt: str,
    schema_cls: Type[T],
    max_tentatives: int = 2,
) -> T:
    """Valide strictement la sortie JSON d'un LLM contre un schéma Pydantic avec relance."""
    prompt_courant = (
        f"{prompt}\n\n"
        f"Réponds UNIQUEMENT avec un JSON valide respectant ce schéma :\n"
        f"{json.dumps(schema_cls.model_json_schema(), ensure_ascii=False)}"
    )
    dernier_err: Optional[Exception] = None

    for _ in range(max_tentatives + 1):
        brut = await generer_texte_fn(prompt_courant)
        texte_nettoye = brut.strip()

        if texte_nettoye.startswith("```"):
            lignes = [
                ligne
                for ligne in texte_nettoye.splitlines()
                if not ligne.strip().startswith("```")
            ]
            texte_nettoye = "\n".join(lignes).strip()

        try:
            return schema_cls.model_validate_json(texte_nettoye)
        except (ValidationError, json.JSONDecodeError) as exc:
            dernier_err = exc
            prompt_courant = (
                f"{prompt}\n\n"
                f"La tentative précédente a échoué avec l'erreur suivante :\n{exc}\n"
                f"Corrige strictement les types et bornes et renvoie uniquement le JSON valide."
            )

    raise ValueError(
        f"Sortie non conforme après {max_tentatives + 1} tentatives : {dernier_err}"
    )