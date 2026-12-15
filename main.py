import json
import os
from pathlib import Path
from typing import Any, Dict, List

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from calculs_metier import calculer_avoir_retour_commercial, calculer_frais_port_ht
from eval_sav import executer_suite_eval_sav
from rag_sav import QDRANT_COLLECTION, indexer_dans_qdrant, rechercher_regles
from schemas import (
    CitationRegle,
    DecisionTraitement,
    DemandeSAV,
    EvalSAVReponse,
    IdentificationPhotoReponse,
    ReindexReponse,
    ReponseSAVSourcee,
    RequeteRechercheRegles,
    TicketSAV,
    TypeDemandeSAV,
)
from validation import appeler_llm_structure
from vision_produit import identifier_produit_depuis_indices

DATA_FILE = Path(__file__).resolve().parent / "data" / "catalogue_regles_led.json"
HTML_FILE = Path(__file__).resolve().parent / "static" / "index.html"

app = FastAPI(
    title="Copilote SAV E-Commerce — LumièrePro LED & Dom One",
    version="0.3.0",
)


def charger_donnees_led() -> Dict[str, Any]:
    return json.loads(DATA_FILE.read_text(encoding="utf-8-sig"))


def chercher_historique_similaire(ticket: TicketSAV, historique: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    matches = [item for item in historique if item.get("type_demande") == ticket.type_demande.value]
    return matches[:3] if matches else historique[:2]


async def generer_avec_gemini(prompt: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY non configurée dans l'environnement.")
    from google import genai  # type: ignore

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        contents=prompt,
    )
    return response.text or ""


def evaluer_regles_locales_led(ticket: TicketSAV, donnees: Dict[str, Any]) -> DecisionTraitement:
    cgv = donnees["cgv_et_politique_retour"]
    frais = donnees["frais_de_port"]
    seuil_escalade = float(cgv["seuil_escalade_humaine_eur"])
    frais_retour = float(frais["frais_retour_client_standard_eur"])
    msg_lower = ticket.message_client.lower()

    if any(mot in msg_lower for mot in ["coupé", "coupe", "raccourci", "230v", "soudé", "soude"]):
        return DecisionTraitement(
            reponse_client=(
                f"Pour votre commande {ticket.commande_id}, nos CGV prévoient l'exclusion des rubans/produits "
                f"coupés, modifiés ou soumis à une tension inadaptée. Un contrôle technique est requis."
            ),
            action_proposee="escalade_exclusion_cgv",
            taux_remboursement_pct=0.0,
            montant_estime_eur=0.0,
            niveau_confiance=0.91,
            escalade_requise=True,
            motif_escalade="Suspicion d'exclusion CGV (découpe, modification ou tension inadaptée).",
            sources_utilisees=[
                CitationRegle(
                    document_id="CGV-LP-2026",
                    section="Article 7 - Exclusions",
                    version="2026.2",
                    extrait=" ; ".join(cgv["exclusions_retour_et_garantie"])[:400],
                )
            ],
        )

    if ticket.type_demande == TypeDemandeSAV.RETOUR:
        escalade = ticket.montant_commande_eur > seuil_escalade
        montant_net = max(0.0, round(ticket.montant_commande_eur - frais_retour, 2))
        extrait_retour = (
            f"{cgv['conditions_retour']} Frais de port standard : "
            f"{frais['livraison_standard_eur']} EUR (franco dès {frais['seuil_franco_port_standard_eur']} EUR)."
        )[:400]
        return DecisionTraitement(
            reponse_client=(
                f"Votre demande de retour pour la commande {ticket.commande_id} est éligible sous 14 jours "
                f"(produit non posé, emballage complet). Frais de retour standard : {frais_retour:.2f} EUR."
            ),
            action_proposee="escalade_montant_eleve" if escalade else "retour_standard_14j",
            taux_remboursement_pct=0.0 if escalade else 100.0,
            montant_estime_eur=0.0 if escalade else montant_net,
            niveau_confiance=0.93,
            escalade_requise=escalade,
            motif_escalade=f"Montant > {seuil_escalade:.0f} EUR : validation SAV requise." if escalade else None,
            sources_utilisees=[
                CitationRegle(
                    document_id="CGV-LP-2026",
                    section="Article 6 - Retours et frais de port",
                    version="2026.2",
                    extrait=extrait_retour,
                )
            ],
        )

    escalade = ticket.montant_commande_eur > seuil_escalade or ticket.type_demande == TypeDemandeSAV.LITIGE
    return DecisionTraitement(
        reponse_client=(
            f"Votre demande ({ticket.type_demande.value}) sur la commande {ticket.commande_id} a été analysée "
            f"selon le catalogue LumièrePro LED (livraison standard {frais['livraison_standard_eur']:.2f} EUR, "
            f"franco dès {frais['seuil_franco_port_standard_eur']:.2f} EUR)."
        ),
        action_proposee="escalade_conseiller_sav" if escalade else "reponse_catalogue_et_cgv",
        taux_remboursement_pct=0.0,
        montant_estime_eur=0.0,
        niveau_confiance=0.88,
        escalade_requise=escalade,
        motif_escalade="Litige ou montant élevé nécessitant validation humaine." if escalade else None,
        sources_utilisees=[
            CitationRegle(
                document_id="CGV-LP-2026",
                section="Conditions générales et frais de port",
                version="2026.2",
                extrait=cgv["regle_frais_port_initial"][:400],
            )
        ],
    )


def _analyser_demande_sourcee(demande: DemandeSAV) -> ReponseSAVSourcee:
    requete_enrichie = " ".join(
        [
            demande.message,
            demande.reference_produit or "",
            demande.code_sku or "",
            demande.destination,
        ]
    ).strip()

    sources = rechercher_regles(question=requete_enrichie, top_k=3)
    if not sources:
        return ReponseSAVSourcee(
            decision="escalade",
            reponse_client=(
                "Votre demande nécessite une vérification par un opérateur Dom One : "
                "aucune règle applicable n'a été trouvée dans les documents actifs."
            ),
            frais_port_calcules_ht=None,
            avoir_estime_ht=None,
            escalade_requise=True,
            motif_escalade="Aucune clause applicable trouvée dans les CGV/politiques actives",
            sources_utilisees=[],
        )

    frais_port: float | None = None
    avoir_estime: float | None = None
    details_calcul: List[str] = []

    if demande.type_demande == "livraison" and demande.montant_commande_ht is not None:
        res_port = calculer_frais_port_ht(demande.montant_commande_ht, demande.destination)
        frais_port = res_port.get("frais_port_ht")
        if res_port.get("eligible") and frais_port is not None:
            details_calcul.append(f"Frais de port calculés : {frais_port:.2f} € HT ({res_port.get('regle')}).")
        else:
            return ReponseSAVSourcee(
                decision="escalade",
                reponse_client=(
                    f"Demande de livraison transmise à un opérateur : {res_port.get('motif')}."
                ),
                frais_port_calcules_ht=None,
                avoir_estime_ht=None,
                escalade_requise=True,
                motif_escalade=res_port.get("motif"),
                sources_utilisees=sources,
            )

    if (
        demande.type_demande == "retour_invendu"
        and demande.montant_commande_ht is not None
        and demande.jours_depuis_livraison is not None
    ):
        mois_bl = demande.jours_depuis_livraison / 30.0
        res_avoir = calculer_avoir_retour_commercial(demande.montant_commande_ht, mois_bl)
        if not res_avoir.get("eligible"):
            return ReponseSAVSourcee(
                decision="refuse",
                reponse_client=f"Retour commercial non éligible : {res_avoir.get('motif')}.",
                frais_port_calcules_ht=None,
                avoir_estime_ht=0.0,
                escalade_requise=False,
                motif_escalade=None,
                sources_utilisees=sources,
            )
        avoir_estime = res_avoir.get("avoir_ht")
        details_calcul.append(f"Avoir estimé : {avoir_estime:.2f} € HT ({res_avoir.get('regle')}).")

    principale = sources[0]
    message_client = (
        f"Selon {principale.document_id} ({principale.section}, v{principale.version}) : "
        f"{principale.extrait[:220]}"
    )
    if details_calcul:
        message_client = f"{message_client} {' '.join(details_calcul)}"

    return ReponseSAVSourcee(
        decision="information_sourcée" if demande.type_demande == "technique" else "accepte",
        reponse_client=message_client,
        frais_port_calcules_ht=frais_port,
        avoir_estime_ht=avoir_estime,
        escalade_requise=False,
        motif_escalade=None,
        sources_utilisees=sources,
    )


@app.get("/health")
def health():
    return {"status": "ok", "service": "copilote-sav-ecommerce", "port": 7000}


@app.get("/historique")
def historique():
    donnees = charger_donnees_led()
    return {
        "boutique": donnees["boutique"],
        "frais_de_port": donnees["frais_de_port"],
        "historique_sav_traite": donnees["historique_sav_traite"],
    }


@app.post("/sav/reindex", response_model=ReindexReponse)
def endpoint_reindex(collection_name: str | None = None) -> ReindexReponse:
    cible = (collection_name or QDRANT_COLLECTION).strip() or QDRANT_COLLECTION
    resultat = indexer_dans_qdrant(collection_name=cible)
    if not resultat.get("indexe"):
        motif = resultat.get("erreur") or resultat.get("raison") or "Échec de l'indexation Qdrant"
        raise HTTPException(status_code=503, detail=motif)
    return ReindexReponse(
        indexe=True,
        collection=resultat.get("collection", cible),
        nb_points=int(resultat.get("nb_points", 0)),
        detail="Indexation de la collection sav_regles terminée avec succès",
    )


@app.post("/sav/rechercher-regles")
def endpoint_rechercher_regles(payload: RequeteRechercheRegles):
    citations = rechercher_regles(question=payload.question, top_k=payload.top_k)
    return {"citations": citations}


@app.post("/sav/eval", response_model=EvalSAVReponse)
def endpoint_eval_sav() -> EvalSAVReponse:
    return executer_suite_eval_sav()


@app.post("/produits/identifier-photo", response_model=IdentificationPhotoReponse)
def endpoint_identifier_photo(indices_visuels: str, nom_fichier_image: str | None = None) -> IdentificationPhotoReponse:
    return identifier_produit_depuis_indices(
        indices_visuels=indices_visuels,
        nom_fichier_image=nom_fichier_image,
    )


@app.post("/sav/exemple", response_model=DecisionTraitement)
def sav_exemple(ticket: TicketSAV):
    donnees = charger_donnees_led()
    return evaluer_regles_locales_led(ticket, donnees)


@app.post("/sav/analyser")
async def sav_analyser(payload: Dict[str, Any]):
    # Si le payload correspond au format DemandeSAV (Streamlit / Module 17)
    if "message" in payload and "ticket_id" not in payload:
        demande = DemandeSAV(**payload)
        return _analyser_demande_sourcee(demande)

    # Sinon format TicketSAV historique (avec repli automatique vers RAG/calculs si catalogue_regles_led.json absent)
    ticket = TicketSAV(**payload)
    if DATA_FILE.exists():
        donnees = charger_donnees_led()
        similaires = chercher_historique_similaire(ticket, donnees["historique_sav_traite"])
        if os.getenv("GEMINI_API_KEY", "").strip():
            prompt = (
                f"Boutique : {json.dumps(donnees['boutique'], ensure_ascii=False)}\n"
                f"Frais de port : {json.dumps(donnees['frais_de_port'], ensure_ascii=False)}\n"
                f"CGV & retours : {json.dumps(donnees['cgv_et_politique_retour'], ensure_ascii=False)}\n"
                f"Catalogue : {json.dumps(donnees['catalogue'], ensure_ascii=False)}\n"
                f"Historique SAV similaire : {json.dumps(similaires, ensure_ascii=False)}\n"
                f"Ticket à traiter : {ticket.model_dump_json()}"
            )
            return await appeler_llm_structure(
                generer_texte_fn=generer_avec_gemini,
                prompt=prompt,
                schema_cls=DecisionTraitement,
                max_tentatives=2,
            )
        return evaluer_regles_locales_led(ticket, donnees)

    type_map = {
        TypeDemandeSAV.RETOUR: "retour_invendu",
        TypeDemandeSAV.LITIGE: "sav_panne",
        TypeDemandeSAV.COMPATIBILITE: "technique",
        TypeDemandeSAV.GESTE_COMMERCIAL: "commercial",
        TypeDemandeSAV.AUTRE: "technique",
    }
    demande_repli = DemandeSAV(
        message=ticket.message_client,
        montant_commande_ht=ticket.montant_commande_eur,
        destination=ticket.destination,
        jours_depuis_livraison=ticket.jours_depuis_livraison,
        type_demande=type_map[ticket.type_demande],
    )
    return _analyser_demande_sourcee(demande_repli)


@app.get("/", response_class=HTMLResponse)
def interface_affichage():
    if HTML_FILE.exists():
        return HTMLResponse(content=HTML_FILE.read_text(encoding="utf-8-sig"))
    return HTMLResponse("<h1>Copilote SAV E-Commerce (Port 7000)</h1>")