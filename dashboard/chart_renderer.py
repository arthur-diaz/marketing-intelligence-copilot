import numpy as np
import pandas as pd

import plotly.express as px
import plotly.graph_objects as go

from pydantic import ValidationError

from copilot.visualization import ChartSpec


def build_chart(
    rows: list[dict],
    chart: dict | None,
    truncated: bool = False,
) -> go.Figure | None:

    # Vérification de la présence de données

    if chart is None or len(rows) < 2 or truncated:

        return None

    # Validation de la spécification

    try:

        spec = ChartSpec.model_validate(chart)

    except ValidationError:

        return None

    df = pd.DataFrame(rows)

    if spec.x == spec.y:

        return None

    if spec.x not in df.columns or spec.y not in df.columns:

        return None

    df = df[[spec.x, spec.y]].copy()

    if df.isna().any().any():

        return None

    # Conversion de la mesure quantitative

    try:

        df[spec.y] = pd.to_numeric(
            df[spec.y],
            errors="coerce",
        ).astype(float)

    except (TypeError, ValueError):

        return None

    if not np.isfinite(df[spec.y]).all():

        return None

    if spec.y_format == "ratio":

        if not df[spec.y].between(0, 1).all():

            return None

    labels = {
        spec.x: spec.x_label,
        spec.y: spec.y_label,
    }

    # Diagramme en barres

    if spec.chart_type == "bar":

        df[spec.x] = df[spec.x].astype(str)

        if df[spec.x].duplicated().any():

            return None

        fig = px.bar(
            df,
            x=spec.x,
            y=spec.y,
            title=spec.title,
            labels=labels,
            category_orders={
                spec.x: df[spec.x].tolist(),
            },
        )

        fig.update_xaxes(
            type="category",
            categoryorder="array",
            categoryarray=df[spec.x].astype(str).tolist(),
        )

    # Évolution temporelle

    elif spec.chart_type == "line":

        x_strings = df[spec.x].astype(str)

        is_date = x_strings.str.match(
            r"^\d{4}-\d{2}",
        ).all()

        if is_date:

            df[spec.x] = pd.to_datetime(
                df[spec.x],
                errors="coerce",
            )

        else:

            df[spec.x] = pd.to_numeric(
                df[spec.x],
                errors="coerce",
            )

            if not np.isfinite(df[spec.x]).all():

                return None

        if df[spec.x].isna().any():

            return None

        if df[spec.x].duplicated().any():

            return None

        if spec.x.lower().endswith("_id"):

            return None

        df = df.sort_values(spec.x)

        fig = px.line(
            df,
            x=spec.x,
            y=spec.y,
            markers=True,
            title=spec.title,
            labels=labels,
        )

    # Nuage de points

    elif spec.chart_type == "scatter":

        df[spec.x] = pd.to_numeric(
            df[spec.x],
            errors="coerce",
        )

        if not np.isfinite(df[spec.x]).all():

            return None

        fig = px.scatter(
            df,
            x=spec.x,
            y=spec.y,
            title=spec.title,
            labels=labels,
        )

    else:

        return None

    # Formatage des unités

    if spec.y_format == "currency_gbp":

        fig.update_yaxes(
            tickprefix="£",
            tickformat=",.0f",
        )

    elif spec.y_format == "ratio":

        fig.update_yaxes(
            tickformat=".1%",
        )

    elif spec.y_format == "percent_points":

        fig.update_yaxes(
            ticksuffix="%",
        )

    fig.update_layout(
        height=400,
        margin=dict(
            l=20,
            r=20,
            t=70,
            b=30,
        ),
        showlegend=False,
    )

    return fig