import asyncio
import pytest
from pydantic import ValidationError

from schemas import DecisionTraitement, TicketSAV, TypeDemandeSAV
from validation import appeler_llm_structure


def test_cas_nominal_ticket_et_decision():
    ticket = TicketSAV(
        ticket_id="SAV-204",
        commande_id="CMD-8891",
        type_demande=TypeDemandeSAV.RETOUR,
        message_client="L'article ne convient pas à mon installation, je souhaite le renvoyer.",
        montant_commande_eur=89.0,
    )
    assert ticket.montant_commande_eur == 89.0

    decision = DecisionTraitement(
        reponse_client="Votre demande de retour est éligible selon nos conditions générales.",
        action_proposee="retour_standard",
        taux_remboursement_pct=100.0,
        montant_estime_eur=89.0,
        niveau_confiance=0.91,
        escalade_requise=False,
        motif_escalade=None,
        sources_utilisees=[],
    )
    assert decision.taux_remboursement_pct == 100.0


def test_bornes_pydantic_taux_remboursement_hors_limite():
    with pytest.raises(ValidationError):
        DecisionTraitement(
            reponse_client="Proposition de remboursement hors limite.",
            action_proposee="remboursement",
            taux_remboursement_pct=150.0,  # Hors borne (> 100.0)
            montant_estime_eur=50.0,
            niveau_confiance=0.85,
            escalade_requise=False,
        )


def test_retry_sur_champ_hors_borne():
    appels = {"n": 0}

    async def faux_llm(_prompt: str) -> str:
        appels["n"] += 1
        if appels["n"] == 1:
            # taux_remboursement_pct à 150.0 dépasse la borne max 100.0
            return """{
                "reponse_client": "Remboursement intégral proposé.",
                "action_proposee": "remboursement",
                "taux_remboursement_pct": 150.0,
                "montant_estime_eur": 40.0,
                "niveau_confiance": 0.85,
                "escalade_requise": false,
                "motif_escalade": null,
                "sources_utilisees": []
            }"""
        return """{
            "reponse_client": "Remboursement partiel conforme à la politique.",
            "action_proposee": "remboursement_partiel",
            "taux_remboursement_pct": 25.0,
            "montant_estime_eur": 10.0,
            "niveau_confiance": 0.92,
            "escalade_requise": false,
            "motif_escalade": null,
            "sources_utilisees": []
        }"""

    resultat = asyncio.run(
        appeler_llm_structure(
            generer_texte_fn=faux_llm,
            prompt="Traite le ticket SAV",
            schema_cls=DecisionTraitement,
            max_tentatives=2,
        )
    )

    assert appels["n"] == 2
    assert resultat.taux_remboursement_pct == 25.0