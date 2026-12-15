from typing import Literal
from pydantic import BaseModel, Field


class CitationRegle(BaseModel):
    document_id: str = Field(..., description="Identifiant du document ou catalogue")
    section: str = Field(..., description="Article, section ou référence/page")
    version: str = Field(..., description="Version du document")
    date_validite: str = Field(..., description="Date de validité")
    extrait: str = Field(..., min_length=10, description="Extrait factuel sourcé")
    score_pertinence: float = Field(..., ge=0.0, le=1.0)


class DemandeSAV(BaseModel):
    message: str = Field(..., min_length=3)
    reference_produit: str | None = Field(default=None)
    code_sku: str | None = Field(default=None)
    montant_commande_ht: float | None = Field(default=None, ge=0.0)
    destination: str = Field(default="Hong Kong")
    jours_depuis_livraison: int | None = Field(default=None, ge=0)
    type_demande: Literal[
        "technique", "commercial", "sav_panne", "retour_invendu", "livraison"
    ] = "technique"


class ReponseSAVSourcee(BaseModel):
    decision: Literal["accepte", "refuse", "escalade", "information_sourcée"]
    reponse_client: str = Field(..., min_length=15)
    frais_port_calcules_ht: float | None = Field(default=None, ge=0.0)
    avoir_estime_ht: float | None = Field(default=None, ge=0.0)
    escalade_requise: bool
    motif_escalade: str | None = Field(default=None)
    sources_utilisees: list[CitationRegle] = Field(default_factory=list)


class RequeteRechercheRegles(BaseModel):
    question: str = Field(..., min_length=2)
    top_k: int = Field(default=3, ge=1, le=10)


class IdentificationPhotoReponse(BaseModel):
    identifie: bool
    escalade_requise: bool
    motif_escalade: str | None = None
    candidates: list[CitationRegle] = Field(default_factory=list)


class ReindexReponse(BaseModel):
    indexe: bool
    collection: str
    nb_points: int = Field(..., ge=0)
    detail: str | None = None


class CasEvalResultat(BaseModel):
    nom: str
    categorie: str
    passe: bool
    decision_obtenue: str
    escalade_obtenue: bool
    frais_port_obtenu_ht: float | None = None
    avoir_estime_obtenu_ht: float | None = None
    nb_sources: int = Field(..., ge=0)
    detail: str


class EvalSAVReponse(BaseModel):
    total: int = Field(..., ge=0)
    reussis: int = Field(..., ge=0)
    echecs: int = Field(..., ge=0)
    taux_reussite: float = Field(..., ge=0.0, le=100.0)
    resultats: list[CasEvalResultat] = Field(default_factory=list)