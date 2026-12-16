import csv
import json
import os
import smtplib
from email.message import EmailMessage
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
CATALOGUE_JSON = BASE_DIR / "catalogue_2026_complet.json"
CATALOGUE_CSV = BASE_DIR / "catalogue_2026_complet.csv"
PHOTOS_DECOUPES_DIR = BASE_DIR / "static" / "produits_decoupes"
DESTINATAIRE_COMMERCIAL = "laurentnourichard@proton.me"


COMMANDES_SIMULEES: dict[str, dict[str, Any]] = {
    "CMD-2026-1001": {
        "client": "Atelier Lumiere HK",
        "email_client": "acheteur1@exemple-pro.com",
        "date": "2026-12-14",
        "devise": "USD",
        "assurance_transport": True,
        "articles": [
            {"ref": "LED-RUB-5M-900", "nom": "Ruban LED 5m 900 lm", "lumens": 900, "cct": "3000K (Blanc chaud)", "dimensions": "5000 x 10 x 2.5 mm", "rgb": "Non", "telecommande": "Non", "alimentation": "12V DC", "prix_ht": 28.0, "qte": 2},
            {"ref": "LED-RUB-5M-2400", "nom": "Ruban LED 5m 2400 lm", "lumens": 2400, "cct": "4000K (Blanc neutre)", "dimensions": "5000 x 12 x 3 mm", "rgb": "Non", "telecommande": "Non", "alimentation": "24V DC", "prix_ht": 36.0, "qte": 1},
            {"ref": "LED-RGB-5M-1800", "nom": "Ruban LED RGB 5m 1800 lm", "lumens": 1800, "cct": "RGB Multicolore", "dimensions": "5000 x 10 x 3 mm", "rgb": "Oui (RGB)", "telecommande": "Oui (RF)", "alimentation": "12V DC + Controleur", "prix_ht": 42.0, "qte": 1},
            {"ref": "ALIM-12V-60W", "nom": "Alimentation LED 12V 60W", "lumens": 0, "cct": "N/A", "dimensions": "160 x 42 x 30 mm", "rgb": "Non", "telecommande": "Non", "alimentation": "Entree 100-240V AC -> Sortie 12V DC", "prix_ht": 19.0, "qte": 2},
            {"ref": "ALIM-24V-100W", "nom": "Alimentation LED 24V 100W", "lumens": 0, "cct": "N/A", "dimensions": "195 x 52 x 35 mm", "rgb": "Non", "telecommande": "Non", "alimentation": "Entree 100-240V AC -> Sortie 24V DC", "prix_ht": 26.0, "qte": 1},
            {"ref": "SPOT-ENC-1200", "nom": "Spot encastrable LED 1200 lm", "lumens": 1200, "cct": "3000K (Blanc chaud)", "dimensions": "D 90 x H 45 mm (perce 75 mm)", "rgb": "Non", "telecommande": "Non", "alimentation": "230V AC", "prix_ht": 15.0, "qte": 4},
            {"ref": "DALLE-60X60-4200", "nom": "Dalle LED 60x60 4200 lm", "lumens": 4200, "cct": "4000K (Blanc neutre)", "dimensions": "595 x 595 x 11 mm", "rgb": "Non", "telecommande": "Non", "alimentation": "Driver 230V AC fourni", "prix_ht": 34.0, "qte": 2},
            {"ref": "PROJ-EXT-6000", "nom": "Projecteur LED exterieur 6000 lm", "lumens": 6000, "cct": "6000K (Blanc froid)", "dimensions": "210 x 165 x 48 mm", "rgb": "Non", "telecommande": "Non", "alimentation": "230V AC IP65", "prix_ht": 39.0, "qte": 1},
            {"ref": "PROFIL-ALU-2M", "nom": "Profil aluminium anodise 2m + diffuseur", "lumens": 0, "cct": "Diffuseur opale", "dimensions": "2000 x 17 x 8 mm", "rgb": "Non", "telecommande": "Non", "alimentation": "Accessoire mecanique", "prix_ht": 12.0, "qte": 3},
            {"ref": "CTRL-RGB-RF", "nom": "Controleur RGB + telecommande RF", "lumens": 0, "cct": "RGB", "dimensions": "85 x 45 x 23 mm", "rgb": "Oui (RGB)", "telecommande": "Oui (RF)", "alimentation": "12V-24V DC", "prix_ht": 14.0, "qte": 1},
        ],
    },
    "CMD-2026-1002": {
        "client": "Studio Deco Lyon",
        "email_client": "achats@studiodeco-exemple.fr",
        "date": "2026-12-15",
        "devise": "USD",
        "assurance_transport": False,
        "articles": [
            {"ref": "LED-RUB-5M-900", "nom": "Ruban LED 5m 900 lm", "lumens": 900, "cct": "6000K (Blanc froid)", "dimensions": "5000 x 10 x 2.5 mm", "rgb": "Non", "telecommande": "Non", "alimentation": "12V DC", "prix_ht": 28.0, "qte": 1},
            {"ref": "REG-LIN-2800", "nom": "Reglette lineaire LED 2800 lm", "lumens": 2800, "cct": "4000K (Blanc neutre)", "dimensions": "1200 x 65 x 32 mm", "rgb": "Non", "telecommande": "Non", "alimentation": "230V AC", "prix_ht": 29.0, "qte": 2},
            {"ref": "SUSP-ANN-3200", "nom": "Suspension anneau LED 3200 lm", "lumens": 3200, "cct": "3000K (Blanc chaud)", "dimensions": "D 600 x H 35 mm", "rgb": "Non", "telecommande": "Non", "alimentation": "230V AC", "prix_ht": 68.0, "qte": 1},
            {"ref": "APPL-MUR-850", "nom": "Applique murale design 850 lm", "lumens": 850, "cct": "3000K (Blanc chaud)", "dimensions": "180 x 110 x 70 mm", "rgb": "Non", "telecommande": "Non", "alimentation": "230V AC", "qte": 2},
            {"ref": "RUB-NEON-1500", "nom": "Neon flexible LED 5m 1500 lm", "lumens": 1500, "cct": "4000K (Blanc neutre)", "dimensions": "5000 x 16 x 16 mm", "rgb": "Non", "telecommande": "Non", "alimentation": "24V DC", "prix_ht": 45.0, "qte": 1},
            {"ref": "SPOT-RAIL-1600", "nom": "Spot sur rail LED 1600 lm", "lumens": 1600, "cct": "3000K (Blanc chaud)", "dimensions": "D 75 x L 145 mm", "rgb": "Non", "telecommande": "Non", "alimentation": "Rail 230V AC", "prix_ht": 24.0, "qte": 2},
            {"ref": "CLOCHE-IND-15000", "nom": "High-Bay LED industriel 15000 lm", "lumens": 15000, "cct": "6000K (Blanc froid)", "dimensions": "D 320 x H 145 mm", "rgb": "Non", "telecommande": "Non", "alimentation": "100-277V AC", "prix_ht": 89.0, "qte": 1},
            {"ref": "RUB-RGB-10M-3600", "nom": "Ruban LED RGB 10m 3600 lm", "lumens": 3600, "cct": "RGB Multicolore", "dimensions": "10000 x 10 x 3 mm", "rgb": "Oui (RGB)", "telecommande": "Oui (Bluetooth + RF)", "alimentation": "24V DC", "prix_ht": 58.0, "qte": 1},
            {"ref": "ALIM-12V-150W", "nom": "Alimentation LED 12V 150W", "lumens": 0, "cct": "N/A", "dimensions": "215 x 62 x 38 mm", "rgb": "Non", "telecommande": "Non", "alimentation": "Entree 100-240V AC -> Sortie 12V DC", "prix_ht": 32.0, "qte": 1},
            {"ref": "CONN-RAP-10P", "nom": "Lot 10 connecteurs rapides sans soudure", "lumens": 0, "cct": "N/A", "dimensions": "24 x 14 x 11 mm", "rgb": "Non", "telecommande": "Non", "alimentation": "12V-24V DC", "prix_ht": 9.0, "qte": 2},
        ],
    },
}


def calculer_surface_lumens(lumens: float, lux_cible: float = 200.0, hauteur_plafond_m: float = 3.0) -> dict[str, Any]:
    if lux_cible <= 0:
        lux_cible = 200.0
    facteur_hauteur = (3.0 / hauteur_plafond_m) ** 2 if hauteur_plafond_m > 0 else 1.0
    surface_theorique_m2 = round(max(0.0, float(lumens)) / lux_cible, 2)
    surface_ajustee_m2 = round(surface_theorique_m2 * facteur_hauteur, 2)
    return {
        "lumens": lumens,
        "lux_reference": lux_cible,
        "hauteur_plafond_m": hauteur_plafond_m,
        "surface_m2_200_lm": surface_theorique_m2,
        "surface_m2_ajustee_hauteur": surface_ajustee_m2,
    }


def simuler_economies_eclairage(
    puissance_ancienne_w: float,
    puissance_led_w: float,
    heures_par_jour: float,
    jours_par_an: int = 365,
    cout_kwh: float = 0.22,
) -> dict[str, float]:
    kwh_ancien = (puissance_ancienne_w * heures_par_jour * jours_par_an) / 1000.0
    kwh_led = (puissance_led_w * heures_par_jour * jours_par_an) / 1000.0
    kwh_economises = max(0.0, kwh_ancien - kwh_led)
    economie_annuelle = kwh_economises * cout_kwh
    reduction_pct = ((puissance_ancienne_w - puissance_led_w) / puissance_ancienne_w * 100.0) if puissance_ancienne_w > 0 else 0.0
    return {
        "kwh_ancien_an": round(kwh_ancien, 2),
        "kwh_led_an": round(kwh_led, 2),
        "kwh_economises_an": round(kwh_economises, 2),
        "economie_annuelle": round(economie_annuelle, 2),
        "reduction_pct": round(max(0.0, reduction_pct), 1),
    }


def rechercher_produit_catalogue(reference: str) -> dict[str, Any] | None:
    ref_clean = (reference or "").strip().upper()
    if not ref_clean:
        return None

    for cmd in COMMANDES_SIMULEES.values():
        for art in cmd["articles"]:
            if art["ref"].upper() == ref_clean:
                return dict(art)

    if CATALOGUE_JSON.exists():
        try:
            data = json.loads(CATALOGUE_JSON.read_text(encoding="utf-8"))
            items = data if isinstance(data, list) else data.get("produits", data.get("items", []))
            for item in items:
                if isinstance(item, dict):
                    sku = str(item.get("ref") or item.get("sku") or item.get("reference") or "").upper()
                    if ref_clean in sku:
                        return dict(item)
        except Exception:
            pass

    if CATALOGUE_CSV.exists():
        try:
            with CATALOGUE_CSV.open("r", encoding="utf-8", errors="ignore") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    concat = " ".join(str(v) for v in row.values()).upper()
                    if ref_clean in concat:
                        return dict(row)
        except Exception:
            pass

    return None


def decouper_photo_produit_catalogue(
    reference: str,
    source_image_ou_pdf: Path | None = None,
    boite_crop: tuple[int, int, int, int] | None = None,
) -> str | None:
    """Découpe une zone photo depuis une image/plan catalogue et la sauvegarde dans static/produits_decoupes/."""
    PHOTOS_DECOUPES_DIR.mkdir(parents=True, exist_ok=True)
    ref_clean = "".join(c for c in (reference or "PRODUIT").upper() if c.isalnum() or c in {"-", "_"})
    cible = PHOTOS_DECOUPES_DIR / f"{ref_clean}.png"
    if cible.exists():
        return str(cible)
    if source_image_ou_pdf is None or not source_image_ou_pdf.exists():
        return None
    try:
        from PIL import Image

        with Image.open(source_image_ou_pdf) as im:
            img = im.convert("RGB")
            if boite_crop and len(boite_crop) == 4:
                img = img.crop(boite_crop)
            img.save(cible, format="PNG")
            return str(cible)
    except Exception:
        return None


def envoyer_email_reel_service_commercial(
    sujet: str,
    corps: str,
    pieces_jointes: list[Path] | None = None,
    destinataire: str = DESTINATAIRE_COMMERCIAL,
) -> dict[str, Any]:
    """Envoie un e-mail réel via SMTP configuré dans .env."""
    host = os.getenv("SMTP_HOST", "").strip()
    port_str = os.getenv("SMTP_PORT", "587").strip()
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").strip()
    mail_from = os.getenv("MAIL_FROM", user or "noreply@dom-one.local").strip()

    if not host or not user or not password:
        return {
            "envoye": False,
            "destinataire": destinataire,
            "raison": "Configuration SMTP incomplete dans .env (SMTP_HOST, SMTP_USER, SMTP_PASSWORD requis).",
        }

    msg = EmailMessage()
    msg["Subject"] = sujet
    msg["From"] = mail_from
    msg["To"] = destinataire
    msg.set_content(corps)

    for pj in pieces_jointes or []:
        if pj and pj.exists() and pj.is_file():
            data = pj.read_bytes()
            msg.add_attachment(data, maintype="application", subtype="octet-stream", filename=pj.name)

    try:
        port = int(port_str)
        with smtplib.SMTP(host, port, timeout=15) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
        return {"envoye": True, "destinataire": destinataire, "sujet": sujet}
    except Exception as exc:
        return {"envoye": False, "destinataire": destinataire, "erreur": str(exc)}