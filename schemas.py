from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class TypeDemandeSAV(str, Enum):
    RETOUR = "retour"
    LITIGE = "litige"
    COMPATIBILITE = "compatibilite"
    GESTE_COMMERCIAL = "geste_commercial"
    AUTRE = "autre"


class TicketSAV(BaseModel):
    ticket_id: str = Field(..., min_length=3)
    commande_id: str = Field(..., min_length=3)
    type_demande: TypeDemandeSAV
    message_client: str = Field(..., min_length=5)
    montant_commande_eur: float = Field(..., ge=0.0)


class CitationRegle(BaseModel):
    document_id: str
    section: str
    version: str
    extrait: str = Field(..., max_length=400)


class DecisionTraitement(BaseModel):
    reponse_client: str = Field(..., min_length=10)
    action_proposee: str = Field(..., min_length=3)
    taux_remboursement_pct: float = Field(..., ge=0.0, le=100.0)
    montant_estime_eur: float = Field(..., ge=0.0)
    niveau_confiance: float = Field(..., ge=0.0, le=1.0)
    escalade_requise: bool
    motif_escalade: Optional[str] = None
    sources_utilisees: List[CitationRegle] = Field(default_factory=list)