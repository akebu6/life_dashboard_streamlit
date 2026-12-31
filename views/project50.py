import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from styles import kpi_card, style_plotly


def render(ctx: dict) -> None:
    p50_df = ctx["p50_df"]
    p50_started = ctx["p50_started"]
    p50_chk_cols = ctx["p50_chk_cols"]
    p50_avg = ctx["p50_avg"]
    p50_cur_streak = ctx["p50_cur_streak"]
    p50_best_streak = ctx["p50_best_streak"]
    p50_day_num = ctx["p50_day_num"]

    if p50_df.empty:
        st.info("No Project 50 rows loaded yet. Make sure the **Project 50** page is connected to your Notion integration.")
        return

    perfect_days = int((p50_df["Completion %"] >= 99.5).sum())

    k1, k2, k3, k4 = st.columns(4)
    k1.markdown(kpi_card("Days Logged", f"{len(p50_started)} / {len(p50_df)}", f"Day {p50_day_num} today", "pill-green"), unsafe_allow_html=True)
    k2.markdown(kpi_card("Average Score", f"{p50_avg:.0f}%", "Across active days", "pill-indigo"), unsafe_allow_html=True)
    k3.markdown(kpi_card("Current Streak", f"{p50_cur_streak} days", f"Best: {p50_best_streak} · {perfect_days} perfect", "pill-amber"), unsafe_allow_html=True)
    k4.markdown(kpi_card("Active Habits", f"{len(p50_chk_cols)}", "Auto-detected from Notion", "pill-pink"), unsafe_allow_html=True)

    x_col = "Day" if "Day" in p50_df.columns else ("Date" if "Date" in p50_df.columns else p50_df.columns[0])
    plot_df = p50_started.copy() if not p50_started.empty else p50_df.head(10).copy()
    plot_df["7-Day Rolling %"] = plot_df["Completion %"].rolling(7, min_periods=1).mean()

    p_left, p_right = st.columns([1.25, 1.0])
    with p_left:
        fig_p50 = go.Figure()
        fig_p50.add_trace(
            go.Bar(
                x=plot_df[x_col],
                y=plot_df["Completion %"],
                name="Daily %",
                marker=dict(color="rgba(16, 185, 129, 0.55)"),
                hovertemplate="<b>%{x}</b><br>Score: %{y:.0f}%<extra></extra>",
            )
        )
        fig_p50.add_trace(
            go.Scatter(
                x=plot_df[x_col],
                y=plot_df["7-Day Rolling %"],
                name="7-Day Trend",
                mode="lines+markers",
                line=dict(color="#818cf8", width=3),
                marker=dict(size=6),
            )
        )
        fig_p50.update_yaxes(range=[0, 108], ticksuffix="%")
        fig_p50.update_layout(title="Daily Completion & 7-Day Rolling Trend", xaxis_title="", yaxis_title="")
        st.plotly_chart(style_plotly(fig_p50, 350, legend_top=True), use_container_width=True)

    with p_right:
        if p50_chk_cols and not p50_started.empty:
            habit_rates = p50_started[p50_chk_cols].mean().mul(100).sort_values(ascending=True).reset_index()
            habit_rates.columns = ["Habit", "Consistency %"]
            fig_h = px.bar(
                habit_rates,
                x="Consistency %",
                y="Habit",
                orientation="h",
                title="Habit Consistency",
                color="Consistency %",
                color_continuous_scale="Tealgrn",
            )
            fig_h.update_xaxes(range=[0, 108], ticksuffix="%")
            fig_h.update_layout(xaxis_title="", yaxis_title="", coloraxis_showscale=False)
            st.plotly_chart(style_plotly(fig_h, max(350, len(p50_chk_cols) * 24), legend_top=True), use_container_width=True)

    if p50_chk_cols and not p50_started.empty:
        st.markdown('<div class="section-title">Habit × Day Heatmap</div>', unsafe_allow_html=True)
        mat = p50_started[p50_chk_cols].astype(int).T
        mat.columns = [str(v) for v in p50_started[x_col]]
        fig_hm = go.Figure(
            data=go.Heatmap(
                z=mat.values,
                x=list(mat.columns),
                y=list(mat.index),
                colorscale=[[0, "#1e293b"], [1, "#10b981"]],
                showscale=False,
                xgap=3,
                ygap=3,
                hovertemplate="<b>%{y}</b><br>%{x}: %{z}<extra></extra>",
            )
        )
        fig_hm.update_layout(title="Green = Completed · Slate = Missed", xaxis_title="", yaxis_title="")
        st.plotly_chart(style_plotly(fig_hm, max(300, len(p50_chk_cols) * 26), legend_top=False), use_container_width=True)

    with st.expander("View Full Project 50 Table", expanded=False):
        st.dataframe(p50_df, use_container_width=True, hide_index=True)
