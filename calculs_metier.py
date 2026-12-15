def calculer_frais_port_ht(montant_ht: float, destination: str = "Hong Kong") -> dict:
    dest = destination.strip().lower()
    if dest in {"hong kong", "hk"}:
        return {
            "eligible": True,
            "frais_port_ht": 0.0,
            "delai": "24h sur Hong Kong",
            "regle": "Livraison en 24h sur Hong Kong — CGV Dom One",
        }
    if dest in {"france", "france metropolitaine", "france métropolitaine"}:
        if montant_ht < 50.0:
            return {
                "eligible": False,
                "frais_port_ht": None,
                "motif": "Minimum de facturation 50 € HT non atteint",
            }
        if montant_ht >= 150.0:
            return {"eligible": True, "frais_port_ht": 0.0, "regle": "Franco atteint (>= 150 € HT)"}
        if montant_ht < 80.0:
            return {"eligible": True, "frais_port_ht": 20.0, "regle": "Tranche 50 € à 80 € HT"}
        return {"eligible": True, "frais_port_ht": 6.50, "regle": "Tranche 80 € à 150 € HT"}

    tarifs_zone = {
        "belgique": (250.0, 30.0, 150.0),
        "luxembourg": (250.0, 30.0, 150.0),
        "corse": (250.0, 30.0, 150.0),
        "italie": (300.0, 40.0, 150.0),
        "espagne": (300.0, 40.0, 150.0),
        "portugal": (300.0, 40.0, 150.0),
    }
    if dest in tarifs_zone:
        franco, frais, minimum = tarifs_zone[dest]
        if montant_ht < minimum:
            return {
                "eligible": False,
                "frais_port_ht": None,
                "motif": f"Minimum de facturation {minimum} € HT non atteint",
            }
        return {
            "eligible": True,
            "frais_port_ht": 0.0 if montant_ht >= franco else frais,
            "regle": f"Barème {destination}",
        }

    return {
        "eligible": False,
        "frais_port_ht": None,
        "motif": "Destination hors grille standard : accord écrit et Incoterm requis",
    }


def calculer_avoir_retour_commercial(montant_facture_ht: float, mois_depuis_bl: float) -> dict:
    if mois_depuis_bl < 3.0 or mois_depuis_bl > 6.0:
        return {
            "eligible": False,
            "avoir_ht": 0.0,
            "motif": "Hors fenêtre 3 à 6 mois après bon de livraison",
        }
    return {
        "eligible": True,
        "avoir_ht": round(montant_facture_ht * 0.80, 2),
        "regle": "Abattement minimum de 20 % appliqué sur tarif facturé",
    }