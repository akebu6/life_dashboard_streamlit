from datetime import date, datetime

import pandas as pd
import streamlit as st

from config import COMRADES_DATE, COMRADES_GOAL_KM, EXAMS_START, P50_END, P50_START, SAVINGS_ACCOUNT_KEYWORDS
from metrics import build_pace_table, compute_streaks, get_checkbox_cols, reset_progress, to_num
from notion_client import get_notion_token, safe_load
from styles import inject_styles
from views import comrades, finances, overview, project50, resets

st.set_page_config(
    page_title="2027 Life Dashboard",
    page_icon="🌱",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_styles()

# ---------------- Sidebar ----------------
today = date.today()
comrades_days = max((COMRADES_DATE - today).days, 0)
exams_days = max((EXAMS_START - today).days, 0)
p50_left = max((P50_END - today).days, 0)
p50_day_num = min(max((today - P50_START).days + 1, 1), 50)

with st.sidebar:
    st.markdown("### 🌱 2027 Life Dashboard")
    st.caption("Live-synced from Notion · auto-refreshes every 2 min")
    if st.button("🔄 Refresh from Notion", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    st.markdown("#### ⚡ What-If Simulator")
    extra_monthly = st.slider(
        "Adjust monthly savings (K)",
        min_value=-2000,
        max_value=5000,
        value=0,
        step=250,
        help="Model how saving more or less per month shifts your K100,000 target date.",
    )

    st.markdown("#### ⏳ Countdowns")
    st.markdown(f'<div class="cd-card"><div class="cd-label">Comrades Marathon · Jun 13</div><div class="cd-days">{comrades_days} days</div></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="cd-card indigo"><div class="cd-label">Master’s Final Exams · May 25</div><div class="cd-days">{exams_days} days</div></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="cd-card amber"><div class="cd-label">Project 50 · Day {p50_day_num} of 50</div><div class="cd-days">{p50_left} days left</div></div>', unsafe_allow_html=True)
    st.caption(f"Synced: {datetime.now().strftime('%H:%M')} · {today.strftime('%a, %b %d, %Y')}")


token = get_notion_token()
if not token:
    st.error("Missing `NOTION_TOKEN`.")
    st.markdown(
        """
        Add your Notion **Internal Integration Secret** to:
        - **Streamlit Community Cloud:** App Settings → **Secrets** → `NOTION_TOKEN = "ntn_..."`
        - **Local laptop:** `.streamlit/secrets.toml` → `NOTION_TOKEN = "ntn_..."`
        """
    )
    st.stop()


# ---------------- Load Live Notion Data ----------------
goals_df = safe_load("savings_goals", token)
monthly_df = safe_load("monthly_tracker", token)
accounts_df = safe_load("accounts", token)
tbills_df = safe_load("tbills", token)
inv_df = safe_load("investments", token)
tx_df = safe_load("transactions", token)
p50_df = safe_load("project_50", token)
w_resets_df = safe_load("weekly_resets", token)
m_resets_df = safe_load("monthly_resets", token)
q_resets_df = safe_load("quarterly_resets", token)
c_weekly_df = safe_load("comrades_weekly", token)
c_runs_df = safe_load("comrades_runs", token)

# ---------------- Derive Finance Metrics ----------------
total_saved, total_target = 0.0, 100000.0
if not goals_df.empty:
    for col in ("Target (K)", "Total Saved (K)", "Total Used (K)"):
        goals_df[col] = to_num(goals_df.get(col, pd.Series(dtype=float)))
    total_saved = float(goals_df["Total Saved (K)"].sum())
    total_target = float(goals_df["Target (K)"].sum()) or 100000.0

k100_note = ""
if not accounts_df.empty and "Current Balance (K)" in accounts_df.columns:
    accounts_df["Current Balance (K)"] = to_num(accounts_df["Current Balance (K)"])
    name_col = "Account" if "Account" in accounts_df.columns else accounts_df.columns[0]
    is_sav = accounts_df[name_col].fillna("").str.lower().apply(lambda x: any(k in x for k in SAVINGS_ACCOUNT_KEYWORDS))
    acct_saved = float(accounts_df.loc[is_sav, "Current Balance (K)"].sum())
    if acct_saved > 0:
        total_saved = max(total_saved, acct_saved)
        k100_note = " (incl. K100 min held)"

remaining = max(total_target - total_saved, 0.0)
pct_done = min((total_saved / total_target * 100.0) if total_target else 0.0, 100.0)
pace_df = build_pace_table(goals_df, today)

proj_df = pd.DataFrame()
if not monthly_df.empty:
    for col in ["Expenses (K)", "Savings Goals (K)", "Treasury Bills (K)", "Emergency Fund (K)", "NAPSA (K)"]:
        if col in monthly_df.columns:
            monthly_df[col] = to_num(monthly_df[col])
    if "Month Start" in monthly_df.columns:
        monthly_df = monthly_df.sort_values("Month Start").reset_index(drop=True)
    monthly_df["Investments (K)"] = monthly_df.get("Treasury Bills (K)", 0) + monthly_df.get("Emergency Fund (K)", 0) + monthly_df.get("NAPSA (K)", 0)
    monthly_df["Savings Rate %"] = (
        (monthly_df.get("Savings Goals (K)", 0) + monthly_df["Investments (K)"])
        / (monthly_df.get("Expenses (K)", 0) + monthly_df.get("Savings Goals (K)", 0) + monthly_df["Investments (K)"]).replace(0, pd.NA)
        * 100.0
    ).fillna(0.0)
    future_mask = pd.to_datetime(monthly_df["Month Start"], errors="coerce").dt.date > today if "Month Start" in monthly_df.columns else pd.Series([True] * len(monthly_df))
    fut = monthly_df[future_mask].copy()
    if not fut.empty:
        planned_add = fut["Savings Goals (K)"].where(fut["Savings Goals (K)"] > 0, 6900.0)
        proj_df = fut[["Month"]].copy()
        proj_df["Monthly Planned (K)"] = planned_add.values
        proj_df["Baseline Projected (K)"] = total_saved + proj_df["Monthly Planned (K)"].cumsum()
        proj_df["Simulated Projected (K)"] = total_saved + (proj_df["Monthly Planned (K)"] + extra_monthly).clip(lower=0).cumsum()

# ---------------- Derive Project 50 Metrics ----------------
p50_chk_cols = get_checkbox_cols(p50_df) if not p50_df.empty else []
p50_started = pd.DataFrame()
p50_avg, p50_cur_streak, p50_best_streak = 0.0, 0, 0
p50_top_habit, p50_low_habit = ("—", 0.0), ("—", 0.0)
if not p50_df.empty:
    p50_df["Completion %"] = p50_df[p50_chk_cols].mean(axis=1) * 100.0 if p50_chk_cols else (to_num(p50_df["Progress"]) * 100.0 if "Progress" in p50_df.columns else 0.0)
    sort_col = "Date" if "Date" in p50_df.columns else ("Day" if "Day" in p50_df.columns else p50_df.columns[0])
    p50_df = p50_df.sort_values(sort_col).reset_index(drop=True)
    p50_started = p50_df[p50_df["Completion %"] > 0].copy()
    if not p50_started.empty:
        p50_avg = float(p50_started["Completion %"].mean())
        streak_src = p50_df[pd.to_datetime(p50_df["Date"], errors="coerce").dt.date <= today] if "Date" in p50_df.columns else p50_started
        if streak_src.empty:
            streak_src = p50_started
        p50_cur_streak, p50_best_streak = compute_streaks((streak_src["Completion %"] > 0).tolist())
        if p50_chk_cols:
            rates = p50_started[p50_chk_cols].mean().mul(100.0).sort_values(ascending=False)
            p50_top_habit = (rates.index[0], float(rates.iloc[0]))
            p50_low_habit = (rates.index[-1], float(rates.iloc[-1]))

# ---------------- Derive Resets Metrics ----------------
w_done, w_tot = reset_progress(w_resets_df)
m_done, m_tot = reset_progress(m_resets_df)
q_done, q_tot = reset_progress(q_resets_df)
resets_done, resets_tot = w_done + m_done + q_done, w_tot + m_tot + q_tot
resets_pct = (resets_done / resets_tot * 100.0) if resets_tot else 0.0

# ---------------- Derive Comrades Mileage & Recovery ----------------
comrades_logged_km, week_logged_km, week_target_km = 0.0, 0.0, 32.0
month_logged_km, month_target_km = 0.0, (18.0 if today.month == 12 else 172.0)
easy_pct, quality_pct, today_planned_km = 0.0, 0.0, 0.0
today_session_html = "Connect the Comrades Tracker page in Notion to see today's run."
latest_recovery: dict = {}

if not c_runs_df.empty:
    for rcol in ["Actual km", "Planned km", "Sleep (hrs)", "Sleep Score", "Soreness (1-5)", "Energy (1-5)"]:
        if rcol in c_runs_df.columns:
            c_runs_df[rcol] = pd.to_numeric(c_runs_df[rcol], errors="coerce")
    comrades_logged_km = float(c_runs_df["Actual km"].fillna(0).sum()) if "Actual km" in c_runs_df.columns else 0.0
    if "Date" in c_runs_df.columns:
        c_runs_df["Date_dt"] = pd.to_datetime(c_runs_df["Date"], errors="coerce").dt.date
        c_runs_df = c_runs_df.sort_values("Date_dt").reset_index(drop=True)
        t_row = c_runs_df[c_runs_df["Date_dt"] == today]
        if not t_row.empty:
            r0 = t_row.iloc[0]
            today_planned_km = float(r0.get("Planned km") or 0.0)
            km_txt = f"{today_planned_km:.0f} km" if today_planned_km > 0 else "0 km (Recovery/Strength)"
            rpe_txt = f" · {r0.get('Effort / RPE')}" if r0.get("Effort / RPE") else ""
            note_txt = f" — {r0.get('Purpose / Notes')}" if r0.get("Purpose / Notes") else ""
            today_session_html = f"<b>{r0.get('Session', 'Today')}</b> ({km_txt}{rpe_txt}){note_txt}"
        else:
            upcoming = c_runs_df[c_runs_df["Date_dt"] > today]
            if not upcoming.empty:
                r0 = upcoming.iloc[0]
                today_planned_km = float(r0.get("Planned km") or 0.0)
                today_session_html = f"Next: <b>{r0.get('Session', '')}</b> on {r0['Date_dt'].strftime('%a, %b %d')}"
        m_mask = c_runs_df["Date_dt"].apply(lambda d: (d.year, d.month) == (today.year, today.month) if pd.notna(d) else False)
        month_logged_km = float(c_runs_df.loc[m_mask, "Actual km"].fillna(0).sum()) if "Actual km" in c_runs_df.columns else 0.0
    if "Workout Type" in c_runs_df.columns and "Actual km" in c_runs_df.columns and comrades_logged_km > 0:
        easy_km = float(c_runs_df.loc[c_runs_df["Workout Type"].isin({"Easy Aerobic", "Recovery Flush", "Long Run"}), "Actual km"].fillna(0).sum())
        easy_pct = (easy_km / comrades_logged_km) * 100.0
        quality_pct = max(100.0 - easy_pct, 0.0)
    rec_cols = [c for c in ["Sleep (hrs)", "Sleep Score", "Soreness (1-5)", "Energy (1-5)"] if c in c_runs_df.columns]
    if rec_cols:
        rec_rows = c_runs_df.dropna(subset=rec_cols, how="all")
        if not rec_rows.empty:
            lr = rec_rows.iloc[-1]
            latest_recovery = {
                "sleep_hrs": lr.get("Sleep (hrs)"),
                "sleep_score": lr.get("Sleep Score"),
                "energy": lr.get("Energy (1-5)"),
                "soreness": lr.get("Soreness (1-5)"),
            }

if not c_weekly_df.empty:
    c_weekly_df["Target km"] = to_num(c_weekly_df.get("Target km", pd.Series(dtype=float)))
    c_weekly_df["Long Run Target (km)"] = to_num(c_weekly_df.get("Long Run Target (km)", pd.Series(dtype=float)))
    if "Week Start" in c_weekly_df.columns:
        c_weekly_df["Week_dt"] = pd.to_datetime(c_weekly_df["Week Start"], errors="coerce").dt.date
        c_weekly_df = c_weekly_df.sort_values("Week_dt").reset_index(drop=True)
        cw = c_weekly_df[c_weekly_df["Week_dt"] <= today]
        if not cw.empty:
            cur_w = cw.iloc[-1]
            week_target_km = float(cur_w["Target km"]) or 32.0
            w_code = str(cur_w["Week"]).split(" ")[0]
            if not c_runs_df.empty and "Week" in c_runs_df.columns and "Actual km" in c_runs_df.columns:
                week_logged_km = float(c_runs_df.loc[c_runs_df["Week"] == w_code, "Actual km"].fillna(0).sum())
        if "Month" in c_weekly_df.columns:
            mt = float(c_weekly_df.loc[c_weekly_df["Month"] == today.strftime("%b %Y"), "Target km"].sum())
            if mt > 0:
                month_target_km = mt
        if not c_runs_df.empty and "Week" in c_runs_df.columns and "Actual km" in c_runs_df.columns:
            w_actual_map = c_runs_df.groupby("Week")["Actual km"].sum().to_dict()
            c_weekly_df["Actual km"] = c_weekly_df["Week"].apply(lambda x: float(w_actual_map.get(str(x).split(" ")[0], 0.0)))
        else:
            c_weekly_df["Actual km"] = to_num(c_weekly_df.get("Logged km", pd.Series(dtype=float)))

# ---------------- Shared Context & Render ----------------
ctx = {
    "today": today,
    "comrades_days": comrades_days,
    "extra_monthly": extra_monthly,
    "goals_df": goals_df,
    "monthly_df": monthly_df,
    "accounts_df": accounts_df,
    "tbills_df": tbills_df,
    "inv_df": inv_df,
    "tx_df": tx_df,
    "total_saved": total_saved,
    "total_target": total_target,
    "remaining": remaining,
    "pct_done": pct_done,
    "k100_note": k100_note,
    "pace_df": pace_df,
    "proj_df": proj_df,
    "p50_df": p50_df,
    "p50_started": p50_started,
    "p50_chk_cols": p50_chk_cols,
    "p50_avg": p50_avg,
    "p50_cur_streak": p50_cur_streak,
    "p50_best_streak": p50_best_streak,
    "p50_top_habit": p50_top_habit,
    "p50_low_habit": p50_low_habit,
    "p50_day_num": p50_day_num,
    "w_resets_df": w_resets_df,
    "m_resets_df": m_resets_df,
    "q_resets_df": q_resets_df,
    "w_done": w_done,
    "w_tot": w_tot,
    "m_done": m_done,
    "m_tot": m_tot,
    "q_done": q_done,
    "q_tot": q_tot,
    "resets_done": resets_done,
    "resets_tot": resets_tot,
    "resets_pct": resets_pct,
    "c_weekly_df": c_weekly_df,
    "c_runs_df": c_runs_df,
    "comrades_logged_km": comrades_logged_km,
    "week_logged_km": week_logged_km,
    "week_target_km": week_target_km,
    "month_logged_km": month_logged_km,
    "month_target_km": month_target_km,
    "easy_pct": easy_pct,
    "quality_pct": quality_pct,
    "today_session_html": today_session_html,
    "today_planned_km": today_planned_km,
    "latest_recovery": latest_recovery,
}

st.markdown(
    f"""
    <div class="hero-card">
        <div>
            <div class="hero-title">Good to see you — 2027 Command Center</div>
            <div class="hero-sub">Live projections, habit momentum, readiness-adjusted running & race prep synced from Notion</div>
        </div>
        <div class="hero-badge">● Live Notion Sync · {pct_done:.1f}% to K100k</div>
    </div>
    """,
    unsafe_allow_html=True,
)

tab_ov, tab_fin, tab_p50, tab_resets, tab_comrades = st.tabs(
    ["📊 Overview", "💰 Finances & Goals", "👟 Project 50", "🧺 Resets", "🏃 Comrades 2027"]
)

with tab_ov:
    overview.render(ctx)
with tab_fin:
    finances.render(ctx)
with tab_p50:
    project50.render(ctx)
with tab_resets:
    resets.render(ctx)
with tab_comrades:
    comrades.render(ctx)
