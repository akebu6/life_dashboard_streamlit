import plotly.graph_objects as go
import streamlit as st

CUSTOM_CSS = """
<style>
.block-container {
    padding-top: 1.8rem !important;
    padding-bottom: 2.5rem !important;
    max-width: 1320px;
}
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0b0b14 0%, #0f0f1a 100%);
    border-right: 1px solid rgba(158, 158, 184, 0.14);
}
.hero-card {
    background: linear-gradient(135deg, rgba(34, 211, 238, 0.12) 0%, rgba(165, 152, 255, 0.12) 52%, rgba(26, 26, 46, 0.85) 100%);
    border: 1px solid rgba(158, 158, 184, 0.18);
    border-radius: 18px;
    padding: 1.15rem 1.45rem;
    margin-bottom: 1.0rem;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 1rem;
    flex-wrap: wrap;
}
.hero-title { font-size: 1.5rem; font-weight: 700; color: #e8e8f0; margin: 0 0 0.18rem 0; letter-spacing: -0.02em; }
.hero-sub { font-size: 0.90rem; color: #9e9eb8; margin: 0; }
.hero-badge {
    background: rgba(34, 211, 238, 0.14);
    border: 1px solid rgba(34, 211, 238, 0.35);
    color: #22d3ee;
    padding: 0.38rem 0.85rem;
    border-radius: 999px;
    font-size: 0.80rem;
    font-weight: 600;
    white-space: nowrap;
}
.iv-headline {
    background: #1a1a2e;
    border: 1px solid rgba(158, 158, 184, 0.14);
    border-radius: 18px;
    padding: 1.35rem 1.55rem;
    margin: 0.35rem 0 1.05rem 0;
}
.iv-kicker {
    font-size: 0.74rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #9e9eb8;
    font-weight: 600;
    margin-bottom: 0.25rem;
}
.iv-big {
    font-size: 2.05rem;
    font-weight: 700;
    color: #e8e8f0;
    letter-spacing: -0.025em;
    line-height: 1.15;
    margin-bottom: 0.32rem;
}
.iv-sub {
    font-size: 0.94rem;
    color: #9e9eb8;
    line-height: 1.45;
}
.iv-sub b { color: #e8e8f0; }
.kpi-card {
    background: #1a1a2e;
    border: 1px solid rgba(158, 158, 184, 0.14);
    border-radius: 16px;
    padding: 1.0rem 1.15rem;
    margin-bottom: 0.55rem;
    transition: transform 0.15s ease, border-color 0.15s ease;
}
.kpi-card:hover { border-color: rgba(34, 211, 238, 0.45); transform: translateY(-2px); }
.kpi-label { font-size: 0.74rem; text-transform: uppercase; letter-spacing: 0.06em; color: #9e9eb8; font-weight: 600; margin-bottom: 0.3rem; }
.kpi-value { font-size: 1.65rem; font-weight: 700; color: #e8e8f0; line-height: 1.15; margin-bottom: 0.42rem; }
.kpi-pill { display: inline-block; padding: 0.18rem 0.6rem; border-radius: 999px; font-size: 0.74rem; font-weight: 600; }
.pill-green { background: rgba(16, 185, 129, 0.18); color: #34d399; }
.pill-indigo { background: rgba(165, 152, 255, 0.20); color: #a598ff; }
.pill-amber { background: rgba(245, 158, 11, 0.20); color: #fbbf24; }
.pill-pink { background: rgba(255, 77, 125, 0.18); color: #ff4d7d; }
.pill-cyan { background: rgba(34, 211, 238, 0.16); color: #22d3ee; }
.pill-red { background: rgba(239, 68, 68, 0.20); color: #f87171; }
.insight-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 0.7rem;
    margin: 0.6rem 0 1.1rem 0;
}
.insight-card {
    background: #1a1a2e;
    border: 1px solid rgba(158, 158, 184, 0.14);
    border-left: 3px solid #22d3ee;
    border-radius: 12px;
    padding: 0.8rem 1rem;
}
.insight-card.indigo { border-left-color: #a598ff; }
.insight-card.amber { border-left-color: #f59e0b; }
.insight-card.pink { border-left-color: #ff4d7d; }
.insight-card.red { border-left-color: #ef4444; }
.insight-kicker { font-size: 0.70rem; text-transform: uppercase; letter-spacing: 0.06em; color: #9e9eb8; font-weight: 700; margin-bottom: 0.22rem; }
.insight-text { font-size: 0.88rem; color: #e8e8f0; line-height: 1.4; }
.insight-text b { color: #ffffff; }
.prog-wrap {
    background: #1a1a2e;
    border: 1px solid rgba(158, 158, 184, 0.14);
    border-radius: 14px;
    padding: 0.85rem 1.15rem;
    margin: 0.35rem 0 1.1rem 0;
}
.prog-head { display: flex; justify-content: space-between; font-size: 0.85rem; color: #e8e8f0; margin-bottom: 0.45rem; font-weight: 600; }
.prog-track { width: 100%; height: 11px; border-radius: 999px; background: rgba(158, 158, 184, 0.16); overflow: hidden; }
.prog-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, #22d3ee 0%, #a598ff 60%, #ff4d7d 100%); }
.cd-card {
    background: #1a1a2e;
    border: 1px solid rgba(158, 158, 184, 0.14);
    border-left: 3px solid #22d3ee;
    border-radius: 12px;
    padding: 0.7rem 0.9rem;
    margin-bottom: 0.6rem;
}
.cd-card.indigo { border-left-color: #a598ff; }
.cd-card.amber { border-left-color: #f59e0b; }
.cd-label { font-size: 0.74rem; color: #9e9eb8; font-weight: 600; }
.cd-days { font-size: 1.28rem; font-weight: 700; color: #e8e8f0; margin-top: 0.1rem; }
.stTabs [data-baseweb="tab-list"] {
    gap: 0.4rem;
    background: #1a1a2e;
    border: 1px solid rgba(158, 158, 184, 0.14);
    border-radius: 12px;
    padding: 0.3rem;
    margin-bottom: 1.05rem;
    flex-wrap: wrap;
}
.stTabs [data-baseweb="tab"] { border-radius: 9px; padding: 0.46rem 0.92rem; font-weight: 600; color: #9e9eb8 !important; border: none !important; }
.stTabs [aria-selected="true"] { background: rgba(34, 211, 238, 0.16) !important; color: #e8e8f0 !important; }
.stTabs [data-baseweb="tab-highlight"] { display: none; }
.section-title { font-size: 1.05rem; font-weight: 700; color: #e8e8f0; margin: 1.15rem 0 0.5rem 0; }
.iv-footnote { font-size: 0.78rem; color: #9e9eb8; margin-top: 0.8rem; line-height: 1.45; }
</style>
"""


def inject_styles() -> None:
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def headline_card(kicker: str, big_text: str, sub_html: str) -> str:
    return (
        f'<div class="iv-headline">'
        f'<div class="iv-kicker">{kicker}</div>'
        f'<div class="iv-big">{big_text}</div>'
        f'<div class="iv-sub">{sub_html}</div>'
        f"</div>"
    )


def kpi_card(label: str, value: str, pill: str, pill_cls: str = "pill-green") -> str:
    return (
        f'<div class="kpi-card">'
        f'<div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div>'
        f'<span class="kpi-pill {pill_cls}">{pill}</span>'
        f"</div>"
    )


def insight_card(kicker: str, html_text: str, accent: str = "") -> str:
    cls = f"insight-card {accent}".strip()
    return f'<div class="{cls}"><div class="insight-kicker">{kicker}</div><div class="insight-text">{html_text}</div></div>'


def progress_bar(label: str, right_text: str, pct: float) -> str:
    clamped = min(max(pct, 0.0), 100.0)
    return (
        f'<div class="prog-wrap">'
        f'<div class="prog-head"><span>{label}</span><span>{right_text}</span></div>'
        f'<div class="prog-track"><div class="prog-fill" style="width: {clamped:.1f}%;"></div></div>'
        f"</div>"
    )


def fmt_k(val: float) -> str:
    return f"K{val:,.2f}" if abs(val % 1) > 0.004 else f"K{val:,.0f}"


def style_plotly(fig: go.Figure, height: int = 340, legend_top: bool = False) -> go.Figure:
    legend_cfg = (
        dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0, font=dict(size=12))
        if legend_top
        else dict(orientation="v", yanchor="middle", y=0.5, xanchor="left", x=1.02, font=dict(size=12))
    )
    fig.update_layout(
        height=height,
        margin=dict(l=16, r=24, t=56 if legend_top else 44, b=28),
        paper_bgcolor="#1a1a2e",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(size=13, color="#e8e8f0"),
        title=dict(font=dict(size=15, color="#e8e8f0"), x=0.02, y=0.96),
        legend=legend_cfg,
        hoverlabel=dict(bgcolor="#0f0f1a", bordercolor="#334155", font_size=12),
    )
    fig.update_xaxes(gridcolor="rgba(158,158,184,0.10)", zeroline=False)
    fig.update_yaxes(gridcolor="rgba(158,158,184,0.10)", zeroline=False)
    return fig
