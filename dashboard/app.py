"""Point d'entrée Streamlit : navigation et accès aux tables analytiques."""

import logging

import streamlit as st
from google.cloud import bigquery

from dashboard.theme import apply_theme, sidebar_brand, sidebar_context
from dashboard.views import render_overview, render_segments, render_scoring, render_retention

PROJECT_ID = "marketing-intelligence-copilot"
LOCATION = "EU"
AUTHORIZED_TABLES = frozenset({"monthly_kpis", "customer_intelligence", "cohort_retention"})
logger = logging.getLogger(__name__)

st.set_page_config(
    page_title="Marketing Intelligence Copilot",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_data(ttl=900, show_spinner=False)
def load_data(table):
    if table not in AUTHORIZED_TABLES:
        raise ValueError(f"Table non autorisée : {table}")
    client = bigquery.Client(project=PROJECT_ID, location=LOCATION)
    query = f"SELECT * FROM `{PROJECT_ID}.marketing_marts.{table}`"
    job_config = bigquery.QueryJobConfig(maximum_bytes_billed=2 * 1024**3)
    return client.query(query, job_config=job_config).to_dataframe(
        create_bqstorage_client=False
    )


def get_data(table):
    try:
        with st.spinner("Chargement des données…"):
            return load_data(table)
    except Exception:
        logger.exception("Impossible de charger la table analytique %s.", table)
        st.error(
            "Impossible de charger les données. Vérifiez la connexion BigQuery "
            "et les autorisations, puis actualisez les données."
        )
        st.stop()


apply_theme()

PAGES = [
    ("overview", "Vue d’ensemble", ":material/space_dashboard:"),
    ("segments", "Segmentation client", ":material/groups:"),
    ("retention", "Rétention", ":material/monitoring:"),
    ("scoring", "Scoring client", ":material/insights:"),
    ("copilot", "Copilot IA", ":material/auto_awesome:"),
]

PAGE_STATE = "mi_active_page"
if st.session_state.get(PAGE_STATE) not in {item[0] for item in PAGES}:
    st.session_state[PAGE_STATE] = "overview"


def navigate(page_id):
    st.session_state[PAGE_STATE] = page_id


with st.sidebar:
    sidebar_brand()
    with st.container(key="mi_navigation"):
        for page_id, label, icon in PAGES:
            st.button(
                label,
                icon=icon,
                key=f"mi_nav_{page_id}",
                type="primary" if st.session_state[PAGE_STATE] == page_id else "tertiary",
                width="stretch",
                on_click=navigate,
                args=(page_id,),
            )
    with st.container(key="mi_refresh"):
        if st.button("Actualiser les données", icon=":material/refresh:", width="stretch"):
            load_data.clear()
            st.rerun()
    sidebar_context()

page = st.session_state[PAGE_STATE]

if page == "overview":
    render_overview(get_data("monthly_kpis"))
elif page == "segments":
    render_segments(get_data("customer_intelligence"))
elif page == "retention":
    render_retention(get_data("cohort_retention"))
elif page == "scoring":
    render_scoring(get_data("customer_intelligence"))
elif page == "copilot":
    from dashboard.copilot_page import render_copilot

    render_copilot()
