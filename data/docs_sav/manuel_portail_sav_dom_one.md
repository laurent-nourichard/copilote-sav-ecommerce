Markdown
---
document_id: MAN-SAV-DOM-ONE-2026
version: 1.0
date_validite: 2026-01-01
statut: actif
---

## Catégories de tickets et saisie
Le Portail SAV distingue 4 catégories de tickets : Produit défectueux ou en panne, Anomalie de livraison, Produit endommagé à réception, et Reprise de produit neuf. Chaque ticket reçoit un identifiant DOM-XXXX. Si une référence est absente de la liste déroulante, une saisie manuelle est possible. Le ticket requiert le bon de livraison ou la référence de commande, un numéro de lot facultatif, et accepte jusqu'à 3 fichiers joints pour 5 Mo maximum au total.

## Cycle de vie et statuts des tickets
Un ticket passe par 8 statuts : À traiter, En traitement, En attente client (repassant automatiquement en En traitement dès la réponse du client), En attente retour produit, Expédié, Accepté sans décôte / avec décôte, Refusé, et Soldée.
1.2. Adapter ingest_catalogue_pdf.py pour normaliser ton CSV catalogue (data/catalogue_dom_one_hk.csv)
Tu as déjà extrait ton catalogue dans catalogue_2026_complet_2.csv (et tu peux aussi ingérer un PDF local data/catalogue_source.pdf via pypdf). Ce script lit data/catalogue_source.pdf si présent, ou normalise ton CSV existant vers data/catalogue_dom_one_hk.csv avec les colonnes demandées et non_renseigne lorsque l'information est absente.
Python
import csv
import re
from pathlib import Path
from pypdf import PdfReader

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
PDF_PATH = DATA_DIR / "catalogue_source.pdf"
CSV_PATH = DATA_DIR / "catalogue_dom_one_hk.csv"
SOURCE_CSV_FALLBACK = BASE_DIR / "catalogue_2026_complet_2.csv"

COLONNES_CATALOGUE = [
    "reference",
    "code_sku",
    "description",
    "categorie",
    "stock_statut",
    "quantite_emballage",
    "poids_kg",
    "dimensions",
    "tension",
    "cct",
    "irc",
    "ugr",
    "ip_ik",
    "garantie",
    "page_pdf",
    "description_visuelle",
]


def _nettoyer(val: object, defaut: str = "non_renseigne") -> str:
    if val is None:
        return defaut
    s = str(val).strip()
    if not s or s.lower() in {"nan", "none", "null"}:
        return defaut
    if "non précisé" in s.lower() or "à vérifier" in s.lower():
        return defaut
    return s


def normaliser_depuis_csv_existant(src_csv: Path, dst_csv: Path) -> list[dict]:
    lignes: list[dict] = []
    with src_csv.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            ref = _nettoyer(row.get("reference"))
            sku = _nettoyer(row.get("code_sku"), defaut=f"DOMONE-{ref}" if ref != "non_renseigne" else "non_renseigne")
            desc = _nettoyer(row.get("designation_ligne") or row.get("contexte"))
            cat = _nettoyer(row.get("famille") or row.get("gamme"))
            colis = _nettoyer(row.get("conditionnement_colisage"))
            poids = _nettoyer(row.get("poids_kg"))
            dims = _nettoyer(row.get("dimensions"))
            cct = _nettoyer(row.get("temperature_couleur_cct"))
            ugr_m = re.findall(r"\bUGR\s*<?\s*\d+\b", str(row.get("contexte", "")), flags=re.IGNORECASE)
            ugr = ", ".join(sorted(set(ugr_m))) if ugr_m else "non_renseigne"

            ip = _nettoyer(row.get("indice_ip"), defaut="")
            ik = _nettoyer(row.get("indice_ik"), defaut="")
            ip_ik = " / ".join([x for x in (ip, ik) if x]) or "non_renseigne"

            gar = _nettoyer(row.get("garantie_ans"))
            page = _nettoyer(row.get("page_pdf") or row.get("page_catalogue_imprimee"))
            visuel = _nettoyer(row.get("contexte"), defaut=desc)

            lignes.append(
                {
                    "reference": ref,
                    "code_sku": sku,
                    "description": desc,
                    "categorie": cat,
                    "stock_statut": "non_renseigne",
                    "quantite_emballage": colis,
                    "poids_kg": poids,
                    "dimensions": dims,
                    "tension": "non_renseigne",
                    "cct": cct,
                    "irc": "non_renseigne",
                    "ugr": ugr,
                    "ip_ik": ip_ik,
                    "garantie": gar,
                    "page_pdf": page,
                    "description_visuelle": visuel[:300],
                }
            )

    dst_csv.parent.mkdir(parents=True, exist_ok=True)
    with dst_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLONNES_CATALOGUE)
        writer.writeheader()
        writer.writerows(lignes)
    return lignes


def extraire_catalogue_depuis_pdf(pdf_file: Path = PDF_PATH, csv_file: Path = CSV_PATH) -> list[dict]:
    csv_file.parent.mkdir(parents=True, exist_ok=True)

    if pdf_file.exists():
        reader = PdfReader(str(pdf_file))
        lignes: list[dict] = []
        for num_page, page in enumerate(reader.pages, start=1):
            texte = (page.extract_text() or "").strip()
            if not texte:
                continue
            refs = sorted(set(re.findall(r"\b\d{4,7}\b", texte)))
            cct_match = re.findall(r"\b(?:2300|2700|3000|4000|5000|5700|6000|6500)K\b", texte)
            ip_match = re.findall(r"\bIP\d{2}\b", texte)
            ik_match = re.findall(r"\bIK\d{2}\b", texte)
            ugr_match = re.findall(r"\bUGR\s*<?\s*\d+\b", texte, flags=re.IGNORECASE)
            ip_ik = " / ".join(sorted(set(ip_match + ik_match))) or "non_renseigne"

            cibles = refs if refs else ["non_renseigne"]
            for ref in cibles:
                sku = f"DOMONE-{ref}" if ref != "non_renseigne" else "non_renseigne"
                lignes.append(
                    {
                        "reference": ref,
                        "code_sku": sku,
                        "description": texte[:500].replace("\n", " "),
                        "categorie": "non_renseigne",
                        "stock_statut": "non_renseigne",
                        "quantite_emballage": "non_renseigne",
                        "poids_kg": "non_renseigne",
                        "dimensions": "non_renseigne",
                        "tension": "non_renseigne",
                        "cct": ", ".join(sorted(set(cct_match))) or "non_renseigne",
                        "irc": "non_renseigne",
                        "ugr": ", ".join(sorted(set(ugr_match))) or "non_renseigne",
                        "ip_ik": ip_ik,
                        "garantie": "non_renseigne",
                        "page_pdf": str(num_page),
                        "description_visuelle": texte[:250].replace("\n", " "),
                    }
                )

        with csv_file.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=COLONNES_CATALOGUE)
            writer.writeheader()
            writer.writerows(lignes)
        return lignes

    if SOURCE_CSV_FALLBACK.exists():
        return normaliser_depuis_csv_existant(SOURCE_CSV_FALLBACK, csv_file)

    if not csv_file.exists():
        with csv_file.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=COLONNES_CATALOGUE)
            writer.writeheader()
    return []


if __name__ == "__main__":
    rows = extraire_catalogue_depuis_pdf()
    print(f"Ingestion terminée : {len(rows)} lignes écrites dans {CSV_PATH.name}.")