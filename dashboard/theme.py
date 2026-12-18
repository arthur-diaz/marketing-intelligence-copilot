"""Identité visuelle commune aux pages et aux graphiques."""

from __future__ import annotations

import streamlit as st

INK = "#182C43"
MUTED = "#53657A"
TEAL = "#087F8C"
BLUE = "#4771C5"
GRID = "#E8EDF2"
RED = "#B64B4C"
PALETTE = [TEAL, BLUE, "#C87939", "#7664B5", "#55A9A1", "#8C9AAF", "#B6BECC"]

CSS = """
<style>
:root{
    --mi-ink:#182c43;
    --mi-muted:#53657a;
    --mi-teal:#087f8c;
    --mi-line:#e2e8ef;
    --mi-surface:#fff;
    --mi-page:#f5f7fa;
    --mi-sidebar:#14283e;
    --mi-sidebar-text:#d4e0ea;
}
[data-testid="stAppViewContainer"] {background:var(--mi-page);}
[data-testid="stHeader"] {background:rgba(245,247,250,.94);}
[data-testid="stAppDeployButton"] {display:none!important;}
.main .block-container, [data-testid="stMainBlockContainer"] {
    padding-top:2.8rem; padding-bottom:3.5rem;
    max-width:1900px!important;
    padding-left:clamp(1.25rem, 3vw, 3.2rem);
    padding-right:clamp(1.25rem, 3vw, 3.2rem);
}
[data-testid="stSidebar"], [data-testid="stSidebarContent"] {
    background:var(--mi-sidebar)!important;
    color:var(--mi-sidebar-text)!important;
}
[data-testid="stSidebar"] {border-right:1px solid #263d53;}
[data-testid="stSidebar"] [data-testid="stSidebarContent"] {padding-top:1rem;}
[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] svg {
    color:var(--mi-sidebar-text)!important;fill:currentColor;
}
.mi-brand {display:flex;align-items:center;gap:12px;padding:4px 0 22px 0;}
.mi-monogram {
    width:46px;height:46px;flex-shrink:0;border-radius:12px;
    background:#e9f4f3;color:#0b6973;display:grid;place-items:center;
    font-weight:800;font-size:17px;letter-spacing:-.7px;
}
.mi-brand-name {font-size:15px;line-height:1.2;font-weight:720;color:#fff;}
.mi-brand-sub {font-size:12px;color:#aabed0;margin-top:5px;}
.mi-nav-section {font-size:11px;letter-spacing:.065em;font-weight:700;color:#9eb4c9;
    text-transform:uppercase;margin:8px 0 2px;}
.st-key-mi_navigation {gap:.24rem!important;}
.st-key-mi_navigation button {
    justify-content:flex-start!important; text-align:left!important;
    gap:.65rem;min-height:44px!important;padding:.65rem .85rem!important;
    color:var(--mi-sidebar-text)!important;border:1px solid transparent!important;
    background:transparent!important;box-shadow:none!important;
    border-radius:9px!important;
}
.st-key-mi_navigation button p {color:inherit!important;font-size:.94rem;font-weight:550;}
.st-key-mi_navigation button:hover {background:#223c53!important;color:#fff!important;}
.st-key-mi_navigation button[kind="primary"],
.st-key-mi_navigation button[data-testid="stBaseButton-primary"] {
    background:#235164!important;border-color:#326576!important;
    box-shadow:inset 3px 0 0 #72d3ca!important;color:#fff!important;
}
.st-key-mi_navigation button:focus-visible {
    outline:2px solid #92d8d1!important;outline-offset:2px;
}
.st-key-mi_refresh {padding-top:1.25rem;margin-top:.7rem;border-top:1px solid #344d63;}
.st-key-mi_refresh button {
    background:#1b344c!important;color:#d4e0ea!important;border:1px solid #3c5269!important;
    border-radius:8px!important;
}
.st-key-mi_refresh button p {color:inherit!important;}
.st-key-mi_refresh button:hover {background:#28465e!important;}
.mi-context {border-top:1px solid #344d63;padding:16px 0 4px;color:#aabed0;
    font-size:12px;line-height:1.7;margin-top:.4rem;}
.mi-context strong {color:#e3edf5;font-size:12px;}
.mi-context .mi-dot {display:inline-block;width:7px;height:7px;background:#a6b8c8;border-radius:50%;
    margin-right:6px;vertical-align:1px;}
h1 {color:var(--mi-ink);font-weight:750!important;letter-spacing:-.04em!important;
    font-size:clamp(1.9rem, 3vw, 2.7rem)!important;line-height:1.14!important;}
h2 {color:var(--mi-ink);font-size:1.28rem!important;letter-spacing:-.02em!important;}
h3 {color:var(--mi-ink);font-size:1.1rem!important;font-weight:660!important;}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {
    color:var(--mi-muted)!important;font-size:.91rem!important;line-height:1.48!important;
}
[data-testid="stMetric"] {
    background:#fff;border:1px solid var(--mi-line);border-radius:13px;
    padding:18px 20px 17px;min-height:112px;
    box-shadow:0 2px 9px rgba(30,46,66,.055);min-width:0;
}
[data-testid="stMetricLabel"] p {color:var(--mi-muted)!important;font-size:.91rem!important;font-weight:580;}
[data-testid="stMetricValue"] {color:var(--mi-ink);font-weight:750;font-variant-numeric:tabular-nums;
    letter-spacing:-.04em;font-size:clamp(1.2rem,2.1vw,2.12rem)!important;}
[data-testid="stMetricValue"] > div {white-space:normal;overflow-wrap:anywhere;line-height:1.15;}
/* Streamlit attribue la classe st-key-... aux conteneurs nommés.
   Les panneaux n'utilisent pas la structure interne des wrappers de bordure. */
[class*="st-key-mi_card_"] {
    box-sizing:border-box;background:#fff!important;
    border:1px solid var(--mi-line)!important;border-radius:14px!important;
    padding:1.05rem 1.15rem!important;
    box-shadow:0 2px 10px rgba(30,46,66,.045);
}
[class*="st-key-mi_filter_"] {
    background:#fff!important;border:1px solid var(--mi-line)!important;
    border-radius:12px!important;padding:.65rem 1.05rem!important;
}
.st-key-mi_card_profile [data-testid="stMetric"] {box-shadow:none;}
[data-testid="stDataFrame"] {border-radius:9px;overflow:hidden;}
[data-testid="stChatMessage"] {
    background:#fff;border:1px solid var(--mi-line);border-radius:14px;
    padding:1.1rem 1.25rem;box-shadow:0 2px 7px rgba(30,46,66,.04);
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
    background:#eaf4f5;border-color:#dbe9e9;
}
[data-testid="stChatInput"] {border-radius:12px;}
[data-testid="stBottomBlockContainer"] {max-width:1900px;margin-inline:auto;}
[data-testid="stExpander"] details {border-radius:9px;border-color:var(--mi-line);}
[data-testid="stButton"] button, [data-testid="stDownloadButton"] button {
    border-radius:8px;font-weight:600;min-height:42px;
}
@media (max-width: 700px) {
    .main .block-container, [data-testid="stMainBlockContainer"] {padding:2rem 1rem 2rem;}
    [data-testid="stMetric"] {min-height:86px;padding:12px;}
    [data-testid="stMetricValue"] {font-size:1.2rem!important;}
    [class*="st-key-mi_card_"], [class*="st-key-mi_filter_"] {padding:.8rem!important;}
}
</style>
"""


def apply_theme() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def sidebar_brand() -> None:
    st.markdown(
        """<div class="mi-brand"><div class="mi-monogram">MI</div>
        <div><div class="mi-brand-name">Marketing Intelligence</div>
        <div class="mi-brand-sub">Copilot</div></div></div>
        <div class="mi-nav-section">Navigation</div>""",
        unsafe_allow_html=True,
    )


def sidebar_context() -> None:
    st.markdown(
        """<div class="mi-context"><strong><span class="mi-dot"></span>Données historiques</strong>
        <br>Déc. 2009 — déc. 2011<br>BigQuery · GBP</div>""",
        unsafe_allow_html=True,
    )


def page_header(title: str, subtitle: str) -> None:
    st.title(title)
    st.caption(subtitle)


def card(name: str):
    return st.container(key=f"mi_card_{name}")


def filter_panel(name: str):
    return st.container(key=f"mi_filter_{name}")


def style_figure(
    fig,
    *,
    height: int = 335,
    grid: str = "y",
    legend: bool = False,
    top: int = 18,
    bottom: int = 36,
    left: int = 12,
):
    """Style uniquement : ne modifie ni les données ni les formats d'axes."""
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        colorway=PALETTE,
        font=dict(family="Arial, sans-serif", size=13, color=MUTED),
        title_font=dict(size=17, color=INK),
        margin=dict(l=left, r=20, t=top, b=bottom),
        height=height,
        showlegend=legend,
        legend=dict(
            orientation="h", x=0, xanchor="left", y=1.025, yanchor="bottom",
            title_text="", font=dict(size=12),
        ),
        hoverlabel=dict(bgcolor="#182C43", font_color="#FFFFFF", font_size=13),
        bargap=0.25,
    )
    fig.update_xaxes(
        showgrid=grid in ("x", "both"), gridcolor=GRID, zeroline=False,
        automargin=True, linecolor=GRID, ticks="", title_font_color=MUTED,
        tickfont=dict(size=12, color=MUTED),
    )
    fig.update_yaxes(
        showgrid=grid in ("y", "both"), gridcolor=GRID, zeroline=False,
        automargin=True, linecolor=GRID, ticks="", title_font_color=MUTED,
        tickfont=dict(size=12, color=MUTED),
    )
    return fig


def plot(fig, *, key: str) -> None:
    st.plotly_chart(
        fig, width="stretch", theme=None, key=key,
        config={"displaylogo": False, "responsive": True},
    )
