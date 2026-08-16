"""Dashboard Streamlit : vue stocks, risques, événements et actions.

Lancement : streamlit run app/dashboard/app.py
Pourquoi Streamlit : coût de développement minimal pour une interface de
démonstration ; aucune logique métier ici, seulement de la lecture via l'API.
"""

from __future__ import annotations

import os

import pandas as pd
import requests
import streamlit as st

API_URL = os.environ.get("SSA_API_URL", "http://localhost:8000")
API_KEY = os.environ.get("SSA_API_KEY", "")
HEADERS = {"X-API-Key": API_KEY}

st.set_page_config(page_title="Smart-Stock-AI", page_icon="📦", layout="wide")
st.title("📦 Smart-Stock-AI — Surveillance du surstock")

with st.sidebar:
    st.header("Paramètres")
    horizon = st.slider("Horizon de prévision (jours)", 7, 90, 30)
    st.caption("Le contexte temporel (période commerciale) est résolu côté serveur.")

try:
    resp = requests.get(f"{API_URL}/products", headers=HEADERS, timeout=10)
    resp.raise_for_status()
    products = resp.json()
except requests.RequestException as exc:
    st.error(f"API injoignable : {exc}")
    st.stop()

if not products:
    st.info("Aucun produit. Créez-en un via POST /products.")
    st.stop()

df = pd.DataFrame(products)
st.subheader("Inventaire")
st.dataframe(df, use_container_width=True, hide_index=True)

selected = st.selectbox("Produit à évaluer", df["sku"].tolist())
if st.button("Lancer l'évaluation", type="primary"):
    product_id = df.loc[df["sku"] == selected, "id"].iloc[0]
    r = requests.post(
        f"{API_URL}/products/{product_id}/evaluate",
        headers=HEADERS,
        json={"horizon_days": horizon},
        timeout=30,
    )
    if r.ok:
        data = r.json()
        c1, c2, c3 = st.columns(3)
        c1.metric("P(surstock élevé)", f"{data['overstock_probability']:.0%}")
        c2.metric("Événements émis", len(data["events_emitted"]))
        c3.metric("Actions orchestrées", len(data["action_ids"]))
        if data["events_emitted"]:
            st.warning("Événements : " + ", ".join(data["events_emitted"]))
        else:
            st.success("Aucun risque détecté sur l'horizon.")
    else:
        st.error(f"Échec de l'évaluation ({r.status_code})")
