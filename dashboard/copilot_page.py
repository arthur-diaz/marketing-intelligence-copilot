import logging

import pandas as pd
import streamlit as st

from copilot.agent import AgentResponse
from copilot.conversation import CopilotConversation
from dashboard.chart_renderer import build_chart


logger = logging.getLogger(__name__)

SESSION_KEY = "marketing_copilot_conversation"


def format_bytes(
    value: int | None,
) -> str:

    if value is None:
        return "Non disponible"

    return f"{value / 1024**2:.2f} Mio"


def render_response(
    response: AgentResponse,
    turn_index: int,
):

    # Réponse métier

    if response.status == "error":

        st.error(response.answer)

    elif response.status == "partial":

        st.warning(response.answer)

    else:

        st.write(response.answer)

    # Résultats BigQuery

    result = response.query_result

    if result is not None:

        if result.rows:

            figure = build_chart(
                rows=result.rows,
                chart=getattr(response, "chart", None),
                truncated=result.truncated,
            )

            if figure is not None:

                st.plotly_chart(
                    figure,
                    width="stretch",
                    theme="streamlit",
                    key=f"copilot_chart_{turn_index}",
                )

        if result.rows:

            df = pd.DataFrame(
                result.rows,
                columns=result.columns,
            )

            column_config = {}

            if "repurchase_probability" in df.columns:

                column_config["repurchase_probability"] = (
                    st.column_config.NumberColumn(
                        "Probabilité de réachat",
                        format="percent",
                    )
                )

            with st.expander(
                "Données retournées",
                expanded=True,
            ):

                st.dataframe(
                    df,
                    width="stretch",
                    hide_index=True,
                    column_config=column_config,
                    key=f"copilot_results_{turn_index}",
                )

                st.caption(
                    f"{result.returned_rows} ligne(s) affichée(s) "
                    f"sur {result.total_rows} retournée(s) "
                    f"par la requête SQL."
                )

        if result.truncated:

            st.warning(
                "Une partie seulement des résultats est affichée."
            )

    # Limites

    if response.limitations:

        with st.expander("Limites de l'analyse"):

            for limitation in response.limitations:

                st.write(f"- {limitation}")

    # SQL et métadonnées

    if response.sql:

        with st.expander("SQL et métadonnées"):

            st.code(
                response.sql,
                language="sql",
            )

            if response.tables:

                st.write("**Sources :**")

                for table in response.tables:

                    st.caption(table)

            if result is not None:

                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "Volume estimé",
                    format_bytes(result.estimated_bytes),
                )

                col2.metric(
                    "Volume traité",
                    format_bytes(result.total_bytes_processed),
                )

                col3.metric(
                    "Volume facturable",
                    format_bytes(result.total_bytes_billed),
                )

                st.caption(
                    f"Job BigQuery : {result.job_id}"
                )

                st.caption(
                    f"Cache BigQuery : "
                    f"{'Oui' if result.cache_hit else 'Non'}"
                )


def render_copilot():

    st.title("Marketing Intelligence Copilot")

    st.caption(
        "Analyse des ventes, segmentation et prédictions "
        "de réachat — données historiques 2009-2011."
    )

    # Récupération de la conversation existante

    conversation = st.session_state.get(SESSION_KEY)

    # Réinitialisation de la conversation

    if st.button(
        "Nouvelle conversation",
        key="copilot_reset",
    ):

        if conversation is not None:

            conversation.reset()

        st.rerun()

    # Écran initial

    if conversation is None or not conversation.history:

        st.subheader("Comment puis-je vous aider ?")

        st.markdown(
            """
            Exemples de questions :

            - Quel est le montant brut des ventes en novembre 2010 ?
            - Quels segments clients génèrent le plus de valeur ?
            - Quels sont les 10 clients les plus susceptibles de racheter ?
            - Quel est le taux de rétention de la cohorte de janvier 2010 ?
            """
        )

    # Affichage de l'historique

    if conversation is not None:

        for index, turn in enumerate(conversation.history):

            with st.chat_message("user"):

                st.write(turn.message)

            with st.chat_message("assistant"):

                render_response(
                    turn.response,
                    turn_index=index,
                )

        if conversation.pending_question is not None:

            st.caption(
                "Une précision est attendue. "
                "Pour changer de sujet, démarrez "
                "une nouvelle conversation."
            )

    # Saisie d'une nouvelle question

    question = st.chat_input(
        "Posez une question sur les données...",
        key="copilot_chat_input",
    )

    if not question:

        return

    with st.chat_message("user"):

        st.write(question)

    with st.chat_message("assistant"):

        try:

            with st.spinner("Analyse des données en cours..."):

                if conversation is None:

                    conversation = CopilotConversation()

                    st.session_state[SESSION_KEY] = conversation

                response = conversation.send(question)

            render_response(
                response,
                turn_index=len(conversation.history) - 1,
            )

        except Exception:

            logger.exception(
                "Erreur dans l'interface Copilot."
            )

            st.error(
                "Le Copilot est temporairement indisponible."
            )