import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from config import COMRADES_DATE, COMRADES_GOAL_KM, EXAMS_END, EXAMS_START, MONTH_ORDER, SHOE_RETIRE_KM
from metrics import build_weekly_rebalance_plan, compute_readiness_adjustment
from styles import headline_card, kpi_card, progress_bar, style_plotly

# Intervals.icu example palette: Cyan, Lavender, Pink
IV_CYAN = "#22D3EE"
IV_PURPLE = "#A598FF"
IV_PINK = "#FF4D7D"


def _safe_float(val, default: float) -> float:
    try:
        if val is None or pd.isna(val):
            return default
        f = float(val)
        return f if f > 0 else default
    except Exception:
        return default


def _safe_int(val, default: int) -> int:
    try:
        if val is None or pd.isna(val):
            return default
        f = float(val)
        return int(round(f)) if f > 0 else default
    except Exception:
        return default


def _render_readiness_adjuster(target_planned_km: float, latest_recovery: dict, heading: str, coach_ctx: dict) -> None:
    if coach_ctx.get("today_note"):
        st.markdown(
            f'<div class="insight-card" style="border-left-color:#22d3ee;margin-bottom:0.75rem;">'
            f'<div class="insight-kicker">Today&#39;s Status</div>'
            f'<div class="insight-text">{coach_ctx["today_note"]}</div></div>',
            unsafe_allow_html=True,
        )

    day_label = coach_ctx.get("day_label", heading)
    adj_col_l, adj_col_r = st.columns([1.2, 1.0])
    with adj_col_l:
        sl_def = _safe_float(latest_recovery.get("sleep_hrs"), 7.2)
        sc_def = _safe_int(latest_recovery.get("sleep_score"), 80)
        en_def = _safe_int(latest_recovery.get("energy"), 4)
        so_def = _safe_int(latest_recovery.get("soreness"), 2)
        km_def = float(max(_safe_float(target_planned_km, 0.0), 0.0))

        sc1, sc2 = st.columns(2)
        in_planned = sc1.number_input("Planned km", min_value=0.0, max_value=60.0, value=km_def, step=0.5)
        in_sleep_hrs = sc2.number_input("Sleep (hrs)", min_value=2.0, max_value=12.0, value=min(max(sl_def, 2.0), 12.0), step=0.1)
        sc3, sc4, sc5 = st.columns(3)
        in_sleep_score = sc3.slider("Sleep Score", 20, 100, min(max(sc_def, 20), 100))
        in_energy = sc4.slider("Energy (1–5)", 1, 5, min(max(en_def, 1), 5))
        in_soreness = sc5.slider("Soreness (1–5)", 1, 5, min(max(so_def, 1), 5))

    adj = compute_readiness_adjustment(
        in_planned,
        in_sleep_hrs,
        in_sleep_score,
        in_energy,
        in_soreness,
        tsb=coach_ctx.get("tsb"),
        week_logged_km=coach_ctx.get("week_logged_km"),
        week_target_km=coach_ctx.get("week_target_km"),
        remaining_week_planned_km=coach_ctx.get("remaining_week_planned_km"),
        is_long_run=coach_ctx.get("is_long_run", False),
        day_label=day_label,
    )
    with adj_col_r:
        score_str = f"{adj['score']}/100" if adj["score"] is not None else "—"
        if in_planned <= 0:
            st.markdown(
                kpi_card(
                    f"{heading} · Readiness {score_str}",
                    "0.0 km",
                    "Scheduled Rest / Recovery Day",
                    "pill-green",
                ),
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<div class="insight-card" style="border-left-color:#10b981;">'
                f'<div class="insight-kicker">Smart Coach Call</div>'
                f'<div class="insight-text">{adj["advice"]}</div></div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                kpi_card(
                    f"{heading} · Readiness {score_str}",
                    f"{adj['adjusted_km']:.1f} km",
                    f"{adj['tier']} ({int(adj['multiplier']*100)}% of {in_planned:.1f} km)",
                    adj["pill_cls"],
                ),
                unsafe_allow_html=True,
            )
            reason_html = "".join(f"<li style='margin:0.15rem 0;'>{r}</li>" for r in adj.get("reasons", []))
            st.markdown(
                f'<div class="insight-card" style="border-left-color:{adj["color"]};">'
                f'<div class="insight-kicker">Smart Coach Call</div>'
                f'<div class="insight-text">{adj["advice"]}'
                f'<ul style="margin:0.4rem 0 0 1.1rem;padding:0;color:#9e9eb8;font-size:0.82rem;">{reason_html}</ul>'
                f'</div></div>',
                unsafe_allow_html=True,
            )


def _render_single_night_chart(df: pd.DataFrame, col: str, title: str, unit: str, color: str, as_bars: bool = False) -> None:
    sub = df[["Date_dt", col]].dropna().copy()
    if sub.empty:
        return
    sub["dt"] = pd.to_datetime(sub["Date_dt"])
    sub["ma7"] = sub[col].rolling(7, min_periods=1).mean()
    fig = go.Figure()
    if as_bars:
        fig.add_trace(go.Bar(x=sub["dt"], y=sub[col], name="Night", marker=dict(color=color, opacity=0.45), hovertemplate=f"<b>%{{x|%b %d}}</b><br>%{{y:.1f}} {unit}<extra></extra>"))
    else:
        fig.add_trace(go.Scatter(x=sub["dt"], y=sub[col], name="Night", mode="markers+lines", line=dict(color=color, width=1.4), marker=dict(size=5, color=color), opacity=0.55, hovertemplate=f"<b>%{{x|%b %d}}</b><br>%{{y:.1f}} {unit}<extra></extra>"))
    fig.add_trace(go.Scatter(x=sub["dt"], y=sub["ma7"], name="7-night avg", mode="lines", line=dict(color=color, width=2.8)))
    fig.update_layout(title=title, xaxis_title="", yaxis_title=unit)
    st.plotly_chart(style_plotly(fig, 260, legend_top=True), use_container_width=True)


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
    tomorrow_session_html = ctx.get("tomorrow_session_html", "")
    today_planned_km = ctx["today_planned_km"]
    tomorrow_planned_km = ctx.get("tomorrow_planned_km", 0.0)
    today_done = ctx.get("today_done", False)
    today_actual_km = ctx.get("today_actual_km", 0.0)
    latest_recovery = ctx["latest_recovery"]
    recent_runs_df = ctx.get("recent_runs_df", pd.DataFrame())
    sleep_df = ctx.get("sleep_df", pd.DataFrame())
    daily_load_df = ctx.get("daily_load_df", pd.DataFrame())
    pmc_df = ctx.get("pmc_df", pd.DataFrame())
    pmc_source = ctx.get("pmc_source", "Estimated from Notion logs")
    steps_df = ctx.get("steps_df", pd.DataFrame())
    steps_today = ctx.get("steps_today", 0)
    steps_week = ctx.get("steps_week", 0)
    steps_overall = ctx.get("steps_overall", 0)
    steps_avg = ctx.get("steps_avg", 0)
    steps_source = ctx.get("steps_source", "Notion Daily Run Log")
    iv_connected = ctx.get("iv_connected", False)
    iv_runs_count = ctx.get("iv_runs_count", 0)
    iv_runs_km = ctx.get("iv_runs_km", 0.0)
    iv_activities_df = ctx.get("iv_activities_df", pd.DataFrame())

    # Clean 3-tab layout inspired by Intervals.icu example pages — zero crowding!
    sub_runner, sub_sleep, sub_race = st.tabs(
        ["🏃 Runner's Page", "😴 Sleep & Recovery", "🏔️ Race Build-Up"]
    )

    # =========================================================================
    # TAB 1: RUNNER'S PAGE (mirrors intervals.icu/connector/examples/runner/)
    # =========================================================================
    with sub_runner:
        if iv_connected and iv_runs_count > 0:
            big_val = f"{iv_runs_km:.1f} km"
            sub_txt = f"<b>{iv_runs_count} runs</b> auto-synced from Strava via Intervals.icu · {today_session_html}"
        elif today_done:
            big_val = f"{today_actual_km:.1f} km today" if today_actual_km > 0 else "Today complete"
            tmrw = f" · Up next: {tomorrow_session_html}" if tomorrow_session_html else ""
            sub_txt = f"{today_session_html}{tmrw}"
        else:
            big_val = f"{today_planned_km:.0f} km planned" if today_planned_km > 0 else "Recovery / Strength"
            sub_txt = today_session_html

        st.markdown(headline_card(f"Runner's Page · {today.strftime('%a, %b %d, %Y')}", big_val, sub_txt), unsafe_allow_html=True)

        # Compact key tiles
        k1, k2, k3, k4 = st.columns(4)
        w_pct = min((week_logged_km / week_target_km) * 100.0, 100.0) if week_target_km else 0.0
        m_pct = min((month_logged_km / month_target_km) * 100.0, 100.0) if month_target_km else 0.0
        k1.markdown(kpi_card("This Week", f"{week_logged_km:.1f} km", f"{w_pct:.0f}% of {week_target_km:.0f} km", "pill-cyan"), unsafe_allow_html=True)
        k2.markdown(kpi_card(today.strftime("%b %Y"), f"{month_logged_km:.1f} km", f"{m_pct:.0f}% of {month_target_km:.0f} km", "pill-indigo"), unsafe_allow_html=True)
        k3.markdown(kpi_card("Comrades Total", f"{comrades_logged_km:.0f} / 1,400", f"{comrades_days} days left", "pill-green"), unsafe_allow_html=True)
        k4.markdown(kpi_card("Today's Steps", f"{steps_today:,}", f"Wk: {steps_week:,} · Avg: {steps_avg:,}", "pill-amber"), unsafe_allow_html=True)

        # Main Chart: Running distance by week, km
        if not c_weekly_df.empty:
            vis_w = c_weekly_df.head(16).copy()
            fig_wk = go.Figure()
            fig_wk.add_trace(go.Bar(x=vis_w["Week"].apply(lambda x: str(x).split(" ")[0]), y=vis_w["Target km"], name="Target km", marker=dict(color="rgba(158,158,184,0.22)")))
            fig_wk.add_trace(go.Bar(x=vis_w["Week"].apply(lambda x: str(x).split(" ")[0]), y=vis_w["Actual km"], name="Logged km (auto + Notion)", marker=dict(color=IV_CYAN)))
            fig_wk.update_layout(title="Running Distance by Week (km)", barmode="overlay", xaxis_title="", yaxis_title="km")
            st.plotly_chart(style_plotly(fig_wk, 330, legend_top=True), use_container_width=True)

        # Clean Last 10 Runs Table (mirrors Intervals.icu Runner's page)
        st.markdown('<div class="section-title">Last 10 Runs</div>', unsafe_allow_html=True)
        if not recent_runs_df.empty:
            st.dataframe(recent_runs_df, use_container_width=True, hide_index=True)
        else:
            st.info("Once a run syncs from **Strava → Intervals.icu** (or you log one in Notion), your recent runs with distance, time, pace, and heart rate appear here automatically.")

        # Collapsible Readiness Adjuster + Steps History so the page stays breathable
        coach_heading = ctx.get("coach_heading", "Tomorrow Preview" if today_done else "Recommended Today")
        coach_planned_km = ctx.get("coach_planned_km", tomorrow_planned_km if today_done else today_planned_km)
        with st.expander(f"🎯 Smart Coach — {coach_heading} (How Far Should I Run?)", expanded=True):
            coach_ctx = {
                "tsb": ctx.get("latest_tsb"),
                "week_logged_km": week_logged_km,
                "week_target_km": week_target_km,
                "remaining_week_planned_km": ctx.get("remaining_week_planned_km"),
                "is_long_run": ctx.get("coach_is_long_run", ctx.get("target_is_long_run", False)),
                "day_label": ctx.get("coach_day_label", coach_heading),
                "today_note": ctx.get("coach_today_note", ""),
            }
            _render_readiness_adjuster(coach_planned_km, latest_recovery, coach_heading, coach_ctx)
            rem_w_df = ctx.get("remaining_week_df", pd.DataFrame())
            if not rem_w_df.empty and week_target_km > 0:
                _quick_adj = compute_readiness_adjustment(
                    coach_planned_km,
                    _safe_float(latest_recovery.get("sleep_hrs"), 7.2),
                    _safe_int(latest_recovery.get("sleep_score"), 80),
                    _safe_int(latest_recovery.get("energy"), 4),
                    _safe_int(latest_recovery.get("soreness"), 2),
                    tsb=ctx.get("latest_tsb"),
                )
                plan_tbl, proj_wk = build_weekly_rebalance_plan(
                    rem_w_df,
                    week_logged_km=week_logged_km,
                    week_target_km=week_target_km,
                    readiness_score=_quick_adj.get("score"),
                    tsb=ctx.get("latest_tsb"),
                )
                if not plan_tbl.empty:
                    gap_left = week_target_km - proj_wk
                    gap_note = f" · `{gap_left:.1f} km` left unforced (safe +25% cap)" if gap_left > 0.5 else " · **Hits weekly target!**"
                    mp_spill = float(ctx.get("macro_pace", {}).get("spillover_km", 0.0) or 0.0)
                    base_wt = float(ctx.get("base_week_target_km", week_target_km) or week_target_km)
                    spill_txt = f" · incl. `+{mp_spill:.1f} km` spillover from past weeks over base `{base_wt:.0f} km`" if mp_spill > 0 else ""
                    st.markdown(f"**Rest of Week — Smart Coach Plan** *(logged `{week_logged_km:.1f}` / `{week_target_km:.1f} km`{spill_txt} · projected `{proj_wk:.1f} km`{gap_note})*")
                    st.dataframe(plan_tbl, use_container_width=True, hide_index=True)

        with st.expander(f"👣 Steps History — Daily, Weekly & Overall ({steps_overall:,} total)", expanded=False):
            s1, s2, s3, s4 = st.columns(4)
            s1.markdown(kpi_card("Today", f"{steps_today:,}", today.strftime("%b %d"), "pill-cyan"), unsafe_allow_html=True)
            s2.markdown(kpi_card("This Week", f"{steps_week:,}", "Mon–Sun", "pill-indigo"), unsafe_allow_html=True)
            s3.markdown(kpi_card("Overall", f"{steps_overall:,}", steps_source, "pill-green"), unsafe_allow_html=True)
            s4.markdown(kpi_card("Daily Avg", f"{steps_avg:,}", "Logged days", "pill-amber"), unsafe_allow_html=True)
            if not steps_df.empty:
                recent_steps = steps_df.tail(30).copy()
                fig_steps = go.Figure()
                bar_colors = [IV_CYAN if v >= 10000 else IV_PURPLE for v in recent_steps["steps"]]
                fig_steps.add_trace(go.Bar(x=pd.to_datetime(recent_steps["Date_dt"]), y=recent_steps["steps"], marker=dict(color=bar_colors), hovertemplate="<b>%{x|%b %d}</b><br>%{y:,} steps<extra></extra>"))
                fig_steps.add_shape(type="line", x0=0, x1=1, y0=10000, y1=10000, xref="paper", yref="y", line=dict(color=IV_PINK, width=1.6, dash="dash"))
                fig_steps.add_annotation(x=1.0, y=10000, xref="paper", yref="y", text="10k goal", showarrow=False, xanchor="right", yanchor="bottom", font=dict(color=IV_PINK, size=11))
                fig_steps.update_layout(title="Daily Steps (Last 30 Logged Days)", xaxis_title="", yaxis_title="Steps", showlegend=False)
                st.plotly_chart(style_plotly(fig_steps, 260, legend_top=False), use_container_width=True)
            else:
                st.info("Log daily **Steps** in Notion or connect **Health Sync → Intervals.icu** to populate your daily trend.")

        iv_meta = ctx.get("iv_meta", {})
        rec_src = ctx.get("recovery_sources", {})
        with st.expander("🔌 Sync Diagnostics (Intervals.icu vs Notion)", expanded=False):
            if iv_connected:
                st.markdown(
                    f"""
                    - **Intervals.icu API:** Connected (`{iv_meta.get('wellness_rows', 0)}` wellness days · latest: `{iv_meta.get('latest_wellness_date') or 'none'}`)
                    - **Sleep (hrs) days from Intervals.icu:** `{iv_meta.get('sleep_days', 0)}` *(active source: `{rec_src.get('sleep_hrs', '—')}`)*
                    - **Sleep Score days from Intervals.icu:** `{iv_meta.get('sleep_score_days', 0)}` *(active source: `{rec_src.get('sleep_score', '—')}`)*
                    - **Steps days from Intervals.icu:** `{iv_meta.get('steps_days', 0)}` *(active source: `{steps_source}`)*
                    - **CTL/ATL/TSB days from Intervals.icu:** `{iv_meta.get('ctl_days', 0)}` *(PMC source: `{pmc_source}`)*
                    - **Activities / Runs returned:** `{iv_meta.get('activities_rows', 0)}` total / `{iv_meta.get('runs_rows', 0)}` runs *(remember: Strava blocks forwarding Strava-imported activities via API)*
                    """
                )
            else:
                st.warning(f"Intervals.icu not connected. {iv_meta.get('error') or 'Check INTERVALS_ATHLETE_ID & INTERVALS_API_KEY in Secrets.'}")
            st.caption("Tip: Hit **🔄 Refresh Data** in the sidebar after syncing Health Sync to bypass the 2-minute cache.")

        st.markdown('<div class="iv-footnote">Distances & wellness merge <b>Intervals.icu first</b>, using Notion only to fill missing dates or manual overrides.</div>', unsafe_allow_html=True)

    # =========================================================================
    # TAB 2: SLEEP & RECOVERY (mirrors intervals.icu/connector/examples/sleep-recovery/)
    # =========================================================================
    with sub_sleep:
        latest_sc = latest_recovery.get("sleep_score")
        latest_sl = latest_recovery.get("sleep_hrs")
        latest_en = latest_recovery.get("energy")
        latest_so = latest_recovery.get("soreness")

        if latest_sc is not None and pd.notna(latest_sc):
            hl_big = f"Sleep Score {int(round(float(latest_sc)))} / 100"
            hl_sub = f"Latest sleep & recovery snapshot · Time asleep: <b>{float(latest_sl):.1f} hrs</b>" if latest_sl and pd.notna(latest_sl) else "Latest sleep & recovery snapshot."
        elif latest_sl is not None and pd.notna(latest_sl):
            hl_big = f"{float(latest_sl):.1f} hrs asleep"
            hl_sub = "Time asleep syncs from Intervals.icu; add Sleep Score, Energy, or Soreness in Notion whenever you want them plotted."
        else:
            hl_big = "Recovery Ready"
            hl_sub = "Log sleep, energy & soreness in Notion — or sync sleep via <b>Health Sync → Intervals.icu</b> — to track night-by-night trends."

        st.markdown(headline_card("Sleep & Recovery", hl_big, hl_sub), unsafe_allow_html=True)

        rc1, rc2, rc3, rc4 = st.columns(4)
        rc1.markdown(kpi_card("Time Asleep", f"{float(latest_sl):.1f} h" if latest_sl and pd.notna(latest_sl) else "—", "Last night", "pill-cyan"), unsafe_allow_html=True)
        rc2.markdown(kpi_card("Sleep Score", f"{int(round(float(latest_sc)))}" if latest_sc and pd.notna(latest_sc) else "—", "Out of 100", "pill-indigo"), unsafe_allow_html=True)
        rc3.markdown(kpi_card("Energy", f"{int(round(float(latest_en)))} / 5" if latest_en and pd.notna(latest_en) else "—", "Higher is better", "pill-green"), unsafe_allow_html=True)
        rc4.markdown(kpi_card("Soreness", f"{int(round(float(latest_so)))} / 5" if latest_so and pd.notna(latest_so) else "—", "Lower is better", "pill-pink"), unsafe_allow_html=True)

        if not sleep_df.empty and "Date_dt" in sleep_df.columns:
            col_a, col_b = st.columns(2)
            with col_a:
                if "sleep_hrs" in sleep_df.columns and sleep_df["sleep_hrs"].notna().any():
                    _render_single_night_chart(sleep_df, "sleep_hrs", "Time Asleep", "hrs", IV_CYAN, as_bars=True)
                if "Energy (1-5)" in sleep_df.columns and sleep_df["Energy (1-5)"].notna().any():
                    _render_single_night_chart(sleep_df, "Energy (1-5)", "Morning Energy (1–5)", "Level", "#34d399")
            with col_b:
                if "sleepScore" in sleep_df.columns and sleep_df["sleepScore"].notna().any():
                    _render_single_night_chart(sleep_df, "sleepScore", "Sleep Score (0–100)", "Score", IV_PURPLE)
                if "Soreness (1-5)" in sleep_df.columns and sleep_df["Soreness (1-5)"].notna().any():
                    _render_single_night_chart(sleep_df, "Soreness (1-5)", "Soreness (1–5)", "Level", IV_PINK)
        else:
            st.info("No night-by-night sleep records yet. Once synced or logged in Notion, each recovery metric gets its own clean trend chart here.")

        # Daily Training Load for context
        if not daily_load_df.empty:
            st.markdown('<div class="section-title">Daily Training Load (Context)</div>', unsafe_allow_html=True)
            ld = daily_load_df.tail(45).copy()
            fig_ld = go.Figure()
            fig_ld.add_trace(go.Bar(x=pd.to_datetime(ld["Date_dt"]), y=ld["load"], name="Daily Load", marker=dict(color=IV_CYAN, opacity=0.65)))
            fig_ld.update_layout(title="Training Load by Day", xaxis_title="", yaxis_title="Load", showlegend=False)
            st.plotly_chart(style_plotly(fig_ld, 240, legend_top=False), use_container_width=True)

        if not sleep_df.empty:
            st.markdown('<div class="section-title">Recent Nights</div>', unsafe_allow_html=True)
            disp_s = sleep_df.sort_values("Date_dt", ascending=False).head(14).copy()
            disp_s["Date"] = disp_s["Date_dt"].apply(lambda d: d.strftime("%a, %d %b") if pd.notna(d) else "—")
            keep = [c for c in ["Date", "sleep_hrs", "sleepScore", "Energy (1-5)", "Soreness (1-5)"] if c in disp_s.columns]
            st.dataframe(disp_s[keep].rename(columns={"sleep_hrs": "Asleep (hrs)", "sleepScore": "Score"}), use_container_width=True, hide_index=True)

        st.markdown('<div class="iv-footnote">Hard training, late meals, stress, and poor sleep all show up in energy and soreness — treat single nights as signals and watch the 7-night line.</div>', unsafe_allow_html=True)

    # =========================================================================
    # TAB 3: RACE BUILD-UP (mirrors intervals.icu/connector/examples/race-build-up/)
    # =========================================================================
    with sub_race:
        full_weeks = comrades_days // 7
        c_pct = min((comrades_logged_km / COMRADES_GOAL_KM) * 100.0, 100.0)
        ctl_now = float(pmc_df["ctl"].iloc[-1]) if not pmc_df.empty and "ctl" in pmc_df.columns else 0.0
        atl_now = float(pmc_df["atl"].iloc[-1]) if not pmc_df.empty and "atl" in pmc_df.columns else 0.0
        tsb_now = float(pmc_df["tsb"].iloc[-1]) if not pmc_df.empty and "tsb" in pmc_df.columns else 0.0

        st.markdown(
            headline_card(
                f"Comrades Marathon · {COMRADES_DATE.strftime('%d %b %Y')}",
                f"{full_weeks} full weeks to race day",
                f"<b>{comrades_days} days</b> remaining · <b>{comrades_logged_km:.1f} / 1,400 km</b> pre-race target logged ({c_pct:.1f}%).",
            ),
            unsafe_allow_html=True,
        )

        st.markdown(progress_bar("1,400 km Pre-Race Target Progress (Dec 28, 2026 – Jun 12, 2027)", f"{comrades_logged_km:.1f} / 1,400 km ({c_pct:.1f}%)", c_pct), unsafe_allow_html=True)

        mp = ctx.get("macro_pace", {})
        if mp:
            m1, m2, m3, m4 = st.columns(4)
            pd_delta = float(mp.get("past_delta_km", 0.0))
            delta_str = f"{pd_delta:+.1f} km" if mp.get("past_target_km", 0.0) > 0 else "Week 1"
            delta_sub = f"Past wks: {mp.get('past_logged_km', 0.0):.0f}/{mp.get('past_target_km', 0.0):.0f} km" if mp.get("past_target_km", 0.0) > 0 else "No past wks yet"
            m1.markdown(kpi_card("Macro Pace", delta_str, f"{mp.get('status_label', 'On Track')} · {delta_sub}", mp.get("pill_cls", "pill-green")), unsafe_allow_html=True)
            sp_val = float(mp.get("spillover_km", 0.0))
            sp_sub = "Off during Taper/Exams" if mp.get("is_taper_or_exam") else ("Capped at +5%/wk" if sp_val > 0 else "No past deficit")
            m2.markdown(kpi_card("This Wk Spillover", f"+{sp_val:.1f} km" if sp_val > 0 else "0.0 km", sp_sub, "pill-amber" if sp_val > 0 else "pill-cyan"), unsafe_allow_html=True)
            m3.markdown(kpi_card("Req. Avg / Build Wk", f"{mp.get('req_avg_build_km', 0.0):.1f} km", f"Over {mp.get('remaining_build_weeks', 0)} build wks", "pill-indigo"), unsafe_allow_html=True)
            real_tot = float(mp.get("realistic_total_km", COMRADES_GOAL_KM))
            real_sub = "Full 1,400 km reachable" if real_tot >= COMRADES_GOAL_KM - 1 else "With +5%/wk safety cap"
            m4.markdown(kpi_card("Realistic Total", f"{real_tot:,.0f} km", real_sub, "pill-green" if real_tot >= COMRADES_GOAL_KM - 1 else "pill-pink"), unsafe_allow_html=True)

        # Supporting Tiles
        t1, t2, t3, t4 = st.columns(4)
        t1.markdown(kpi_card("Fitness (CTL)", f"{ctl_now:.1f}", "42-day build", "pill-cyan"), unsafe_allow_html=True)
        t2.markdown(kpi_card("Fatigue (ATL)", f"{atl_now:.1f}", "7-day load", "pill-purple" if False else "pill-indigo"), unsafe_allow_html=True)
        tsb_pill = "pill-green" if tsb_now >= -10 else ("pill-amber" if tsb_now >= -25 else "pill-pink")
        tsb_lbl = "Fresh" if tsb_now > 5 else ("Optimal" if tsb_now >= -20 else "Overreached")
        t3.markdown(kpi_card("Form (TSB)", f"{tsb_now:+.1f}", tsb_lbl, tsb_pill), unsafe_allow_html=True)
        guardrail_txt = f"{easy_pct:.0f}% / {quality_pct:.0f}%" if comrades_logged_km > 0 else "80% / 20%"
        t4.markdown(kpi_card("Easy / Quality", guardrail_txt, "Zero-junk guardrail", "pill-pink"), unsafe_allow_html=True)

        # Main Chart: Fitness, Fatigue & Form (PMC)
        if not pmc_df.empty and {"Date_dt", "ctl", "atl", "tsb"}.issubset(pmc_df.columns):
            fig_pmc = go.Figure()
            fig_pmc.add_trace(go.Scatter(x=pmc_df["Date_dt"], y=pmc_df["ctl"], name="Fitness (CTL)", mode="lines", line=dict(color=IV_CYAN, width=3)))
            fig_pmc.add_trace(go.Scatter(x=pmc_df["Date_dt"], y=pmc_df["atl"], name="Fatigue (ATL)", mode="lines", line=dict(color=IV_PURPLE, width=2.2)))
            fig_pmc.add_trace(go.Scatter(x=pmc_df["Date_dt"], y=pmc_df["tsb"], name="Form (TSB)", mode="lines", fill="tozeroy", fillcolor="rgba(255,77,125,0.12)", line=dict(color=IV_PINK, width=2, dash="dot")))
            fig_pmc.add_hline(y=0, line_color="rgba(158,158,184,0.3)", line_width=1)
            fig_pmc.update_layout(title=f"Fitness, Fatigue & Form · {pmc_source}", xaxis_title="", yaxis_title="Load")
            st.plotly_chart(style_plotly(fig_pmc, 320, legend_top=True), use_container_width=True)

        # Long-Run Build & Taper Curve (Peak Before Master's Exams)
        if not c_weekly_df.empty and "Week_dt" in c_weekly_df.columns:
            lr_x, lr_y, lr_phase = pd.to_datetime(c_weekly_df["Week_dt"]), c_weekly_df["Long Run Target (km)"], c_weekly_df.get("Phase", "")
        else:
            lr_x = pd.to_datetime(["2026-12-28","2027-01-04","2027-01-11","2027-01-18","2027-01-25","2027-02-01","2027-02-08","2027-02-15","2027-02-22","2027-03-01","2027-03-08","2027-03-15","2027-03-22","2027-03-29","2027-04-05","2027-04-12","2027-04-19","2027-04-26","2027-05-03","2027-05-10","2027-05-17","2027-05-24","2027-05-31","2027-06-07"])
            lr_y = [10,12,14,12,16,18,21,24,26,18,28,32,34,22,36,42,46,24,52,56,24,16,8,89]
            lr_phase = ["Project 50"]*7 + ["Build"]*8 + ["Peak"]*5 + ["Taper & Exams"]*4

        fig_run = go.Figure()
        fig_run.add_trace(go.Scatter(x=lr_x, y=lr_y, mode="lines+markers", name="Long Run / Race", line=dict(color=IV_CYAN, width=3), marker=dict(size=7, color=IV_CYAN), fill="tozeroy", fillcolor="rgba(34,211,238,0.12)", text=lr_phase, hovertemplate="<b>%{x|%b %d, %Y}</b><br>%{y} km · %{text}<extra></extra>"))
        fig_run.add_shape(type="rect", x0=EXAMS_START.isoformat(), x1=EXAMS_END.isoformat(), y0=0, y1=1, xref="x", yref="paper", fillcolor="rgba(165,152,255,0.22)", line_width=0, layer="below")
        fig_run.add_annotation(x=EXAMS_START.isoformat(), y=1.0, xref="x", yref="paper", text="Master's Exams", showarrow=False, xanchor="left", yanchor="top", font=dict(color=IV_PURPLE, size=12), yshift=-6)
        fig_run.add_shape(type="line", x0=today.isoformat(), x1=today.isoformat(), y0=0, y1=1, xref="x", yref="paper", line=dict(color=IV_PINK, width=2, dash="dash"))
        fig_run.add_annotation(x=today.isoformat(), y=1.0, xref="x", yref="paper", text="Today", showarrow=False, xanchor="left", yanchor="top", font=dict(color=IV_PINK, size=12), xshift=5, yshift=-6)
        fig_run.update_layout(title="Long-Run Build & Taper Curve (Peak Before Master's Exams)", xaxis_title="", yaxis_title="Distance (km)", showlegend=False)
        st.plotly_chart(style_plotly(fig_run, 300, legend_top=False), use_container_width=True)

        # Collapsible Secondary Details: Shoes, All-Training Mix, 24-Week Table & Full Notion Log
        with st.expander("👟 Shoe Rotation & Training Mix", expanded=False):
            sx1, sx2 = st.columns(2)
            with sx1:
                if not c_runs_df.empty and "Shoe Pair" in c_runs_df.columns and c_runs_df["Shoe Pair"].notna().any():
                    shoe_df = c_runs_df.dropna(subset=["Shoe Pair"]).groupby("Shoe Pair", as_index=False)["Effective km"].sum().sort_values("Effective km", ascending=True)
                    fig_sh = go.Figure()
                    fig_sh.add_trace(go.Bar(y=shoe_df["Shoe Pair"], x=shoe_df["Effective km"], orientation="h", marker=dict(color=IV_PURPLE)))
                    fig_sh.add_vline(x=SHOE_RETIRE_KM, line_dash="dash", line_color=IV_PINK)
                    fig_sh.update_layout(title=f"Shoe Pair Mileage (Retire ~{int(SHOE_RETIRE_KM)} km)", xaxis_title="", yaxis_title="", showlegend=False)
                    st.plotly_chart(style_plotly(fig_sh, 260, legend_top=False), use_container_width=True)
                else:
                    st.info(f"Pick a **Shoe Pair** in Notion to track mileage toward ~{int(SHOE_RETIRE_KM)} km.")
            with sx2:
                if iv_connected and not iv_activities_df.empty and "type" in iv_activities_df.columns:
                    mix = iv_activities_df.groupby("type", as_index=False)["duration_min"].sum()
                    mix.columns = ["Activity", "Minutes"]
                    fig_mix = px.pie(mix, names="Activity", values="Minutes", hole=0.55, title="All Training Mix (Intervals.icu)", color_discrete_sequence=[IV_CYAN, IV_PURPLE, IV_PINK, "#34d399", "#fbbf24"])
                    st.plotly_chart(style_plotly(fig_mix, 260, legend_top=False), use_container_width=True)
                elif not c_runs_df.empty and "Workout Type" in c_runs_df.columns:
                    done_rows = c_runs_df[(c_runs_df.get("Done", False) == True) | (c_runs_df.get("Effective km", 0).fillna(0) > 0)]
                    if not done_rows.empty:
                        mix = done_rows.groupby("Workout Type", as_index=False).size()
                        mix.columns = ["Workout Type", "Sessions"]
                        fig_mix = px.pie(mix, names="Workout Type", values="Sessions", hole=0.55, title="Completed Training Mix (Notion)", color_discrete_sequence=[IV_CYAN, IV_PURPLE, IV_PINK, "#34d399", "#fbbf24"])
                        st.plotly_chart(style_plotly(fig_mix, 260, legend_top=False), use_container_width=True)
                    elif iv_connected:
                        st.info("Intervals.icu is connected, but Strava blocks forwarding Strava-imported activities via API. Log workouts in Notion (or connect a watch app directly to Intervals.icu) to see your mix here.")
                elif iv_connected:
                    st.info("Intervals.icu is connected, but Strava blocks forwarding Strava-imported activities via API. Connect a watch app directly to Intervals.icu or log workouts in Notion.")
                else:
                    st.info("Add **INTERVALS_ATHLETE_ID** and **INTERVALS_API_KEY** in Secrets to sync Intervals.icu.")

        if not c_weekly_df.empty:
            with st.expander("📅 All 24 Weekly Mileage Targets (Sum = 1,400 km Pre-Race)", expanded=False):
                w_cols = [c for c in ["Week", "Month", "Phase", "Target km", "Actual km", "Long Run Target (km)", "Key Focus"] if c in c_weekly_df.columns]
                st.dataframe(c_weekly_df[w_cols], use_container_width=True, hide_index=True)

        if not c_runs_df.empty:
            with st.expander("📋 Full Notion Daily Run Log (Auto vs. Override)", expanded=False):
                show_cols = [c for c in ["Date", "Session", "Week", "Workout Type", "Planned km", "Actual km", "Auto km (Strava)", "Distance Source", "Done", "Time", "Pace (/km)", "Avg HR (bpm)", "Steps", "Sleep (hrs)", "Sleep Score", "Shoe Pair", "Purpose / Notes"] if c in c_runs_df.columns]
                st.dataframe(c_runs_df[show_cols], use_container_width=True, hide_index=True)