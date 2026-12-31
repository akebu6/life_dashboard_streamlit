import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from config import COMRADES_GOAL_KM, EXAMS_END, EXAMS_START, MONTH_ORDER, SHOE_RETIRE_KM
from metrics import compute_readiness_adjustment
from styles import kpi_card, progress_bar, style_plotly


def render(ctx: dict) -> None:
    today = ctx["today"]
    comrades_days = ctx["comrades_days"]
    c_weekly_df = ctx["c_weekly_df"]
    c_runs_df = ctx["c_runs_df"]
    comrades_logged_km = ctx["comrades_logged_km"]
    week_logged_km = ctx["week_logged_km"]
    week_target_km = ctx["week_target_km"]
    month_logged_km = ctx["month_logged_km"]
    month_target_km = ctx["month_target_km"]
    easy_pct = ctx["easy_pct"]
    quality_pct = ctx["quality_pct"]
    today_session_html = ctx["today_session_html"]
    today_planned_km = ctx["today_planned_km"]
    latest_recovery = ctx["latest_recovery"]

    st.markdown(
        f'<div class="insight-card" style="border-left-color:#10b981; margin-bottom:0.9rem;">'
        f'<div class="insight-kicker">Today\'s Prescribed Session · {today.strftime("%a, %b %d, %Y")}</div>'
        f'<div class="insight-text">{today_session_html}</div></div>',
        unsafe_allow_html=True,
    )

    c_pct = min((comrades_logged_km / COMRADES_GOAL_KM) * 100.0, 100.0)
    w_pct = min((week_logged_km / week_target_km) * 100.0, 100.0) if week_target_km else 0.0
    m_pct = min((month_logged_km / month_target_km) * 100.0, 100.0) if month_target_km else 0.0

    r1, r2, r3, r4 = st.columns(4)
    r1.markdown(kpi_card("Overall Pre-Race", f"{comrades_logged_km:.0f} / 1,400 km", f"{c_pct:.1f}% · {comrades_days}d to race", "pill-green"), unsafe_allow_html=True)
    r2.markdown(kpi_card("This Week", f"{week_logged_km:.1f} / {week_target_km:.0f} km", f"{w_pct:.0f}% of weekly goal", "pill-indigo"), unsafe_allow_html=True)
    r3.markdown(kpi_card(f"{today.strftime('%b %Y')} Target", f"{month_logged_km:.1f} / {month_target_km:.0f} km", f"{m_pct:.0f}% of monthly goal", "pill-amber"), unsafe_allow_html=True)
    guardrail_txt = f"{easy_pct:.0f}% Easy / {quality_pct:.0f}% Quality" if comrades_logged_km > 0 else "Goal: ~80% Easy / 20% Quality"
    r4.markdown(kpi_card("Zero-Junk Guardrail", guardrail_txt, "Log RPE in Notion", "pill-cyan"), unsafe_allow_html=True)

    st.markdown(
        progress_bar(
            "1,400 km Pre-Race Target Progress (Dec 28, 2026 – Jun 12, 2027)",
            f"{comrades_logged_km:.1f} / 1,400 km ({c_pct:.1f}%)",
            c_pct,
        ),
        unsafe_allow_html=True,
    )

    # ---------------- Auto-Regulated Readiness Run Adjuster ----------------
    st.markdown('<div class="section-title">🎯 Readiness-Adjusted Run Distance (Train by How You Feel)</div>', unsafe_allow_html=True)
    adj_col_l, adj_col_r = st.columns([1.2, 1.0])
    with adj_col_l:
        sl_def = float(latest_recovery.get("sleep_hrs") or 7.2)
        sc_def = int(latest_recovery.get("sleep_score") or 80)
        en_def = int(latest_recovery.get("energy") or 4)
        so_def = int(latest_recovery.get("soreness") or 2)
        km_def = float(today_planned_km if today_planned_km > 0 else 6.0)

        sc1, sc2 = st.columns(2)
        in_planned = sc1.number_input("Planned km", min_value=0.0, max_value=60.0, value=km_def, step=0.5)
        in_sleep_hrs = sc2.number_input("Sleep (hrs)", min_value=2.0, max_value=12.0, value=min(max(sl_def, 2.0), 12.0), step=0.1)
        sc3, sc4, sc5 = st.columns(3)
        in_sleep_score = sc3.slider("Sleep Score", 20, 100, min(max(sc_def, 20), 100))
        in_energy = sc4.slider("Energy (1–5)", 1, 5, min(max(en_def, 1), 5))
        in_soreness = sc5.slider("Soreness (1–5)", 1, 5, min(max(so_def, 1), 5))

    adj = compute_readiness_adjustment(in_planned, in_sleep_hrs, in_sleep_score, in_energy, in_soreness)
    with adj_col_r:
        score_str = f"{adj['score']}/100" if adj["score"] is not None else "—"
        st.markdown(
            kpi_card(
                f"Recommended Today · Readiness {score_str}",
                f"{adj['adjusted_km']:.1f} km",
                f"{adj['tier']} ({int(adj['multiplier']*100)}% of {in_planned:.1f} km)",
                adj["pill_cls"],
            ),
            unsafe_allow_html=True,
        )
        st.markdown(
            f'<div class="insight-card" style="border-left-color:{adj["color"]};">'
            f'<div class="insight-kicker">Coaching Call</div>'
            f'<div class="insight-text">{adj["advice"]}</div></div>',
            unsafe_allow_html=True,
        )

    if c_weekly_df.empty and c_runs_df.empty:
        st.info("Share **Comrades 2027 — Mileage & Daily Run Tracker** with your **Life Dashboard** Notion integration to pull live km logs and targets.")

    # Weekly Actual vs Target + Monthly Actual vs Target
    if not c_weekly_df.empty:
        wc_l, wc_r = st.columns([1.45, 1.0])
        with wc_l:
            fig_w = go.Figure()
            fig_w.add_trace(go.Bar(x=c_weekly_df["Week"].apply(lambda x: str(x).split(" ")[0]), y=c_weekly_df["Target km"], name="Target km", marker=dict(color="rgba(148,163,184,0.28)", line=dict(color="rgba(148,163,184,0.45)", width=1))))
            fig_w.add_trace(go.Bar(x=c_weekly_df["Week"].apply(lambda x: str(x).split(" ")[0]), y=c_weekly_df["Actual km"], name="Logged km", marker=dict(color="#10b981")))
            fig_w.update_layout(title="24-Week Mileage Plan: Target vs. Logged", barmode="overlay", xaxis_title="", yaxis_title="km")
            st.plotly_chart(style_plotly(fig_w, 340, legend_top=True), use_container_width=True)
        with wc_r:
            m_agg = c_weekly_df.groupby("Month", as_index=False)[["Target km", "Actual km"]].sum()
            m_agg["ord"] = m_agg["Month"].apply(lambda x: MONTH_ORDER.index(x) if x in MONTH_ORDER else 99)
            m_agg = m_agg.sort_values("ord").drop(columns=["ord"])
            fig_mo = go.Figure()
            fig_mo.add_trace(go.Bar(x=m_agg["Month"], y=m_agg["Target km"], name="Target km", marker=dict(color="rgba(99,102,241,0.35)")))
            fig_mo.add_trace(go.Bar(x=m_agg["Month"], y=m_agg["Actual km"], name="Logged km", marker=dict(color="#6366f1")))
            fig_mo.update_layout(title="Monthly Targets vs. Logged km", barmode="overlay", xaxis_title="", yaxis_title="km")
            st.plotly_chart(style_plotly(fig_mo, 340, legend_top=True), use_container_width=True)

    # Long-Run Build & Taper Curve
    if not c_weekly_df.empty and "Week_dt" in c_weekly_df.columns:
        lr_x = pd.to_datetime(c_weekly_df["Week_dt"])
        lr_y = c_weekly_df["Long Run Target (km)"]
        lr_phase = c_weekly_df.get("Phase", "")
    else:
        lr_x = pd.to_datetime(["2026-12-28","2027-01-04","2027-01-11","2027-01-18","2027-01-25","2027-02-01","2027-02-08","2027-02-15","2027-02-22","2027-03-01","2027-03-08","2027-03-15","2027-03-22","2027-03-29","2027-04-05","2027-04-12","2027-04-19","2027-04-26","2027-05-03","2027-05-10","2027-05-17","2027-05-24","2027-05-31","2027-06-07"])
        lr_y = [10,12,14,12,16,18,21,24,26,18,28,32,34,22,36,42,46,24,52,56,24,16,8,89]
        lr_phase = ["Project 50"]*7 + ["Build"]*8 + ["Peak"]*5 + ["Taper & Exams"]*4

    fig_run = go.Figure()
    fig_run.add_trace(
        go.Scatter(
            x=lr_x,
            y=lr_y,
            mode="lines+markers",
            name="Long Run / Race",
            line=dict(color="#10b981", width=3),
            marker=dict(size=8, color="#34d399"),
            fill="tozeroy",
            fillcolor="rgba(16, 185, 129, 0.14)",
            text=lr_phase,
            hovertemplate="<b>%{x|%b %d, %Y}</b><br>%{y} km · %{text}<extra></extra>",
        )
    )
    fig_run.add_shape(type="rect", x0=EXAMS_START.isoformat(), x1=EXAMS_END.isoformat(), y0=0, y1=1, xref="x", yref="paper", fillcolor="rgba(99, 102, 241, 0.22)", line_width=0, layer="below")
    fig_run.add_annotation(x=EXAMS_START.isoformat(), y=1.0, xref="x", yref="paper", text="Master's Exams", showarrow=False, xanchor="left", yanchor="top", font=dict(color="#a5b4fc", size=12), yshift=-6)
    fig_run.add_shape(type="line", x0=today.isoformat(), x1=today.isoformat(), y0=0, y1=1, xref="x", yref="paper", line=dict(color="#f59e0b", width=2, dash="dash"))
    fig_run.add_annotation(x=today.isoformat(), y=1.0, xref="x", yref="paper", text="Today", showarrow=False, xanchor="left", yanchor="top", font=dict(color="#fbbf24", size=12), xshift=5, yshift=-6)
    fig_run.update_layout(title="Long-Run Build & Taper Curve (Peak Before Master's Exams)", xaxis_title="", yaxis_title="Distance (km)", showlegend=False)
    st.plotly_chart(style_plotly(fig_run, 330, legend_top=True), use_container_width=True)

    # Recovery & Shoe Rotation
    if not c_runs_df.empty:
        rec_cols = [c for c in ["Sleep (hrs)", "Sleep Score", "Soreness (1-5)", "Energy (1-5)"] if c in c_runs_df.columns]
        rec_df = c_runs_df.dropna(subset=rec_cols, how="all").copy() if rec_cols else pd.DataFrame()
        has_shoes = "Shoe Pair" in c_runs_df.columns and "Actual km" in c_runs_df.columns and c_runs_df["Shoe Pair"].notna().any()

        rc_l, rc_r = st.columns([1.25, 1.0])
        with rc_l:
            if not rec_df.empty and "Date_dt" in rec_df.columns:
                fig_rec = go.Figure()
                if "Sleep (hrs)" in rec_df.columns:
                    fig_rec.add_trace(go.Scatter(x=rec_df["Date_dt"], y=rec_df["Sleep (hrs)"], name="Sleep (hrs)", mode="lines+markers", line=dict(color="#06b6d4", width=2.5)))
                if "Energy (1-5)" in rec_df.columns:
                    fig_rec.add_trace(go.Scatter(x=rec_df["Date_dt"], y=rec_df["Energy (1-5)"], name="Energy (1–5)", mode="lines+markers", line=dict(color="#10b981", width=2.5)))
                if "Soreness (1-5)" in rec_df.columns:
                    fig_rec.add_trace(go.Scatter(x=rec_df["Date_dt"], y=rec_df["Soreness (1-5)"], name="Soreness (1–5)", mode="lines+markers", line=dict(color="#f43f5e", width=2.5, dash="dot")))
                fig_rec.update_layout(title="Recovery Signals Over Time", xaxis_title="", yaxis_title="")
                st.plotly_chart(style_plotly(fig_rec, 290, legend_top=True), use_container_width=True)
            else:
                st.info("Log **Sleep (hrs)**, **Sleep Score**, **Soreness**, or **Energy** in Notion to plot recovery trends.")

        with rc_r:
            if has_shoes:
                shoe_df = c_runs_df.dropna(subset=["Shoe Pair"]).groupby("Shoe Pair", as_index=False)["Actual km"].sum().sort_values("Actual km", ascending=True)
                fig_sh = go.Figure()
                fig_sh.add_trace(go.Bar(y=shoe_df["Shoe Pair"], x=shoe_df["Actual km"], orientation="h", marker=dict(color="#6366f1"), hovertemplate="<b>%{y}</b><br>%{x:.1f} km<extra></extra>"))
                fig_sh.add_vline(x=SHOE_RETIRE_KM, line_dash="dash", line_color="#f59e0b")
                fig_sh.add_annotation(x=SHOE_RETIRE_KM, y=1.0, xref="x", yref="paper", text=f"Retire ~{int(SHOE_RETIRE_KM)} km", showarrow=False, xanchor="right", yanchor="top", font=dict(color="#fbbf24", size=11))
                fig_sh.update_layout(title="Shoe Pair Mileage (km)", xaxis_title="", yaxis_title="", showlegend=False)
                st.plotly_chart(style_plotly(fig_sh, 290, legend_top=False), use_container_width=True)
            else:
                st.info(f"Select a **Shoe Pair** when logging runs in Notion to track rotation km (warning at ~{int(SHOE_RETIRE_KM)} km).")

        st.markdown('<div class="section-title">Upcoming & Recent Daily Run Log</div>', unsafe_allow_html=True)
        show_cols = [
            c
            for c in [
                "Date", "Session", "Week", "Workout Type", "Planned km", "Actual km", "Done",
                "Effort / RPE", "Sleep (hrs)", "Sleep Score", "Soreness (1-5)", "Energy (1-5)", "Niggle Notes", "Shoe Pair", "Purpose / Notes"
            ]
            if c in c_runs_df.columns
        ]
        st.dataframe(c_runs_df[show_cols], use_container_width=True, hide_index=True)

    if not c_weekly_df.empty:
        with st.expander("All 24 Weekly Mileage Targets (Sum = 1,400 km Pre-Race)", expanded=False):
            w_cols = [c for c in ["Week", "Month", "Phase", "Target km", "Actual km", "Long Run Target (km)", "Key Focus"] if c in c_weekly_df.columns]
            st.dataframe(c_weekly_df[w_cols], use_container_width=True, hide_index=True)
