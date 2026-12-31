import plotly.graph_objects as go
import streamlit as st

CUSTOM_CSS = """
<style>
.block-container {
    padding-top: 2.0rem !important;
    padding-bottom: 2.5rem !important;
    max-width: 1440px;
}
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0b1220 0%, #111827 100%);
    border-right: 1px solid rgba(148, 163, 184, 0.14);
}
.hero-card {
    background: linear-gradient(135deg, rgba(16, 185, 129, 0.18) 0%, rgba(99, 102, 241, 0.16) 52%, rgba(15, 23, 42, 0.72) 100%);
    border: 1px solid rgba(148, 163, 184, 0.22);
    border-radius: 18px;
    padding: 1.2rem 1.5rem;
    margin-bottom: 1.0rem;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 1rem;
    flex-wrap: wrap;
}
.hero-title { font-size: 1.55rem; font-weight: 700; color: #f8fafc; margin: 0 0 0.18rem 0; letter-spacing: -0.02em; }
.hero-sub { font-size: 0.90rem; color: #cbd5e1; margin: 0; }
.hero-badge {
    background: rgba(16, 185, 129, 0.18);
    border: 1px solid rgba(16, 185, 129, 0.40);
    color: #34d399;
    padding: 0.4rem 0.85rem;
    border-radius: 999px;
    font-size: 0.80rem;
    font-weight: 600;
    white-space: nowrap;
}
.kpi-card {
    background: rgba(30, 41, 59, 0.58);
    border: 1px solid rgba(148, 163, 184, 0.18);
    border-radius: 16px;
    padding: 1.0rem 1.15rem;
    margin-bottom: 0.55rem;
    transition: transform 0.15s ease, border-color 0.15s ease;
}
.kpi-card:hover { border-color: rgba(16, 185, 129, 0.50); transform: translateY(-2px); }
.kpi-label { font-size: 0.74rem; text-transform: uppercase; letter-spacing: 0.06em; color: #94a3b8; font-weight: 600; margin-bottom: 0.3rem; }
.kpi-value { font-size: 1.7rem; font-weight: 700; color: #f8fafc; line-height: 1.15; margin-bottom: 0.42rem; }
.kpi-pill { display: inline-block; padding: 0.18rem 0.6rem; border-radius: 999px; font-size: 0.75rem; font-weight: 600; }
.pill-green { background: rgba(16, 185, 129, 0.18); color: #34d399; }
.pill-indigo { background: rgba(99, 102, 241, 0.22); color: #a5b4fc; }
.pill-amber { background: rgba(245, 158, 11, 0.20); color: #fbbf24; }
.pill-pink { background: rgba(236, 72, 153, 0.18); color: #f472b6; }
.pill-cyan { background: rgba(6, 182, 212, 0.18); color: #22d3ee; }
.pill-red { background: rgba(239, 68, 68, 0.20); color: #f87171; }
.insight-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 0.7rem;
    margin: 0.6rem 0 1.1rem 0;
}
.insight-card {
    background: rgba(15, 23, 42, 0.62);
    border: 1px solid rgba(148, 163, 184, 0.16);
    border-left: 3px solid #10b981;
    border-radius: 12px;
    padding: 0.75rem 0.95rem;
}
.insight-card.indigo { border-left-color: #6366f1; }
.insight-card.amber { border-left-color: #f59e0b; }
.insight-card.pink { border-left-color: #ec4899; }
.insight-card.red { border-left-color: #ef4444; }
.insight-kicker { font-size: 0.70rem; text-transform: uppercase; letter-spacing: 0.06em; color: #94a3b8; font-weight: 700; margin-bottom: 0.22rem; }
.insight-text { font-size: 0.88rem; color: #e2e8f0; line-height: 1.35; }
.insight-text b { color: #f8fafc; }
.prog-wrap {
    background: rgba(30, 41, 59, 0.55);
    border: 1px solid rgba(148, 163, 184, 0.16);
    border-radius: 14px;
    padding: 0.85rem 1.15rem;
    margin: 0.35rem 0 1.1rem 0;
}
.prog-head { display: flex; justify-content: space-between; font-size: 0.85rem; color: #cbd5e1; margin-bottom: 0.45rem; font-weight: 600; }
.prog-track { width: 100%; height: 12px; border-radius: 999px; background: rgba(148, 163, 184, 0.18); overflow: hidden; }
.prog-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, #10b981 0%, #34d399 55%, #6366f1 100%); }
.cd-card {
    background: rgba(30, 41, 59, 0.65);
    border: 1px solid rgba(148, 163, 184, 0.16);
    border-left: 3px solid #10b981;
    border-radius: 12px;
    padding: 0.7rem 0.9rem;
    margin-bottom: 0.6rem;
}
.cd-card.indigo { border-left-color: #6366f1; }
.cd-card.amber { border-left-color: #f59e0b; }
.cd-label { font-size: 0.74rem; color: #94a3b8; font-weight: 600; }
.cd-days { font-size: 1.3rem; font-weight: 700; color: #f8fafc; margin-top: 0.1rem; }
.stTabs [data-baseweb="tab-list"] {
    gap: 0.45rem;
    background: rgba(30, 41, 59, 0.45);
    border: 1px solid rgba(148, 163, 184, 0.14);
    border-radius: 12px;
    padding: 0.3rem;
    margin-bottom: 1rem;
    flex-wrap: wrap;
}
.stTabs [data-baseweb="tab"] { border-radius: 9px; padding: 0.48rem 0.95rem; font-weight: 600; color: #cbd5e1 !important; border: none !important; }
.stTabs [aria-selected="true"] { background: linear-gradient(90deg, rgba(16, 185, 129, 0.28), rgba(99, 102, 241, 0.24)) !important; color: #ffffff !important; }
.stTabs [data-baseweb="tab-highlight"] { display: none; }
.section-title { font-size: 1.05rem; font-weight: 700; color: #f1f5f9; margin: 0.95rem 0 0.45rem 0; }
</style>
"""


def inject_styles() -> None:
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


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


def style_plotly(fig: go.Figure, height: int = 360, legend_top: bool = False) -> go.Figure:
    legend_cfg = (
        dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0, font=dict(size=12))
        if legend_top
        else dict(orientation="v", yanchor="middle", y=0.5, xanchor="left", x=1.02, font=dict(size=12))
    )
    fig.update_layout(
        height=height,
        margin=dict(l=16, r=24, t=58 if legend_top else 46, b=28),
        paper_bgcolor="rgba(15, 23, 42, 0.35)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(size=13, color="#e2e8f0"),
        title=dict(font=dict(size=15, color="#f8fafc"), x=0.02, y=0.96),
        legend=legend_cfg,
        hoverlabel=dict(bgcolor="#0f172a", bordercolor="#334155", font_size=12),
    )
    fig.update_xaxes(gridcolor="rgba(148,163,184,0.12)", zeroline=False)
    fig.update_yaxes(gridcolor="rgba(148,163,184,0.12)", zeroline=False)
    return fig
