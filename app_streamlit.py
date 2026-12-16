from pathlib import Path
import requests
import streamlit as st

from simulation_sav_etendu import (
    COMMANDES_SIMULEES,
    calculer_surface_lumens,
    decouper_photo_produit_catalogue,
    envoyer_email_reel_service_commercial,
    rechercher_produit_catalogue,
    simuler_economies_eclairage,
)

API_URL = "http://127.0.0.1:7000/sav/analyser"

st.set_page_config(page_title="Copilote SAV Dom One — Module 17", layout="wide")
st.title("Copilote SAV Dom One (Hong Kong — Livraison 24h HK)")

with st.form("form_sav"):
    message = st.text_area("Message / question client", placeholder="Ex. Délai de livraison et frais de port à Hong Kong ou retour invendu...")
    col1, col2, col3 = st.columns(3)
    with col1:
        reference_produit = st.text_input("Référence produit", value="")
        code_sku = st.text_input("Code SKU", value="")
    with col2:
        type_demande = st.selectbox(
            "Type de demande",
            ["technique", "commercial", "sav_panne", "retour_invendu", "livraison"],
        )
        destination = st.text_input("Destination", value="Hong Kong")
    with col3:
        montant_ht = st.number_input("Montant commande HT (€)", min_value=0.0, value=0.0, step=10.0)
        jours_bl = st.number_input("Jours depuis livraison", min_value=0, value=0, step=1)

    submitted = st.form_submit_button("Analyser la demande")

if submitted and message.strip():
    payload = {
        "message": message.strip(),
        "reference_produit": reference_produit.strip() or None,
        "code_sku": code_sku.strip() or None,
        "montant_commande_ht": montant_ht if montant_ht > 0 else None,
        "destination": destination.strip() or "Hong Kong",
        "jours_depuis_livraison": jours_bl if jours_bl > 0 else None,
        "type_demande": type_demande,
    }
    try:
        resp = requests.post(API_URL, json=payload, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        # 1. Statut de décision
        st.subheader("1. Statut de décision")
        decision = data.get("decision", "")
        escalade = data.get("escalade_requise", False)
        motif_esc = data.get("motif_escalade")

        if escalade or decision == "escalade":
            st.warning(f"Escalade humaine requise — Motif : {motif_esc or 'Non précisé'}")
        elif decision == "refuse":
            st.error("Refusé")
        else:
            st.success(f"Accepté / Information sourcée ({decision})")

        # 2. Réponse proposée au client + montants calculés
        st.subheader("2. Réponse proposée au client")
        st.text_area("Texte prêt à copier-coller", value=data.get("reponse_client", ""), height=120)
        c_port, c_avoir = st.columns(2)
        with c_port:
            st.metric("Frais de port calculés HT", f"{data['frais_port_calcules_ht']:.2f} €" if data.get("frais_port_calcules_ht") is not None else "N/A")
        with c_avoir:
            st.metric("Avoir estimé HT", f"{data['avoir_estime_ht']:.2f} €" if data.get("avoir_estime_ht") is not None else "N/A")

        # 3. Sources documentaires vérifiées
        st.subheader("3. Sources documentaires vérifiées")
        sources = data.get("sources_utilisees", [])
        if not sources:
            st.info("Aucune source documentaire retenue.")
        for idx, src in enumerate(sources, start=1):
            with st.expander(f"Source {idx} — {src.get('document_id')} | {src.get('section')} (score: {src.get('score_pertinence')})"):
                st.write(f"**Version :** {src.get('version')} | **Date validité :** {src.get('date_validite')}")
                st.write(f"**Extrait exact :** {src.get('extrait')}")
    except Exception as exc:
        st.error(f"Erreur lors de l'appel API (:7000) : {exc}")

st.divider()
st.subheader("4. Simulation 2 Commandes (10 articles chacune) & Questions Produit")

cmd_choisie = st.selectbox("Commande simulée", list(COMMANDES_SIMULEES.keys()))
st.dataframe(COMMANDES_SIMULEES[cmd_choisie]["articles"], use_container_width=True)

refs_cmd = [a["ref"] for a in COMMANDES_SIMULEES[cmd_choisie]["articles"]]
ref_question = st.selectbox("Référence article (exercice client)", refs_cmd)
question_client = st.text_input(
    "Question client sur la référence",
    value="Quelle est sa couleur, ses dimensions, combien de m2 couvre-t-il à 3m de haut et y a-t-il une télécommande ?",
)

if st.button("Répondre à la question produit"):
    prod = rechercher_produit_catalogue(ref_question)
    if prod:
        lum = float(prod.get("lumens") or 0)
        calc_surf = calculer_surface_lumens(lum, lux_cible=200.0, hauteur_plafond_m=3.0)
        st.write(
            f"**{prod.get('ref')} — {prod.get('nom')}** | CCT/Couleur : `{prod.get('cct')}` | "
            f"Dimensions : `{prod.get('dimensions')}` | Lumens : `{lum}` | "
            f"Surface théorique (200 lm/m2, plafond 3 m) : `{calc_surf['surface_m2_200_lm']} m2` | "
            f"RGB : `{prod.get('rgb')}` | Télécommande : `{prod.get('telecommande')}` | "
            f"Alimentation : `{prod.get('alimentation')}`"
        )
        photo_path = decouper_photo_produit_catalogue(ref_question)
        if photo_path:
            st.image(photo_path, caption=f"Photo produit {ref_question}")
        else:
            st.info("Aucune photo découpée disponible pour cette référence : placez une image/plan catalogue dans static/produits_decoupes/.")
    else:
        st.warning("Référence introuvable dans le catalogue.")

st.divider()
st.subheader("5. Pièces Jointes (Bon de transport / Photos) & Prise de RDV Commercial")

with st.expander("Cadre supplémentaire : Bon de transport / Photos & Demande de rappel", expanded=True):
    col_g, col_d = st.columns(2)
    with col_g:
        num_cmd_suivi = st.text_input("Numéro de commande", value=cmd_choisie)
        motif_envoi = st.selectbox(
            "Motif",
            [
                "Matériel cassé (avec réserves transporteur)",
                "Matériel cassé (sans réserve / sans assurance)",
                "Mauvaise référence ou mauvais coloris reçu",
                "Commande non reçue après 48h",
                "Demande de rappel commercial",
            ],
        )
        fichiers_up = st.file_uploader(
            "Joindre bon de transport ou photos",
            type=["png", "jpg", "jpeg", "pdf"],
            accept_multiple_files=True,
        )
    with col_d:
        date_rdv = st.date_input("Jour souhaité pour être contacté")
        horaires_rdv = st.text_input("Horaires souhaités", value="Entre 09h00 et 12h00")
        email_contact = st.text_input("Votre e-mail de retour", value=COMMANDES_SIMULEES[cmd_choisie]["email_client"])

    if st.button("Valider et envoyer à Laurent (laurentnourichard@proton.me)"):
        sauvegardes: list[Path] = []
        upload_dir = Path("/tmp/sav_uploads")
        upload_dir.mkdir(parents=True, exist_ok=True)
        for up in fichiers_up or []:
            dest = upload_dir / up.name
            dest.write_bytes(up.getvalue())
            sauvegardes.append(dest)

        corps_mail = (
            f"Commande : {num_cmd_suivi}\n"
            f"Motif : {motif_envoi}\n"
            f"Client e-mail : {email_contact}\n"
            f"Rendez-vous souhaité : le {date_rdv} ({horaires_rdv})\n"
            f"Question / contexte : {question_client}\n"
        )
        res_mail = envoyer_email_reel_service_commercial(
            sujet=f"[SAV Dom One] {motif_envoi} - {num_cmd_suivi}",
            corps=corps_mail,
            pieces_jointes=sauvegardes,
        )
        if res_mail.get("envoye"):
            st.success(f"Votre commercial dédié vous contactera le {date_rdv} ({horaires_rdv}). E-mail envoyé à {res_mail['destinataire']}.")
        else:
            st.error(f"Échec envoi e-mail : {res_mail.get('raison') or res_mail.get('erreur')}")

st.divider()
st.subheader("6. Simulateur d'économies d'éclairage (Ancien éclairage vs LED)")
c_a, c_b, c_c, c_d = st.columns(4)
w_ancien = c_a.number_input("Puissance actuelle (W)", min_value=1.0, value=200.0, step=10.0)
w_led = c_b.number_input("Puissance LED (W)", min_value=0.5, value=45.0, step=5.0)
h_jour = c_c.number_input("Heures / jour", min_value=0.5, max_value=24.0, value=8.0, step=0.5)
prix_kwh = c_d.number_input("Coût kWh", min_value=0.01, value=0.22, step=0.01)

eco = simuler_economies_eclairage(w_ancien, w_led, h_jour, jours_par_an=365, cout_kwh=prix_kwh)
st.write(
    f"Réduction : **{eco['reduction_pct']} %** | "
    f"Économie annuelle : **{eco['kwh_economises_an']} kWh/an** soit **{eco['economie_annuelle']} / an** "
    f"(Ancien : {eco['kwh_ancien_an']} kWh/an vs LED : {eco['kwh_led_an']} kWh/an)."
)