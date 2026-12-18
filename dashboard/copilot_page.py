"""Interface conversationnelle du Copilot, sans modification de l'agent."""

import logging

import pandas as pd
import streamlit as st

from copilot.agent import AgentResponse
from copilot.conversation import CopilotConversation
from dashboard.chart_renderer import build_chart
from dashboard.theme import card, page_header, plot, style_figure

logger = logging.getLogger(__name__)
SESSION_KEY = "marketing_copilot_conversation"

EXAMPLE_QUESTIONS = (
    "Quel est le montant brut positif des ventes en novembre 2010 ?",
    "Quels segments clients génèrent le plus de valeur ?",
    "Quels sont les 10 clients les plus susceptibles de racheter à 30 jours ?",
    "Quel est le taux de rétention de la cohorte de janvier 2010 à M3 ?",
)


def format_bytes(value: int | None) -> str:
    if value is None:
        return "Non disponible"
    return f"{value / 1024**2:.2f}".replace(".", ",") + " Mio"


def render_response(response: AgentResponse, turn_index: int):
    # Le texte et les résultats proviennent de l'agent existant.
    if response.status == "error":
        st.error(response.answer)
    elif response.status == "partial":
        st.warning(response.answer)
    elif response.status == "unsupported":
        st.info(response.answer)
    else:
        st.write(response.answer)

    result = response.query_result

    if result is not None and result.rows:
        figure = build_chart(
            rows=result.rows,
            chart=getattr(response, "chart", None),
            truncated=result.truncated,
        )

        if figure is not None:
            style_figure(figure, height=380, top=65)
            plot(figure, key=f"copilot_chart_{turn_index}")

        df = pd.DataFrame(result.rows, columns=result.columns)
        column_config = {}
        # Formats uniquement pour les noms d'indicateurs définis dans le catalogue.
        # Les autres alias générés par SQL sont laissés inchangés.
        display_formats = {
            "gross_positive_amount": ("Ventes brutes positives (£)", "£ %.2f"),
            "net_signed_amount": ("Montant net signé (£)", "£ %.2f"),
            "average_order_value": ("Panier moyen (£)", "£ %.2f"),
            "monetary_365d": ("Montant sur 365 j (£)", "£ %.2f"),
            "repurchase_probability": ("Probabilité de réachat", "percent"),
            "retention_rate": ("Taux de rétention", "percent"),
            "identified_order_rate": ("Commandes identifiées", "percent"),
            "nb_positive_orders": ("Commandes positives", "%d"),
            "nb_active_identified_customers": ("Clients actifs identifiés", "%d"),
            "cohort_size": ("Taille de cohorte", "%d"),
            "active_customers": ("Clients actifs", "%d"),
        }
        for column, (label, number_format) in display_formats.items():
            if column not in df:
                continue
            numeric = pd.to_numeric(df[column], errors="coerce")
            if numeric.notna().sum() == df[column].notna().sum():
                df[column] = numeric
                column_config[column] = st.column_config.NumberColumn(label, format=number_format)

        with st.expander(
            f"Données BigQuery · {result.returned_rows} ligne(s)",
            expanded=figure is None and result.returned_rows > 1,
        ):
            st.dataframe(
                df,
                width="stretch",
                hide_index=True,
                column_config=column_config,
                key=f"copilot_results_{turn_index}",
            )
            st.caption(
                f"{result.returned_rows} ligne(s) affichée(s) sur "
                f"{result.total_rows} retournée(s) par la requête SQL."
            )

    if result is not None and result.truncated:
        st.warning("Une partie seulement des résultats est affichée.")

    if response.limitations:
        with st.expander("Limites de l’analyse"):
            for limitation in response.limitations:
                st.write(f"- {limitation}")

    if response.sql:
        with st.expander("Requête SQL et sources"):
            st.code(response.sql, language="sql")
            if response.tables:
                st.write("**Tables interrogées**")
                for table in response.tables:
                    st.caption(table)

            if result is not None:
                cols = st.columns(3)
                for col, label, value in zip(
                    cols,
                    ("Volume estimé", "Volume traité", "Volume facturable"),
                    (result.estimated_bytes, result.total_bytes_processed, result.total_bytes_billed),
                ):
                    col.metric(label, format_bytes(value))

                cache = (
                    "Non disponible" if result.cache_hit is None
                    else ("Oui" if result.cache_hit else "Non")
                )
                st.caption(f"Job BigQuery : {result.job_id or 'Non disponible'} · Cache : {cache}")


def render_copilot():
    header, action = st.columns([3, 1], gap="medium", vertical_alignment="center")
    with header:
        page_header(
            "Copilot IA",
            "Interrogez les données de ventes, de segmentation et de réachat en langage naturel.",
        )

    conversation = st.session_state.get(SESSION_KEY)

    with action:
        if st.button(
            "Nouvelle conversation",
            icon=":material/add:",
            width="stretch",
            key="copilot_reset",
        ):
            if conversation is not None:
                conversation.reset()
            st.rerun()

    st.caption(
        "BigQuery · données historiques 2009–2011 · requêtes SQL en lecture seule. "
        "Les résultats dépendent des données disponibles."
    )

    selected_question = None
    if conversation is None or not conversation.history:
        with card("copilot_examples"):
            st.subheader("Posez votre première question")
            st.markdown("Choisissez une question suggérée ou formulez la vôtre.")
            for start in range(0, len(EXAMPLE_QUESTIONS), 2):
                cols = st.columns(2, gap="medium")
                for offset, col in enumerate(cols):
                    index = start + offset
                    if index < len(EXAMPLE_QUESTIONS):
                        question = EXAMPLE_QUESTIONS[index]
                        if col.button(
                            question, key=f"copilot_example_{index}", width="stretch",
                        ):
                            selected_question = question

    if conversation is not None:
        for index, turn in enumerate(conversation.history):
            with st.chat_message("user", avatar=":material/person:"):
                st.write(turn.message)

            with st.chat_message("assistant", avatar=":material/auto_awesome:"):
                render_response(turn.response, turn_index=index)

        if conversation.pending_question is not None:
            st.info(
                "Une précision est attendue. Répondez à la question de clarification "
                "ou démarrez une nouvelle conversation pour changer de sujet."
            )

    typed_question = st.chat_input(
        "Posez une question sur les données…",
        key="copilot_chat_input",
    )
    question = typed_question or selected_question
    if not question or not question.strip():
        return

    with st.chat_message("user", avatar=":material/person:"):
        st.write(question)

    with st.chat_message("assistant", avatar=":material/auto_awesome:"):
        try:
            with st.spinner("Analyse des données en cours…"):
                if conversation is None:
                    conversation = CopilotConversation()
                    st.session_state[SESSION_KEY] = conversation
                conversation.send(question)
        except Exception:
            logger.exception("Erreur dans l’interface Copilot.")
            st.error("Le Copilot est temporairement indisponible.")
            return

    # L'historique devient la source unique de rendu après l'envoi.
    # Cela retire immédiatement les suggestions et affiche l'état de clarification.
    st.rerun()
