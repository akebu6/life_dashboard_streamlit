import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from config import COMRADES_GOAL_KM
from metrics import find_crossing_month
from styles import fmt_k, insight_card, kpi_card, style_plotly


def render(ctx: dict) -> None:
    total_saved = ctx["total_saved"]
    total_target = ctx["total_target"]
    pct_done = ctx["pct_done"]
    extra_monthly = ctx["extra_monthly"]
    proj_df = ctx["proj_df"]
    pace_df = ctx["pace_df"]
    p50_avg = ctx["p50_avg"]
    p50_cur_streak = ctx["p50_cur_streak"]
    p50_best_streak = ctx["p50_best_streak"]
    p50_top_habit = ctx["p50_top_habit"]
    p50_low_habit = ctx["p50_low_habit"]
    resets_done = ctx["resets_done"]
    resets_tot = ctx["resets_tot"]
    resets_pct = ctx["resets_pct"]
    comrades_logged_km = ctx["comrades_logged_km"]
    comrades_days = ctx["comrades_days"]
    today_session_html = ctx["today_session_html"]

    o1, o2, o3, o4 = st.columns(4)
    o1.markdown(kpi_card("K100k Progress", fmt_k(total_saved), f"{pct_done:.1f}% complete", "pill-green"), unsafe_allow_html=True)
    o2.markdown(kpi_card("Project 50 Score", f"{p50_avg:.0f}%", f"Streak: {p50_cur_streak}d (best {p50_best_streak}d)", "pill-indigo"), unsafe_allow_html=True)
    o3.markdown(kpi_card("Resets Completed", f"{resets_done} / {resets_tot}", f"{resets_pct:.0f}% across 2027", "pill-amber"), unsafe_allow_html=True)
    c_pct = min((comrades_logged_km / COMRADES_GOAL_KM) * 100.0, 100.0)
    o4.markdown(kpi_card("Comrades Mileage", f"{comrades_logged_km:.0f} / 1,400 km", f"{c_pct:.1f}% · {comrades_days // 7} wks left", "pill-cyan"), unsafe_allow_html=True)

    next_goal_html = "All goals funded! 🎉"
    if not pace_df.empty:
        active_goals = pace_df[pace_df["Remaining (K)"] > 0].copy()
        if not active_goals.empty and "Target Date" in active_goals.columns:
            active_goals = active_goals.sort_values("Target Date")
            ng = active_goals.iloc[0]
            days_txt = f"{int(ng['Days Left'])}d left" if pd.notna(ng.get("Days Left")) else "upcoming"
            req_txt = f" · <b>{fmt_k(float(ng['Req. / Mo (K)']))}/mo</b>" if pd.notna(ng.get("Req. / Mo (K)")) else ""
            next_goal_html = f"<b>{ng['Goal']}</b> needs <b>{fmt_k(float(ng['Remaining (K)']))}</b> ({days_txt}){req_txt}"

    base_cross = find_crossing_month(proj_df, "Baseline Projected (K)", total_target)
    sim_cross = find_crossing_month(proj_df, "Simulated Projected (K)", total_target)
    proj_html = f"Baseline hits <b>K100k</b> in <b>{base_cross}</b>" if base_cross else "Adjust monthly pace to cross K100k in 2027"
    if extra_monthly != 0 and sim_cross:
        delta_sign = "+" if extra_monthly > 0 else ""
        proj_html += f" ({delta_sign}{fmt_k(extra_monthly)}/mo → <b>{sim_cross}</b>)"

    habit_html = (
        f"Top: <b>{p50_top_habit[0]}</b> ({p50_top_habit[1]:.0f}%)<br>Focus: <b>{p50_low_habit[0]}</b> ({p50_low_habit[1]:.0f}%)"
        if p50_top_habit[0] != "—"
        else "Check off habits in Notion to unlock live insights"
    )

    st.markdown(
        f"""
        <div class="insight-grid">
            {insight_card("Next Deadline", next_goal_html, "")}
            {insight_card("K100k Trajectory", proj_html, "indigo")}
            {insight_card("Project 50 Signal", habit_html, "pink")}
            {insight_card("Today's Run", today_session_html, "amber")}
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_left, col_right = st.columns([1.45, 1.0])
    with col_left:
        if not proj_df.empty:
            fig_proj = go.Figure()
            fig_proj.add_trace(
                go.Scatter(
                    x=proj_df["Month"],
                    y=proj_df["Baseline Projected (K)"],
                    mode="lines+markers",
                    name="Baseline Plan",
                    line=dict(color="#10b981", width=3),
                    marker=dict(size=7),
                    fill="tozeroy",
                    fillcolor="rgba(16, 185, 129, 0.12)",
                    hovertemplate="<b>%{x}</b><br>Projected: K%{y:,.0f}<extra></extra>",
                )
            )
            if extra_monthly != 0:
                fig_proj.add_trace(
                    go.Scatter(
                        x=proj_df["Month"],
                        y=proj_df["Simulated Projected (K)"],
                        mode="lines+markers",
                        name=f"What-If ({extra_monthly:+,.0f}/mo)",
                        line=dict(color="#6366f1", width=3, dash="dot"),
                        marker=dict(size=7),
                        hovertemplate="<b>%{x}</b><br>Simulated: K%{y:,.0f}<extra></extra>",
                    )
                )
            fig_proj.add_hline(
                y=total_target,
                line_dash="dash",
                line_color="#f59e0b",
                annotation_text=f"Goal: {fmt_k(total_target)}",
                annotation_position="top left",
                annotation_font_color="#fbbf24",
            )
            fig_proj.update_layout(
                title="Projected Path to K100,000 (Sidebar Slider = What-If)",
                xaxis_title="",
                yaxis_title="",
                yaxis=dict(tickprefix="K"),
            )
            st.plotly_chart(style_plotly(fig_proj, 370, legend_top=True), use_container_width=True)
        else:
            st.info("Add future months in `Monthly Tracker` in Notion to unlock the live K100k projection curve.")

    with col_right:
        comrades_score = min(max((1 - comrades_days / 210.0) * 100.0, 10.0), 100.0)
        cats = ["Finances (K100k)", "Project 50", "Resets", "Comrades Prep", "Finances (K100k)"]
        vals = [pct_done, p50_avg, resets_pct, comrades_score, pct_done]
        fig_rad = go.Figure()
        fig_rad.add_trace(
            go.Scatterpolar(
                r=vals,
                theta=cats,
                fill="toself",
                fillcolor="rgba(99, 102, 241, 0.28)",
                line=dict(color="#818cf8", width=2.5),
                hovertemplate="<b>%{theta}</b>: %{r:.0f}%<extra></extra>",
            )
        )
        fig_rad.update_layout(
            title="2027 Life Pulse Radar",
            polar=dict(
                bgcolor="rgba(15, 23, 42, 0.45)",
                radialaxis=dict(visible=True, range=[0, 100], ticksuffix="%", gridcolor="rgba(148,163,184,0.18)"),
                angularaxis=dict(gridcolor="rgba(148,163,184,0.18)"),
            ),
            showlegend=False,
        )
        st.plotly_chart(style_plotly(fig_rad, 370, legend_top=False), use_container_width=True)

    if not pace_df.empty:
        st.markdown('<div class="section-title">Goal Pace Snapshot</div>', unsafe_allow_html=True)
        show_c = [
            c
            for c in ["Goal", "Status", "Progress %", "Target (K)", "Total Saved (K)", "Remaining (K)", "Req. / Mo (K)", "Pace Status", "Target Date"]
            if c in pace_df.columns
        ]
        st.dataframe(
            pace_df[show_c],
            use_container_width=True,
            hide_index=True,
            column_config={
                "Progress %": st.column_config.ProgressColumn("Progress", format="%.0f%%", min_value=0, max_value=100),
                "Target (K)": st.column_config.NumberColumn("Target", format="K%.0f"),
                "Total Saved (K)": st.column_config.NumberColumn("Saved", format="K%.0f"),
                "Remaining (K)": st.column_config.NumberColumn("Remaining", format="K%.0f"),
                "Req. / Mo (K)": st.column_config.NumberColumn("Req. / Mo", format="K%.0f"),
            },
        )
