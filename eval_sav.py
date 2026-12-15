from pathlib import Path
from calculs_metier import calculer_avoir_retour_commercial, calculer_frais_port_ht
from rag_sav import CSV_PATH, DOCS_DIR, QDRANT_COLLECTION, rechercher_regles
from schemas import CasEvalResultat, EvalSAVReponse


def executer_suite_eval_sav(
    docs_dir: Path = DOCS_DIR,
    csv_path: Path = CSV_PATH,
    collection_name: str = QDRANT_COLLECTION,
    qdrant_path: str | None = None,
) -> EvalSAVReponse:
    resultats: list[CasEvalResultat] = []

    # Cas 1 : Livraison 24h sur Hong Kong
    src_hk = rechercher_regles(
        question="livraison 24h Hong Kong",
        top_k=3,
        docs_dir=docs_dir,
        csv_path=csv_path,
        collection_name=collection_name,
        qdrant_path=qdrant_path,
    )
    port_hk = calculer_frais_port_ht(120.0, "Hong Kong")
    passe_1 = bool(src_hk) and port_hk.get("eligible") is True and port_hk.get("frais_port_ht") == 0.0
    resultats.append(
        CasEvalResultat(
            nom="livraison_24h_hong_kong",
            categorie="livraison",
            passe=passe_1,
            decision_obtenue="accepte" if passe_1 else "echec",
            escalade_obtenue=False,
            frais_port_obtenu_ht=port_hk.get("frais_port_ht"),
            avoir_estime_obtenu_ht=None,
            nb_sources=len(src_hk),
            detail=str(port_hk.get("regle") or port_hk.get("motif")),
        )
    )

    # Cas 2 : Livraison France sous le minimum de 50 € HT -> escalade
    src_fr = rechercher_regles(
        question="barèmes autres zones minimum facturation 50 HT",
        top_k=3,
        docs_dir=docs_dir,
        csv_path=csv_path,
        collection_name=collection_name,
        qdrant_path=qdrant_path,
    )
    port_fr_bas = calculer_frais_port_ht(35.0, "France")
    passe_2 = port_fr_bas.get("eligible") is False and port_fr_bas.get("frais_port_ht") is None
    resultats.append(
        CasEvalResultat(
            nom="livraison_france_sous_minimum_escalade",
            categorie="livraison",
            passe=passe_2,
            decision_obtenue="escalade" if passe_2 else "echec",
            escalade_obtenue=passe_2,
            frais_port_obtenu_ht=None,
            avoir_estime_obtenu_ht=None,
            nb_sources=len(src_fr),
            detail=str(port_fr_bas.get("motif")),
        )
    )

    # Cas 3 : Retour invendu hors délai (8 mois après BL) -> refusé
    avoir_hors_delai = calculer_avoir_retour_commercial(400.0, 8.0)
    passe_3 = avoir_hors_delai.get("eligible") is False and avoir_hors_delai.get("avoir_ht") == 0.0
    resultats.append(
        CasEvalResultat(
            nom="retour_invendu_hors_delai_8_mois",
            categorie="retour_invendu",
            passe=passe_3,
            decision_obtenue="refuse" if passe_3 else "echec",
            escalade_obtenue=False,
            frais_port_obtenu_ht=None,
            avoir_estime_obtenu_ht=0.0,
            nb_sources=0,
            detail=str(avoir_hors_delai.get("motif")),
        )
    )

    # Cas 4 : Retour invendu valide (4 mois sur 500 € HT -> 400.0 € HT)
    avoir_ok = calculer_avoir_retour_commercial(500.0, 4.0)
    passe_4 = avoir_ok.get("eligible") is True and avoir_ok.get("avoir_ht") == 400.0
    resultats.append(
        CasEvalResultat(
            nom="retour_invendu_valide_4_mois",
            categorie="retour_invendu",
            passe=passe_4,
            decision_obtenue="accepte" if passe_4 else "echec",
            escalade_obtenue=False,
            frais_port_obtenu_ht=None,
            avoir_estime_obtenu_ht=avoir_ok.get("avoir_ht"),
            nb_sources=0,
            detail=str(avoir_ok.get("regle")),
        )
    )

    # Cas 5 : Garantie et réserves transporteur sourcé
    src_gar = rechercher_regles(
        question="garantie réclamations SAV réserves transporteur",
        top_k=3,
        docs_dir=docs_dir,
        csv_path=csv_path,
        collection_name=collection_name,
        qdrant_path=qdrant_path,
    )
    passe_5 = len(src_gar) >= 1 and all(s.document_id != "CGV-DOM-ONE-HK-2024" for s in src_gar)
    resultats.append(
        CasEvalResultat(
            nom="regles_garantie_et_exclusion_archive",
            categorie="rag_sources",
            passe=passe_5,
            decision_obtenue="information_sourcée" if passe_5 else "echec",
            escalade_obtenue=False,
            frais_port_obtenu_ht=None,
            avoir_estime_obtenu_ht=None,
            nb_sources=len(src_gar),
            detail=f"Sources actives : {[s.document_id for s in src_gar]}",
        )
    )

    total = len(resultats)
    reussis = sum(1 for r in resultats if r.passe)
    echecs = total - reussis
    taux = round((reussis / total) * 100.0, 2) if total > 0 else 0.0

    return EvalSAVReponse(
        total=total,
        reussis=reussis,
        echecs=echecs,
        taux_reussite=taux,
        resultats=resultats,
    )