import plotly.express as px
import streamlit as st

from metrics import get_checkbox_cols
from styles import kpi_card, style_plotly


def render(ctx: dict) -> None:
    w_resets_df = ctx["w_resets_df"]
    m_resets_df = ctx["m_resets_df"]
    q_resets_df = ctx["q_resets_df"]
    w_done, w_tot = ctx["w_done"], ctx["w_tot"]
    m_done, m_tot = ctx["m_done"], ctx["m_tot"]
    q_done, q_tot = ctx["q_done"], ctx["q_tot"]

    rc1, rc2, rc3 = st.columns(3)
    rc1.markdown(kpi_card("Weekly Resets", f"{w_done} / {w_tot}", f"{(w_done/w_tot*100 if w_tot else 0):.0f}% done", "pill-green"), unsafe_allow_html=True)
    rc2.markdown(kpi_card("Monthly Resets", f"{m_done} / {m_tot}", f"{(m_done/m_tot*100 if m_tot else 0):.0f}% done", "pill-indigo"), unsafe_allow_html=True)
    rc3.markdown(kpi_card("Quarterly Resets", f"{q_done} / {q_tot}", f"{(q_done/q_tot*100 if q_tot else 0):.0f}% done", "pill-amber"), unsafe_allow_html=True)

    for label, df, title_col, bar_color, expanded in [
        ("Weekly Resets", w_resets_df, "Week", "#10b981", False),
        ("Monthly Resets", m_resets_df, "Month", "#6366f1", True),
        ("Quarterly Resets", q_resets_df, "Quarter", "#f59e0b", True),
    ]:
        st.markdown(f'<div class="section-title">{label}</div>', unsafe_allow_html=True)
        if df.empty:
            st.info(f"No rows found for {label}.")
            continue
        r_df = df.copy()
        if "Date" in r_df.columns:
            r_df = r_df.sort_values("Date")
        chk = get_checkbox_cols(r_df)
        if chk:
            r_df["Completion %"] = (r_df[chk].mean(axis=1) * 100.0).round(0)
            active = r_df[r_df["Completion %"] > 0]
            if not active.empty and title_col in active.columns:
                fig_r = px.bar(active, x=title_col, y="Completion %", title=f"{label} — Active Progress", color_discrete_sequence=[bar_color])
                fig_r.update_yaxes(range=[0, 108], ticksuffix="%")
                fig_r.update_layout(xaxis_title="", yaxis_title="", showlegend=False)
                st.plotly_chart(style_plotly(fig_r, 250, legend_top=True), use_container_width=True)
        with st.expander(f"All {label} Rows ({len(r_df)})", expanded=expanded):
            cfg = (
                {"Completion %": st.column_config.ProgressColumn("Progress", format="%.0f%%", min_value=0, max_value=100)}
                if "Completion %" in r_df.columns
                else {}
            )
            st.dataframe(r_df, use_container_width=True, hide_index=True, column_config=cfg)
