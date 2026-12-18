from typing import Literal

from pydantic import BaseModel


class ChartSpec(BaseModel):

    chart_type: Literal[
        "bar",
        "line",
        "scatter",
    ]

    x: str
    y: str

    title: str

    x_label: str
    y_label: str

    y_format: Literal[
        "number",
        "currency_gbp",
        "ratio",
        "percent_points",
    ]