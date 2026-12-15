import requests
import streamlit as st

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