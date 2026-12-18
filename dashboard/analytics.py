"""Calculs de présentation du dashboard, indépendants de Streamlit."""

from __future__ import annotations

import pandas as pd

MONTHS_FR = (
    "janv.", "févr.", "mars", "avr.", "mai", "juin",
    "juil.", "août", "sept.", "oct.", "nov.", "déc.",
)

SEGMENT_COLORS = {
    "Champions": "#087F8C",
    "Loyal Customers": "#4771C5",
    "At Risk": "#C87939",
    "Dormant": "#8C9AAF",
    "New Customers": "#55A9A1",
    "Promising": "#7664B5",
    "Other": "#B6BECC",
}

FEATURE_LABELS = {
    "recency_days": "Récence (jours)",
    "orders_30d": "Commandes à 30 j",
    "orders_60d": "Commandes à 60 j",
    "orders_90d": "Commandes à 90 j",
    "orders_180d": "Commandes à 180 j",
    "monetary_30d": "Montant à 30 j",
    "monetary_90d": "Montant à 90 j",
    "monetary_180d": "Montant à 180 j",
    "average_order_value_180d": "Panier moyen à 180 j",
    "active_days_180d": "Jours d’activité à 180 j",
}


def month_label(value) -> str:
    date = pd.Timestamp(value)
    return f"{MONTHS_FR[date.month - 1]} {date.year}"


def date_label(value) -> str:
    if pd.isna(value):
        return "Non disponible"
    date = pd.Timestamp(value)
    return f"{date.day} {MONTHS_FR[date.month - 1]} {date.year}"


def number(value, decimals: int = 0) -> str:
    if pd.isna(value):
        return "—"
    return f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",")


def money(value, decimals: int = 0) -> str:
    return "—" if pd.isna(value) else f"£{number(value, decimals)}"


def percent(value, decimals: int = 1) -> str:
    return "—" if pd.isna(value) else f"{number(100 * value, decimals)} %"


def ratio(numerator, denominator) -> float:
    return numerator / denominator if pd.notna(denominator) and denominator > 0 else float("nan")


def prepare_monthly(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["month_start"] = pd.to_datetime(out["month_start"])
    for column in ("gross_positive_amount", "net_signed_amount", "nb_positive_orders"):
        out[column] = pd.to_numeric(out[column], errors="raise")
    return out.sort_values("month_start").reset_index(drop=True)


def sales_summary(df: pd.DataFrame) -> dict:
    gross = df["gross_positive_amount"].sum(min_count=1)
    net = df["net_signed_amount"].sum(min_count=1)
    orders = df["nb_positive_orders"].sum(min_count=1)
    return {
        "gross": gross,
        "net": net,
        "orders": orders,
        "average_order": ratio(gross, orders),
    }


def prepare_customers(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    numeric = [
        "monetary_365d", "recency_days", "frequency_365d",
        "repurchase_probability", "score_rank", "score_decile",
        *[f"top_feature_{i}_value" for i in range(1, 4)],
        *[f"top_feature_{i}_shap" for i in range(1, 4)],
    ]
    for column in numeric:
        if column in out:
            out[column] = pd.to_numeric(out[column], errors="raise")
    out["is_scored"] = out["is_scored"].fillna(False).astype(bool)
    # Conserve les éventuels segments manquants de façon explicite.
    out["segment"] = out["segment"].astype("string").fillna("Non renseigné")
    return out


def segment_summary(df: pd.DataFrame) -> pd.DataFrame:
    summary = (
        df.groupby("segment", as_index=False, observed=True)
        .agg(
            nb_customers=("customer_id", "size"),
            nb_scored=("is_scored", "sum"),
            total_monetary=("monetary_365d", "sum"),
            avg_probability=("repurchase_probability", "mean"),
        )
    )
    summary["scoring_coverage"] = summary["nb_scored"] / summary["nb_customers"]
    return summary.sort_values("nb_customers", ascending=False).reset_index(drop=True)


def scored_customers(df: pd.DataFrame) -> pd.DataFrame:
    # Une probabilité absente reste absente : ne jamais la remplacer par zéro.
    return df.loc[df["is_scored"] & df["repurchase_probability"].notna()].sort_values(
        "score_rank", kind="stable"
    ).copy()


def shortlist(scored: pd.DataFrame, segments: list[str], max_decile: int) -> pd.DataFrame:
    return scored.loc[
        scored["segment"].isin(segments) & (scored["score_decile"] <= max_decile)
    ].copy()


def individual_explanations(customer: pd.Series) -> pd.DataFrame:
    rows = []
    for i in range(1, 4):
        feature = customer.get(f"top_feature_{i}")
        value = customer.get(f"top_feature_{i}_value")
        contribution = customer.get(f"top_feature_{i}_shap")
        if pd.notna(feature) and pd.notna(contribution):
            rows.append(
                {
                    "Variable": str(feature),
                    "Libellé": FEATURE_LABELS.get(str(feature), str(feature)),
                    "Valeur": value,
                    "Contribution SHAP": contribution,
                }
            )
    return pd.DataFrame(rows, columns=["Variable", "Libellé", "Valeur", "Contribution SHAP"])


def prepare_cohorts(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["cohort_month"] = pd.to_datetime(out["cohort_month"])
    for column in ("month_number", "cohort_size", "active_customers", "retention_rate"):
        out[column] = pd.to_numeric(out[column], errors="raise")
    return out.sort_values(["cohort_month", "month_number"]).reset_index(drop=True)


def cohort_matrix(df: pd.DataFrame) -> pd.DataFrame:
    # Pas de fillna(0) : une cellule absente représente un âge non observé.
    return df.pivot(
        index="cohort_month", columns="month_number", values="retention_rate"
    ).sort_index().sort_index(axis=1)


def weighted_retention(df: pd.DataFrame) -> pd.DataFrame:
    # Le dénominateur est la taille des cohortes effectivement observées à cet âge.
    observed = df.dropna(subset=["retention_rate", "active_customers", "cohort_size"])
    result = observed.groupby("month_number", as_index=False).agg(
        active_customers=("active_customers", "sum"),
        cohort_size=("cohort_size", "sum"),
        nb_cohorts=("cohort_month", "nunique"),
    )
    result["retention"] = result["active_customers"] / result["cohort_size"].where(
        result["cohort_size"] > 0
    )
    return result.sort_values("month_number")


def cohort_summary(df: pd.DataFrame) -> dict:
    initial = df.loc[df["month_number"] == 0]
    m1 = df.loc[
        (df["month_number"] == 1) & df["retention_rate"].notna()
        & df["active_customers"].notna() & df["cohort_size"].notna()
    ]
    return {
        "cohorts": df["cohort_month"].nunique(),
        "initial_customers": initial["cohort_size"].sum(min_count=1),
        "retention_m1": ratio(m1["active_customers"].sum(), m1["cohort_size"].sum()),
        "m1_cohorts": m1["cohort_month"].nunique(),
    }
