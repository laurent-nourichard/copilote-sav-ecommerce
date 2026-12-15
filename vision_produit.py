from pathlib import Path
from rag_sav import rechercher_regles, CSV_PATH, DOCS_DIR
from schemas import IdentificationPhotoReponse


def identifier_produit_depuis_indices(
    indices_visuels: str,
    nom_fichier_image: str | None = None,
    top_k: int = 3,
    docs_dir: Path = DOCS_DIR,
    csv_path: Path = CSV_PATH,
) -> IdentificationPhotoReponse:
    requete = f"{indices_visuels} {nom_fichier_image or ''}".strip()
    citations = rechercher_regles(
        question=requete,
        top_k=top_k,
        docs_dir=docs_dir,
        csv_path=csv_path,
        seuil_min=0.35,
    )
    if not citations:
        return IdentificationPhotoReponse(
            identifie=False,
            escalade_requise=True,
            motif_escalade="Preuve visuelle insuffisante dans l'index RAG : escalade humaine requise",
            candidates=[],
        )
    return IdentificationPhotoReponse(
        identifie=True,
        escalade_requise=False,
        motif_escalade=None,
        candidates=citations,
    )