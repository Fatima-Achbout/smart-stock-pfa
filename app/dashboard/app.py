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

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

# Libellés lisibles pour les types d'actions
_ACTION_TYPE_LABELS: dict[str, str] = {
    "launch_campaign": "📣 Lancement de campagne marketing",
    "create_offer":    "🏷️ Création d'une offre promotionnelle",
    "b2b_clearance":   "🤝 Déstockage B2B (grossistes)",
    "expedite_restock":"🚚 Accélération du réapprovisionnement",
    "notify":          "🔔 Notification aux responsables",
}

# Libellés lisibles pour les noms d'agents
_AGENT_LABELS: dict[str, str] = {
    "marketing":        "Agent Marketing",
    "offer_generation": "Agent Génération d'Offres",
    "commercial":       "Agent Commercial",
    "notification":     "Agent Notification",
}

# Couleur de badge selon le statut
_STATUS_COLOR: dict[str, str] = {
    "pending":  "#f0ad4e",
    "executed": "#5cb85c",
    "rejected": "#d9534f",
}

# Clés du payload à afficher avec un libellé propre (ordre souhaité)
_PAYLOAD_LABELS: dict[str, str] = {
    "channel":            "Canal",
    "intensity":          "Intensité",
    "period":             "Période commerciale",
    "copy":               "Texte de campagne",
    "marketing_priority": "Priorité marketing",
    "discount_rate":      "Remise (%)",
    "duration_days":      "Durée (jours)",
    "justification":      "Justification",
    "volume_ratio":       "Part du stock (B2B)",
    "priority":           "Priorité",
    "coverage_days":      "Couverture restante (jours)",
    "severity":           "Sévérité",
    "subject":            "Sujet",
}


def _fetch_action(action_id: str) -> dict | None:
    """Récupère le détail d'une action via l'API."""
    try:
        r = requests.get(f"{API_URL}/actions/{action_id}", headers=HEADERS, timeout=10)
        if r.ok:
            return r.json()
    except requests.RequestException:
        pass
    return None


def _render_action_card(action: dict) -> None:
    """Affiche une carte détaillée pour une action d'agent."""
    agent_label = _AGENT_LABELS.get(action["agent_name"], action["agent_name"])
    action_label = _ACTION_TYPE_LABELS.get(action["action_type"], action["action_type"])
    status = action.get("status", "pending")
    status_color = _STATUS_COLOR.get(status, "#aaaaaa")
    created_at = action.get("created_at", "")[:19].replace("T", " ")  # lisible

    with st.container(border=True):
        # En-tête : agent + type d'action + badge statut
        header_col, badge_col = st.columns([4, 1])
        with header_col:
            st.markdown(f"**{action_label}**")
            st.caption(f"🤖 {agent_label}  ·  🆔 `{action['id'][:12]}…`  ·  🕐 {created_at}")
        with badge_col:
            st.markdown(
                f"<span style='background:{status_color};color:white;padding:3px 10px;"
                f"border-radius:12px;font-size:0.8em;font-weight:bold;'>"
                f"{status.upper()}</span>",
                unsafe_allow_html=True,
            )

        # Détails du payload
        payload = action.get("payload", {})
        if payload:
            st.markdown("**Détails de la recommandation :**")
            rows = []
            for key, label in _PAYLOAD_LABELS.items():
                if key in payload:
                    value = payload[key]
                    # Formatage spécial pour certaines clés
                    if key == "discount_rate":
                        value = f"{float(value):.0%}"
                    elif key == "marketing_priority":
                        value = f"{float(value):.0%}"
                    elif key == "volume_ratio":
                        value = f"{float(value):.0%}"
                    rows.append({"Paramètre": label, "Valeur": str(value)})
            # Clés inconnues non listées : les afficher quand même
            known_keys = set(_PAYLOAD_LABELS.keys()) | {"product_id"}
            for key, value in payload.items():
                if key not in known_keys:
                    rows.append({"Paramètre": key, "Valeur": str(value)})
            if rows:
                st.dataframe(
                    pd.DataFrame(rows),
                    use_container_width=True,
                    hide_index=True,
                )


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------

st.set_page_config(page_title="Smart-Stock-AI", page_icon="📦", layout="wide")
st.title("📦 Smart-Stock-AI — Surveillance du surstock")

with st.sidebar:
    st.header("Paramètres")
    horizon = st.slider("Horizon de prévision (jours)", 7, 90, 30)
    st.caption("Le contexte temporel (période commerciale) est résolu côté serveur.")

# Chargement de l'inventaire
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

# ---------------------------------------------------------------------------
# Évaluation
# ---------------------------------------------------------------------------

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

        # --- Métriques principales ---
        st.divider()
        st.subheader("Résultat de l'évaluation")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("P(surstock élevé)",  f"{data['overstock_probability']:.0%}")
        c2.metric("P(risque faible)",   f"{data['risk_low']:.0%}")
        c3.metric("Événements émis",    len(data["events_emitted"]))
        c4.metric("Actions proposées",  len(data["action_ids"]))

        # --- Événements détectés ---
        if data["events_emitted"]:
            st.warning("⚠️ Événements détectés : " + ", ".join(data["events_emitted"]))
        else:
            st.success("✅ Aucun risque détecté sur cet horizon.")

        # --- Actions des agents ---
        if data["action_ids"]:
            st.divider()
            st.subheader(f"🤖 Actions recommandées par les agents IA ({len(data['action_ids'])})")
            st.caption(
                "Ces actions sont des **propositions** (statut `pending`). "
                "Elles ne sont pas exécutées automatiquement."
            )

            actions = []
            with st.spinner("Chargement des détails des actions…"):
                for action_id in data["action_ids"]:
                    action = _fetch_action(action_id)
                    if action:
                        actions.append(action)

            if actions:
                for action in actions:
                    _render_action_card(action)
            else:
                st.warning("Impossible de récupérer le détail des actions.")
        else:
            st.info("Aucune action générée pour cette évaluation.")

    else:
        st.error(f"Échec de l'évaluation ({r.status_code})")
