"""Pages analytiques : pilotage, segmentation, rétention et ciblage."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.analytics import (
    SEGMENT_COLORS,
    FEATURE_LABELS,
    cohort_matrix,
    cohort_summary,
    date_label,
    individual_explanations,
    money,
    month_label,
    number,
    percent,
    prepare_cohorts,
    prepare_customers,
    prepare_monthly,
    sales_summary,
    scored_customers,
    segment_summary,
    shortlist,
    weighted_retention,
)
from dashboard.theme import BLUE, INK, RED, TEAL, card, filter_panel, page_header, plot, style_figure


def _month_range(df: pd.DataFrame, column: str, *, key: str):
    dates = sorted(pd.Timestamp(x) for x in df[column].dropna().unique())
    if not dates:
        return None
    if len(dates) == 1:
        st.caption(f"Période : {month_label(dates[0])}")
        return dates[0], dates[0]
    return st.select_slider(
        "Période d’analyse",
        options=dates,
        value=(dates[0], dates[-1]),
        format_func=month_label,
        key=key,
    )


def _metric_row(items: list[tuple[str, str]]) -> None:
    for column, (label, value) in zip(st.columns(len(items), gap="medium"), items):
        column.metric(label, value)


def _col_number(label: str, format: str = "%d"):
    return st.column_config.NumberColumn(label, format=format)


def _compact_gbp(value) -> str:
    if pd.isna(value):
        return "—"
    if abs(value) >= 1_000_000:
        return f"£{number(value / 1_000_000, 2)} M"
    if abs(value) >= 1_000:
        return f"£{number(value / 1_000, 1)} k"
    return money(value, 0)


def render_overview(raw: pd.DataFrame) -> None:
    page_header(
        "Performance commerciale",
        "Suivi des ventes et des commandes sur la période sélectionnée.",
    )
    if raw.empty:
        st.info("Aucune donnée commerciale disponible.")
        return

    df = prepare_monthly(raw)
    with filter_panel("overview"):
        period = _month_range(df, "month_start", key="overview_period")
        if period is None:
            st.info("Aucune période disponible.")
            return
        start, end = period
        df = df.loc[df["month_start"].between(start, end)].copy()
        st.caption(f"{number(len(df))} mois observés · montants en GBP")

    summary = sales_summary(df)
    _metric_row([
        ("Ventes brutes positives", money(summary["gross"])),
        ("Montant net signé", money(summary["net"])),
        ("Commandes positives", number(summary["orders"])),
        ("Panier moyen", money(summary["average_order"], 2)),
    ])

    chart_left, chart_right = st.columns([1.58, 1], gap="medium")
    with chart_left:
        with card("sales"):
            st.subheader("Évolution des ventes")
            st.caption("Montants mensuels bruts positifs et nets signés")
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=df["month_start"], y=df["gross_positive_amount"],
                name="Brut positif", mode="lines+markers",
                line=dict(color=TEAL, width=3), marker=dict(size=6),
                fill="tozeroy", fillcolor="rgba(8,127,140,0.07)",
                hovertemplate="%{x|%m/%Y} : £%{y:,.2f}<extra>Brut positif</extra>",
            ))
            fig.add_trace(go.Scatter(
                x=df["month_start"], y=df["net_signed_amount"],
                name="Net signé", mode="lines+markers",
                line=dict(color=BLUE, width=2, dash="dot"), marker=dict(size=5),
                hovertemplate="%{x|%m/%Y} : £%{y:,.2f}<extra>Net signé</extra>",
            ))
            style_figure(fig, legend=True, top=45, height=385)
            fig.update_yaxes(tickprefix="£", tickformat="~s")
            fig.update_xaxes(tickformat="%m/%Y", nticks=8)
            plot(fig, key="overview_sales")
    with chart_right:
        with card("orders"):
            st.subheader("Volume de commandes")
            st.caption("Nombre de commandes positives par mois")
            fig = go.Figure(go.Bar(
                x=df["month_start"], y=df["nb_positive_orders"],
                marker_color=BLUE,
                hovertemplate="%{x|%m/%Y} : %{y:,d} commandes<extra></extra>",
            ))
            style_figure(fig, height=385, top=45)
            fig.update_yaxes(tickformat="~s", rangemode="tozero")
            fig.update_xaxes(tickformat="%m/%Y", nticks=5)
            plot(fig, key="overview_orders")

    if (df["month_start"].dt.to_period("M") == pd.Period("2011-12")).any():
        st.info("Décembre 2011 est incomplet : les transactions s'arrêtent le 9 décembre.")

    with st.expander("Détail mensuel des indicateurs"):
        detail = df[[
            "month_start", "gross_positive_amount", "net_signed_amount", "nb_positive_orders",
        ]].copy()
        detail["panier_moyen"] = (
            detail["gross_positive_amount"] /
            detail["nb_positive_orders"].where(detail["nb_positive_orders"] > 0)
        )
        st.dataframe(
            detail, hide_index=True, width="stretch",
            column_config={
                "month_start": st.column_config.DateColumn("Mois", format="MM/YYYY"),
                "gross_positive_amount": _col_number("Ventes brutes (£)", "£ %.2f"),
                "net_signed_amount": _col_number("Montant net (£)", "£ %.2f"),
                "nb_positive_orders": _col_number("Commandes"),
                "panier_moyen": _col_number("Panier moyen (£)", "£ %.2f"),
            },
        )
    st.caption("Ventes brutes positives et montant net signé ne sont ni une marge ni un bénéfice.")


def render_segments(raw: pd.DataFrame) -> None:
    if raw.empty:
        page_header("Segmentation client", "Segmentation RFM : récence, fréquence, montant.")
        st.info("Aucune donnée client disponible.")
        return

    df = prepare_customers(raw)
    page_header(
        "Segmentation client",
        f"Analyse RFM · date de référence : {date_label(df['as_of_date'].max())}.",
    )
    segments = sorted(df["segment"].unique().tolist())
    with filter_panel("segments"):
        selected = st.multiselect("Segments à comparer", segments, default=segments, key="rfm_segments")
    filtered = df.loc[df["segment"].isin(selected)].copy()

    if filtered.empty:
        st.info("Sélectionnez au moins un segment pour afficher l’analyse.")
        return

    summary = segment_summary(filtered)
    _metric_row([
        ("Clients identifiés", number(len(filtered))),
        ("Clients scorés", number(filtered["is_scored"].sum())),
        ("Couverture du scoring", percent(filtered["is_scored"].mean())),
        ("Achats sur 365 jours", money(filtered["monetary_365d"].sum())),
    ])

    left, right = st.columns(2, gap="medium")
    with left:
        with card("segment_count"):
            st.subheader("Répartition des clients")
            st.caption("Effectifs par segment RFM")
            fig = go.Figure(go.Bar(
                x=summary["nb_customers"], y=summary["segment"], orientation="h",
                marker_color=[SEGMENT_COLORS.get(x, "#A4B1C2") for x in summary["segment"]],
                text=[number(x) for x in summary["nb_customers"]],
                textposition="outside", cliponaxis=False,
                hovertemplate="%{y} : %{x:,d} clients<extra></extra>",
            ))
            style_figure(fig, grid="x", height=370)
            fig.update_yaxes(autorange="reversed")
            fig.update_xaxes(range=[0, max(1, summary["nb_customers"].max() * 1.22)], tickformat="~s")
            plot(fig, key="segments_count")
    with right:
        with card("segment_value"):
            st.subheader("Contribution monétaire")
            st.caption("Montants bruts positifs des clients identifiés sur 365 jours")
            # Même ordre que le graphique des effectifs pour permettre la comparaison.
            fig = go.Figure(go.Bar(
                x=summary["total_monetary"], y=summary["segment"], orientation="h",
                marker_color=[SEGMENT_COLORS.get(x, "#A4B1C2") for x in summary["segment"]],
                text=[_compact_gbp(v) for v in summary["total_monetary"]],
                textposition="outside", cliponaxis=False,
                hovertemplate="%{y} : £%{x:,.2f}<extra></extra>",
            ))
            style_figure(fig, grid="x", height=370)
            fig.update_yaxes(autorange="reversed")
            fig.update_xaxes(
                tickprefix="£", tickformat="~s",
                range=[0, max(1, summary["total_monetary"].max() * 1.24)],
            )
            plot(fig, key="segments_value")

    with card("segment_summary"):
        st.subheader("Synthèse par segment")
        total = summary["total_monetary"].sum()
        if total > 0:
            leading = summary.loc[summary["total_monetary"].idxmax()]
            st.caption(
                f"{leading['segment']} : {percent(leading['nb_customers'] / len(filtered))} "
                f"des clients et {percent(leading['total_monetary'] / total)} des achats "
                "du périmètre sélectionné."
            )
        st.dataframe(
            summary, hide_index=True, width="stretch",
            column_config={
                "segment": "Segment RFM",
                "nb_customers": _col_number("Clients"),
                "nb_scored": _col_number("Clients scorés"),
                "total_monetary": _col_number("Montant sur 365 j", "£ %.2f"),
                "avg_probability": _col_number("Probabilité moyenne¹", "percent"),
                "scoring_coverage": _col_number("Couverture scoring", "percent"),
            },
        )
        st.caption(
            "¹ Moyenne des probabilités disponibles uniquement. "
            "Un client non scoré n’a pas une probabilité égale à zéro."
        )


def render_retention(raw: pd.DataFrame) -> None:
    page_header(
        "Analyse de la rétention",
        "Évolution de l’activité des cohortes depuis leur premier achat observé.",
    )
    if raw.empty:
        st.info("Aucune donnée de rétention disponible.")
        return

    df = prepare_cohorts(raw)
    with filter_panel("retention"):
        period = _month_range(df, "cohort_month", key="cohort_period")
        if period is None:
            st.info("Aucune cohorte disponible.")
            return
        start, end = period
        df = df.loc[df["cohort_month"].between(start, end)]
        max_available = int(df["month_number"].max())
        if max_available:
            max_age = st.slider(
                "Âge maximal affiché (mois)",
                min_value=1, max_value=max_available, value=min(12, max_available),
                key="cohort_age",
            ) if max_available > 1 else 1
        else:
            max_age = 0

    summary = cohort_summary(df)
    _metric_row([
        ("Cohortes sélectionnées", number(summary["cohorts"])),
        ("Clients à M0", number(summary["initial_customers"])),
        ("Rétention pondérée à M1", percent(summary["retention_m1"])),
        ("Cohortes observées à M1", number(summary["m1_cohorts"])),
    ])

    displayed = df.loc[df["month_number"] <= max_age]
    matrix = cohort_matrix(displayed).reindex(columns=list(range(max_age + 1)))
    with card("heatmap"):
        st.subheader("Matrice de rétention")
        st.caption("Part des clients de chaque cohorte actifs au mois d’ancienneté indiqué.")
        fig = go.Figure(go.Heatmap(
            z=matrix.to_numpy(dtype=float),
            x=[f"M{int(age)}" for age in matrix.columns],
            y=[month_label(x) for x in matrix.index],
            zmin=0, zmax=1,
            colorscale=[
                [0, "#F4F7FA"], [0.08, "#DFEDF0"],
                [0.22, "#ADD8DC"], [0.45, "#79BEC5"], [1, "#65AEB4"],
            ],
            xgap=2, ygap=2, hoverongaps=False,
            texttemplate="%{z:.0%}", textfont=dict(size=11, color=INK),
            colorbar=dict(
                title="Actifs", tickformat=".0%", len=0.68, thickness=12,
                outlinewidth=0,
            ),
            hovertemplate="Cohorte %{y} · %{x}<br>Rétention : %{z:.1%}<extra></extra>",
        ))
        style_figure(fig, grid="none", height=max(330, min(940, 95 + len(matrix) * 29)))
        fig.update_xaxes(side="top", tickangle=-35 if max_age > 15 else 0)
        fig.update_yaxes(autorange="reversed")
        plot(fig, key="cohort_heatmap")
        st.caption("Une cellule vide correspond à un mois non observé ; elle ne vaut pas 0 %.")

    trend = weighted_retention(displayed)
    with card("retention_trend"):
        st.subheader("Rétention pondérée")
        st.caption("Clients actifs / taille totale des cohortes observées à chaque âge.")
        fig = go.Figure(go.Scatter(
            x=trend["month_number"], y=trend["retention"],
            mode="lines+markers", line=dict(color=TEAL, width=3),
            marker=dict(size=7), fill="tozeroy", fillcolor="rgba(8,127,140,.07)",
            customdata=trend["nb_cohorts"],
            hovertemplate="M%{x} : %{y:.1%}<br>%{customdata} cohortes observées<extra></extra>",
        ))
        style_figure(fig, height=320)
        fig.update_yaxes(tickformat=".0%", range=[0, 1.05])
        fig.update_xaxes(dtick=1, tickprefix="M")
        plot(fig, key="cohort_weighted")
        st.caption(
            "Le périmètre des cohortes peut varier selon leur âge. "
            "Le premier achat est le premier achat observé dans l’historique, "
            "pas nécessairement l’acquisition réelle du client."
        )
    if "activity_month" in displayed:
        activity = pd.to_datetime(displayed["activity_month"]).dt.to_period("M")
        if (activity == pd.Period("2011-12")).any():
            st.caption("Décembre 2011 est une période calendaire incomplète.")


def render_scoring(raw: pd.DataFrame) -> None:
    if raw.empty:
        page_header("Scoring de réachat", "Priorisation des clients à 30 jours.")
        st.info("Aucune donnée client disponible.")
        return

    df = prepare_customers(raw)
    scored = scored_customers(df)
    date = (
        date_label(scored["scoring_snapshot_date"].max())
        if not scored.empty else "Non disponible"
    )
    page_header(
        "Scoring de réachat",
        f"Propension naturelle au réachat à 30 jours · snapshot historique : {date}.",
    )
    if scored.empty:
        st.warning("Aucun client avec une prédiction disponible.")
        return

    discrepant = int(df["is_scored"].sum()) - len(scored)
    if discrepant > 0:
        st.warning(f"{number(discrepant)} client(s) au statut scoré sans probabilité disponible.")

    _metric_row([
        ("Clients scorés", number(len(scored))),
        ("Probabilité moyenne", percent(scored["repurchase_probability"].mean())),
        ("Clients du meilleur décile", number((scored["score_decile"] == 1).sum())),
        ("Couverture client", percent(len(scored) / len(df))),
    ])

    left, right = st.columns([1.35, 1], gap="medium")
    with left:
        with card("distribution"):
            st.subheader("Distribution des probabilités")
            st.caption("Population scorée, répartition de la propension au réachat")
            fig = go.Figure(go.Histogram(
                x=scored["repurchase_probability"],
                xbins=dict(start=0, end=1, size=0.05),
                marker_color=TEAL,
                hovertemplate="Probabilité : %{x}<br>Clients : %{y:,d}<extra></extra>",
            ))
            style_figure(fig, height=315)
            fig.update_xaxes(tickformat=".0%", range=[0, 1], dtick=0.2)
            fig.update_yaxes(tickformat="~s", rangemode="tozero")
            plot(fig, key="scoring_probabilities")
    with right:
        with card("decile"):
            st.subheader("Score moyen par décile")
            st.caption("Décile 1 = probabilités les plus élevées")
            deciles = scored.groupby("score_decile", as_index=False).agg(
                probability=("repurchase_probability", "mean"),
                customers=("customer_id", "size"),
            ).sort_values("score_decile")
            fig = go.Figure(go.Bar(
                x=[f"D{int(i)}" for i in deciles["score_decile"]],
                y=deciles["probability"],
                customdata=deciles["customers"],
                marker_color=[TEAL if i == 1 else "#A4BEC8" for i in deciles["score_decile"]],
                text=[percent(x, 0) for x in deciles["probability"]],
                textposition="outside", cliponaxis=False,
                hovertemplate="%{x} : %{y:.1%}<br>%{customdata} clients<extra></extra>",
            ))
            style_figure(fig, height=315)
            fig.update_yaxes(tickformat=".0%", range=[0, 1.08])
            plot(fig, key="scoring_deciles")

    with card("selection"):
        st.subheader("Sélection des clients")
        left_filter, right_filter = st.columns([1.5, 1])
        segments = sorted(scored["segment"].unique().tolist())
        with left_filter:
            selected = st.multiselect("Segments", segments, default=segments, key="scoring_segments")
        with right_filter:
            max_decile = st.slider(
                "Décile maximum", min_value=1, max_value=10, value=3, key="scoring_max_decile",
            )
        filtered = shortlist(scored, selected, max_decile)

        st.caption(f"{number(len(filtered))} clients sélectionnés sur {number(len(scored))} scorés")

        columns = [
            "customer_id", "segment", "recency_days", "frequency_365d",
            "repurchase_probability", "score_decile", "top_feature_1",
        ]
        detail = filtered[columns].copy()
        display_detail = detail.copy()
        display_detail["top_feature_1"] = display_detail["top_feature_1"].map(
            lambda feature: FEATURE_LABELS.get(str(feature), feature) if pd.notna(feature) else None
        )
        st.dataframe(
            display_detail, hide_index=True, width="stretch",
            column_config={
                "customer_id": "Client",
                "segment": "Segment",
                "recency_days": _col_number("Récence (jours)"),
                "frequency_365d": _col_number("Fréquence sur 365 j"),
                "repurchase_probability": _col_number("Probabilité à 30 j", "percent"),
                "score_decile": _col_number("Décile"),
                "top_feature_1": "Premier facteur SHAP",
            },
            height=330,
        )

        if not filtered.empty:
            st.download_button(
                "Exporter la sélection (CSV)",
                data=detail.to_csv(index=False, sep=";").encode("utf-8-sig"),
                file_name="clients_selectionnes.csv",
                mime="text/csv",
                icon=":material/download:",
                key="scoring_export",
            )

    if filtered.empty:
        st.info("Aucun client ne correspond aux filtres.")
        return

    st.subheader("Fiche client et explicabilité")
    with card("profile"):
        customer_id = st.selectbox(
            "Identifiant client", options=filtered["customer_id"].tolist(),
            format_func=str, key="scoring_customer",
        )
        customer = filtered.loc[filtered["customer_id"] == customer_id].iloc[0]

        snapshot = date_label(customer["scoring_snapshot_date"])
        score = float(customer["repurchase_probability"])
        st.caption(f"Prédiction du {snapshot} · modèle {customer.get('model_version', 'non renseigné')}")
        profile, explanation = st.columns([1, 1.6], gap="medium")
        with profile:
            st.metric("Probabilité de réachat", percent(score, 2))
            if 0 <= score <= 1:
                st.progress(score)
            st.write("**Profil comportemental**")
            st.write(f"Segment : **{customer['segment']}**")
            st.write(f"Décile : **{number(customer['score_decile'])}**")
            st.write(f"Dernier achat : **{number(customer['recency_days'])} jours**")
            st.write(f"Commandes sur 365 jours : **{number(customer['frequency_365d'])}**")
            st.write(f"Montant sur 365 jours : **{money(customer['monetary_365d'], 2)}**")

        with explanation:
            st.markdown("**Principales contributions au score**")
            explanations = individual_explanations(customer)
            if explanations.empty:
                st.info("Aucune contribution SHAP individuelle disponible.")
            else:
                values = explanations["Contribution SHAP"]
                fig = go.Figure(go.Bar(
                    x=values, y=explanations["Libellé"], orientation="h",
                    marker_color=[TEAL if x >= 0 else RED for x in values],
                    customdata=explanations["Variable"],
                    hovertemplate="%{customdata} : %{x:+.3f}<extra></extra>",
                ))
                style_figure(fig, grid="x", height=235, bottom=50)
                fig.update_yaxes(autorange="reversed")
                fig.update_xaxes(title_text="Contribution SHAP (log-odds)", zeroline=True, zerolinecolor="#8E9DB0")
                plot(fig, key="customer_shap")
                st.caption("Positif : augmente le score brut · Négatif : diminue le score brut.")
                st.dataframe(
                    explanations[["Variable", "Valeur", "Contribution SHAP"]],
                    hide_index=True, width="stretch",
                    column_config={
                        "Valeur": _col_number("Valeur", "%.2f"),
                        "Contribution SHAP": _col_number("SHAP (log-odds)", "%+.3f"),
                    },
                )

        st.caption(
            "Les trois principales contributions SHAP sont exprimées en log-odds "
            "et ne permettent pas d’établir une relation causale. "
            "Le score mesure une propension, pas l’effet incrémental d’une campagne."
        )
