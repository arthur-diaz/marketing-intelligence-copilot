import pandas as pd
import plotly.express as px
import streamlit as st

from google.cloud import bigquery

from dashboard.copilot_page import render_copilot


# Configuration

PROJECT_ID = "marketing-intelligence-copilot"
LOCATION = "EU"

st.set_page_config(
    page_title="Marketing Intelligence Copilot",
    page_icon="📊",
    layout="wide"
)


# Chargement des données

@st.cache_data(ttl=900, show_spinner=False)
def load_data(table):

    client = bigquery.Client(
        project=PROJECT_ID,
        location=LOCATION
    )

    query = f"""
        SELECT *
        FROM `{PROJECT_ID}.marketing_marts.{table}`
    """

    job_config = bigquery.QueryJobConfig(
        maximum_bytes_billed=2 * 1024**3
    )

    return client.query(
        query,
        job_config=job_config
    ).to_dataframe(
        create_bqstorage_client=False
    )


# Navigation

st.sidebar.title("Marketing Intelligence")

page = st.sidebar.radio(
    "Navigation",
    [
        "Vue d'ensemble",
        "Segmentation client",
        "Scoring client",
        "Copilot IA",
    ],
)

if st.sidebar.button("Actualiser les données"):

    load_data.clear()
    st.rerun()


# Vue d'ensemble

if page == "Vue d'ensemble":

    st.title("Vue d'ensemble")

    df = load_data("monthly_kpis")

    df["month_start"] = pd.to_datetime(
        df["month_start"]
    )

    df = df.sort_values("month_start")

    for column in [
        "gross_positive_amount",
        "net_signed_amount"
    ]:

        df[column] = df[column].astype(float)

    gross_amount = df["gross_positive_amount"].sum()

    nb_orders = df["nb_positive_orders"].sum()

    average_order_value = gross_amount / nb_orders

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Montant brut positif",
        f"£{gross_amount:,.0f}"
    )

    col2.metric(
        "Commandes positives",
        f"{nb_orders:,}"
    )

    col3.metric(
        "Panier moyen",
        f"£{average_order_value:,.2f}"
    )

    st.subheader("Évolution des montants")

    fig = px.line(
        df,
        x="month_start",
        y=[
            "gross_positive_amount",
            "net_signed_amount"
        ],
        markers=True,
        labels={
            "month_start": "Mois",
            "value": "Montant (£)",
            "variable": "Indicateur"
        }
    )

    st.plotly_chart(
        fig,
        width="stretch"
    )

    st.subheader("Évolution des commandes")

    fig = px.bar(
        df,
        x="month_start",
        y="nb_positive_orders",
        labels={
            "month_start": "Mois",
            "nb_positive_orders": "Commandes"
        }
    )

    st.plotly_chart(
        fig,
        width="stretch"
    )

    st.caption(
        "Données historiques : décembre 2011 est incomplet."
    )


# Segmentation client

elif page == "Segmentation client":

    st.title("Segmentation client")

    df = load_data("customer_intelligence")

    df["monetary_365d"] = (
        df["monetary_365d"].astype(float)
    )

    st.caption(
        f"Date de référence : {df['as_of_date'].max()}"
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Clients",
        f"{len(df):,}"
    )

    col2.metric(
        "Clients scorés",
        f"{df['is_scored'].sum():,}"
    )

    col3.metric(
        "Couverture du scoring",
        f"{df['is_scored'].mean():.1%}"
    )

    summary = (
        df.groupby("segment", as_index=False)
        .agg(
            nb_customers=("customer_id", "size"),
            nb_scored=("is_scored", "sum"),
            total_monetary=("monetary_365d", "sum"),
            avg_probability=(
                "repurchase_probability",
                "mean"
            )
        )
    )

    summary["scoring_coverage"] = (
        summary["nb_scored"]
        / summary["nb_customers"]
    )

    col1, col2 = st.columns(2)

    with col1:

        st.subheader("Répartition des clients")

        fig = px.pie(
            summary,
            names="segment",
            values="nb_customers",
            hole=0.5
        )

        st.plotly_chart(fig, width="stretch")

    with col2:

        st.subheader("Contribution monétaire sur 365 jours")

        fig = px.bar(
            summary.sort_values(
                "total_monetary",
                ascending=False
            ),
            x="segment",
            y="total_monetary",
            labels={
                "segment": "Segment",
                "total_monetary": "Montant (£)"
            }
        )

        st.plotly_chart(fig, width="stretch")

    st.subheader("Synthèse par segment")

    st.dataframe(
        summary.style.format({
            "total_monetary": "£{:,.2f}",
            "avg_probability": "{:.2%}",
            "scoring_coverage": "{:.2%}"
        }, na_rep="Non scoré"),
        hide_index=True,
        width="stretch"
    )


# Scoring client

elif page == "Scoring client":

    st.title("Scoring client")

    df = load_data("customer_intelligence")

    scored = (
        df.loc[df["is_scored"]]
        .copy()
        .sort_values("score_rank")
    )

    if scored.empty:

        st.warning("Aucun client scoré disponible.")
        st.stop()

    st.caption(
        f"Snapshot historique : "
        f"{scored['scoring_snapshot_date'].max()}"
        " — Horizon : 30 jours"
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Clients scorés",
        f"{len(scored):,}"
    )

    col2.metric(
        "Probabilité moyenne",
        f"{scored['repurchase_probability'].mean():.2%}"
    )

    col3.metric(
        "Clients du premier décile",
        int((scored["score_decile"] == 1).sum())
    )

    st.subheader("Distribution des probabilités")

    fig = px.histogram(
        scored,
        x="repurchase_probability",
        nbins=30,
        labels={
            "repurchase_probability": "Probabilité de réachat"
        }
    )

    fig.update_xaxes(tickformat=".0%")

    st.plotly_chart(fig, width="stretch")

    st.subheader("Sélection des clients")

    segments = st.multiselect(
        "Segments",
        options=sorted(scored["segment"].unique()),
        default=sorted(scored["segment"].unique())
    )

    max_decile = st.slider(
        "Décile maximum",
        min_value=1,
        max_value=10,
        value=3
    )

    filtered = scored[
        scored["segment"].isin(segments)
        & (scored["score_decile"] <= max_decile)
    ]

    st.write(f"{len(filtered):,} clients sélectionnés")

    st.dataframe(
        filtered[
            [
                "customer_id",
                "segment",
                "recency_days",
                "frequency_365d",
                "repurchase_probability",
                "score_decile",
                "top_feature_1"
            ]
        ].style.format({
            "repurchase_probability": "{:.2%}"
        }),
        hide_index=True,
        width="stretch"
    )

    # Explication individuelle

    st.subheader("Explication individuelle")

    if filtered.empty:

        st.info("Aucun client ne correspond aux filtres.")
        st.stop()

    customer_id = st.selectbox(
        "Identifiant client",
        options=filtered["customer_id"].tolist()
    )

    customer = filtered.loc[
        filtered["customer_id"] == customer_id
    ].iloc[0]

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Probabilité de réachat",
        f"{customer['repurchase_probability']:.2%}"
    )

    col2.metric(
        "Segment",
        customer["segment"]
    )

    col3.metric(
        "Décile",
        int(customer["score_decile"])
    )

    explanations = pd.DataFrame({

        "Variable": [
            customer[f"top_feature_{i}"]
            for i in range(1, 4)
        ],

        "Valeur": [
            customer[f"top_feature_{i}_value"]
            for i in range(1, 4)
        ],

        "Contribution SHAP": [
            customer[f"top_feature_{i}_shap"]
            for i in range(1, 4)
        ]
    })

    fig = px.bar(
        explanations,
        x="Contribution SHAP",
        y="Variable",
        orientation="h",
        color="Contribution SHAP",
        color_continuous_scale="RdYlGn",
        color_continuous_midpoint=0
    )

    fig.update_yaxes(autorange="reversed")

    st.plotly_chart(fig, width="stretch")

    st.dataframe(
        explanations,
        hide_index=True,
        width="stretch"
    )

    st.caption(
        "Les contributions SHAP sont exprimées "
        "sur l'échelle log-odds."
    )

# Copilot IA
elif page == "Copilot IA":

    render_copilot()