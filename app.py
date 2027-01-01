from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st

from config import COMRADES_DATE, COMRADES_GOAL_KM, EXAMS_START, P50_END, P50_START, SAVINGS_ACCOUNT_KEYWORDS
from intervals_client import load_intervals_safe
from metrics import build_pace_table, compute_macro_pace, compute_streaks, compute_training_load_pmc, get_checkbox_cols, reset_progress, to_num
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
    st.caption("Live-synced from Notion & Intervals.icu")
    if st.button("🔄 Refresh Data", use_container_width=True):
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


# ---------------- Load Live Data ----------------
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
iv_wellness_df, iv_activities_df, iv_connected, iv_meta = load_intervals_safe(days=180)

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

# ---------------- Auto-merge Strava/Intervals.icu Runs with Notion ----------------
iv_runs_df = pd.DataFrame()
iv_run_km_by_date: dict = {}
if iv_connected and not iv_activities_df.empty and "is_run" in iv_activities_df.columns:
    iv_runs_df = iv_activities_df[iv_activities_df["is_run"]].copy()
    if not iv_runs_df.empty and "Date_dt" in iv_runs_df.columns:
        iv_run_km_by_date = iv_runs_df.groupby("Date_dt")["distance_km"].sum().to_dict()

comrades_logged_km, week_logged_km, week_target_km = 0.0, 0.0, 32.0
month_logged_km, month_target_km = 0.0, (18.0 if today.month == 12 else 172.0)
easy_pct, quality_pct, today_planned_km = 0.0, 0.0, 0.0
today_done, today_actual_km = False, 0.0
tomorrow_session_html = ""
tomorrow_planned_km = 0.0
today_session_html = "Connect the Comrades Tracker page in Notion to see today's run."
latest_recovery: dict = {}
effective_km_by_date: dict = {}

if not c_runs_df.empty:
    for rcol in ["Actual km", "Planned km", "Sleep (hrs)", "Sleep Score", "Soreness (1-5)", "Energy (1-5)", "Steps", "Avg HR (bpm)"]:
        if rcol in c_runs_df.columns:
            c_runs_df[rcol] = pd.to_numeric(c_runs_df[rcol], errors="coerce")
    if "Date" in c_runs_df.columns:
        c_runs_df["Date_dt"] = pd.to_datetime(c_runs_df["Date"], errors="coerce").dt.date
        c_runs_df = c_runs_df.sort_values("Date_dt").reset_index(drop=True)

        # Effective km: Notion Actual km overrides auto-sync when manually entered; otherwise auto-fill from Strava/Intervals.icu
        auto_kms, eff_kms, km_sources = [], [], []
        for _, row in c_runs_df.iterrows():
            d = row.get("Date_dt")
            n_val = row.get("Actual km")
            n_km = float(n_val) if pd.notna(n_val) and float(n_val) > 0 else 0.0
            a_km = float(iv_run_km_by_date.get(d, 0.0)) if pd.notna(d) else 0.0
            auto_kms.append(round(a_km, 2))
            if n_km > 0:
                eff_kms.append(round(n_km, 2))
                km_sources.append("Notion")
            elif a_km > 0:
                eff_kms.append(round(a_km, 2))
                km_sources.append("Strava → Intervals.icu")
            else:
                eff_kms.append(0.0)
                km_sources.append("—")
        c_runs_df["Auto km (Strava)"] = auto_kms
        c_runs_df["Effective km"] = eff_kms
        c_runs_df["Distance Source"] = km_sources
        effective_km_by_date = c_runs_df.groupby("Date_dt")["Effective km"].sum().to_dict()

    # Pre-race window starts Dec 28, 2026
    pre_race_start = date(2026, 12, 28)
    for d, a_km in iv_run_km_by_date.items():
        if pd.notna(d) and d not in effective_km_by_date:
            effective_km_by_date[d] = round(float(a_km), 2)

    comrades_logged_km = sum(v for d, v in effective_km_by_date.items() if pd.notna(d) and d >= pre_race_start)
    cur_week_start = today - timedelta(days=today.weekday())
    cur_week_end = cur_week_start + timedelta(days=6)
    week_logged_km = sum(v for d, v in effective_km_by_date.items() if pd.notna(d) and cur_week_start <= d <= cur_week_end)
    month_logged_km = sum(v for d, v in effective_km_by_date.items() if pd.notna(d) and (d.year, d.month) == (today.year, today.month))

    if "Date_dt" in c_runs_df.columns:
        t_row = c_runs_df[c_runs_df["Date_dt"] == today]
        upcoming = c_runs_df[c_runs_df["Date_dt"] > today]
        if not upcoming.empty:
            u0 = upcoming.iloc[0]
            u_km = float(u0.get("Planned km") or 0.0)
            tomorrow_planned_km = u_km
            u_km_txt = f"{u_km:.0f} km" if u_km > 0 else "0 km (Rest/Strength)"
            tomorrow_session_html = f"<b>{u0.get('Session', '')}</b> on {u0['Date_dt'].strftime('%a, %b %d')} ({u_km_txt})"
        auto_today = float(iv_run_km_by_date.get(today, 0.0))
        if not t_row.empty:
            r0 = t_row.iloc[0]
            today_planned_km = float(r0.get("Planned km") or 0.0)
            today_actual_km = float(r0.get("Effective km") or 0.0)
            today_done = bool(r0.get("Done", False)) or today_actual_km > 0
            if today_done:
                src_note = " (auto-synced from Strava)" if r0.get("Distance Source") == "Strava → Intervals.icu" else ""
                done_txt = f"{today_actual_km:.1f} km logged{src_note}" if today_actual_km > 0 else "Marked Done"
                today_session_html = f"✅ <b>{r0.get('Session', 'Today')}</b> — <b>{done_txt}</b>! Rest up & hydrate."
            else:
                km_txt = f"{today_planned_km:.0f} km" if today_planned_km > 0 else "0 km (Recovery/Strength)"
                rpe_txt = f" · {r0.get('Effort / RPE')}" if r0.get("Effort / RPE") else ""
                note_txt = f" — {r0.get('Purpose / Notes')}" if r0.get("Purpose / Notes") else ""
                today_session_html = f"<b>{r0.get('Session', 'Today')}</b> ({km_txt}{rpe_txt}){note_txt}"
        elif auto_today > 0:
            today_done = True
            today_actual_km = auto_today
            today_session_html = f"✅ <b>{auto_today:.1f} km run</b> auto-synced from Strava today!"
        elif not upcoming.empty:
            r0 = upcoming.iloc[0]
            today_planned_km = float(r0.get("Planned km") or 0.0)
            today_session_html = f"Next: <b>{r0.get('Session', '')}</b> on {r0['Date_dt'].strftime('%a, %b %d')}"

    if "Workout Type" in c_runs_df.columns and "Effective km" in c_runs_df.columns and comrades_logged_km > 0:
        eff_sum = float(c_runs_df["Effective km"].fillna(0).sum())
        if eff_sum > 0:
            easy_km = float(c_runs_df.loc[c_runs_df["Workout Type"].isin({"Easy Aerobic", "Recovery Flush", "Long Run"}), "Effective km"].fillna(0).sum())
            easy_pct = (easy_km / eff_sum) * 100.0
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
        if "Month" in c_weekly_df.columns:
            mt = float(c_weekly_df.loc[c_weekly_df["Month"] == today.strftime("%b %Y"), "Target km"].sum())
            if mt > 0:
                month_target_km = mt
        w_eff = []
        for _, wrow in c_weekly_df.iterrows():
            ws = wrow.get("Week_dt")
            if pd.notna(ws):
                we = ws + timedelta(days=6)
                w_eff.append(round(sum(v for d, v in effective_km_by_date.items() if pd.notna(d) and ws <= d <= we), 1))
            else:
                w_eff.append(0.0)
        c_weekly_df["Actual km"] = w_eff

# ---------------- Build Unified Last 10 Runs Table ----------------
recent_runs_df = pd.DataFrame()
if not iv_runs_df.empty:
    rr = iv_runs_df.sort_values("Date_dt", ascending=False).head(15).copy()
    recent_runs_df = pd.DataFrame(
        {
            "Date": rr["Date_dt"].apply(lambda d: d.strftime("%a, %d %b") if pd.notna(d) else "—"),
            "Name": rr.get("name", rr.get("type", "Run")).fillna("Run"),
            "Distance": rr["distance_km"].apply(lambda x: f"{x:.1f} km"),
            "Time": rr.get("duration_str", "—"),
            "Pace": rr.get("pace_str", "—"),
            "Heart rate": rr["avg_hr"].apply(lambda h: f"{int(round(h))} bpm" if pd.notna(h) else "—"),
            "Source": "Strava → Intervals.icu",
        }
    )
elif not c_runs_df.empty and "Effective km" in c_runs_df.columns:
    done_n = c_runs_df[(c_runs_df["Effective km"] > 0) | (c_runs_df.get("Done", False) == True)].sort_values("Date_dt", ascending=False).head(10)
    if not done_n.empty:
        def _parse_time_sec(val) -> float:
            if pd.isna(val) or not str(val).strip():
                return 0.0
            s = str(val).strip().lower()
            if ":" in s:
                parts = [p for p in s.split(":") if p.isdigit()]
                if len(parts) == 3:
                    return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
                if len(parts) == 2:
                    return int(parts[0]) * 60 + int(parts[1])
            try:
                return float(s) * 60.0
            except Exception:
                return 0.0

        def _fmt_pace_row(r: pd.Series) -> str:
            p = r.get("Pace (/km)")
            if pd.notna(p) and str(p).strip():
                txt = str(p).strip()
                return txt if "/km" in txt else f"{txt} /km"
            sec = _parse_time_sec(r.get("Time"))
            km = float(r.get("Effective km") or 0.0)
            if sec > 0 and km > 0.1:
                m, sc = divmod(int(round(sec / km)), 60)
                return f"{m}:{sc:02d} /km"
            return "—"

        recent_runs_df = pd.DataFrame(
            {
                "Date": done_n["Date_dt"].apply(lambda d: d.strftime("%a, %d %b") if pd.notna(d) else "—"),
                "Name": done_n.get("Session", "Run"),
                "Distance": done_n["Effective km"].apply(lambda x: f"{x:.1f} km"),
                "Time": done_n["Time"].apply(lambda v: str(v).strip() if pd.notna(v) and str(v).strip() else "—") if "Time" in done_n.columns else "—",
                "Pace": done_n.apply(_fmt_pace_row, axis=1),
                "Heart rate": done_n["Avg HR (bpm)"].apply(lambda h: f"{int(round(h))} bpm" if pd.notna(h) else "—") if "Avg HR (bpm)" in done_n.columns else "—",
                "Source": done_n.get("Distance Source", "Notion"),
            }
        )

# ---------------- Build Unified Sleep & Recovery DataFrame (Intervals.icu first, Notion fills gaps) ----------------
def _latest_valid(df: pd.DataFrame, col: str, positive_only: bool = True):
    if df.empty or col not in df.columns:
        return None
    s = pd.to_numeric(df[col], errors="coerce").dropna()
    if positive_only:
        s = s[s > 0]
    return float(s.iloc[-1]) if not s.empty else None


notion_sleep_df = pd.DataFrame()
if not c_runs_df.empty and "Date_dt" in c_runs_df.columns:
    n_cols = [c for c in ["Date_dt", "Sleep (hrs)", "Sleep Score", "Energy (1-5)", "Soreness (1-5)"] if c in c_runs_df.columns]
    if len(n_cols) > 1:
        notion_sleep_df = (
            c_runs_df[n_cols]
            .rename(columns={"Sleep (hrs)": "sleep_hrs", "Sleep Score": "sleepScore"})
            .drop_duplicates("Date_dt", keep="last")
            .sort_values("Date_dt")
            .reset_index(drop=True)
        )

iv_sleep_df = pd.DataFrame()
if iv_connected and not iv_wellness_df.empty and "Date_dt" in iv_wellness_df.columns:
    s_cols = [c for c in ["Date_dt", "sleep_hrs", "sleepScore", "ctl", "atl", "tsb"] if c in iv_wellness_df.columns]
    iv_sleep_df = iv_wellness_df[s_cols].drop_duplicates("Date_dt", keep="last").sort_values("Date_dt").reset_index(drop=True)

if not iv_sleep_df.empty and not notion_sleep_df.empty:
    sleep_df = (
        iv_sleep_df.set_index("Date_dt")
        .combine_first(notion_sleep_df.set_index("Date_dt"))
        .reset_index()
        .sort_values("Date_dt")
        .reset_index(drop=True)
    )
elif not iv_sleep_df.empty:
    sleep_df = iv_sleep_df.copy()
else:
    sleep_df = notion_sleep_df.copy()

if not sleep_df.empty:
    val_cols = [c for c in ["sleep_hrs", "sleepScore", "Energy (1-5)", "Soreness (1-5)"] if c in sleep_df.columns]
    if val_cols:
        sleep_df = sleep_df.dropna(subset=val_cols, how="all").reset_index(drop=True)

# Pick latest valid positive value per metric independently (Intervals.icu preferred, Notion fills missing)
latest_recovery = {
    "sleep_hrs": _latest_valid(iv_sleep_df, "sleep_hrs") if not iv_sleep_df.empty else None,
    "sleep_score": _latest_valid(iv_sleep_df, "sleepScore") if not iv_sleep_df.empty else None,
    "energy": _latest_valid(notion_sleep_df, "Energy (1-5)") if not notion_sleep_df.empty else None,
    "soreness": _latest_valid(notion_sleep_df, "Soreness (1-5)") if not notion_sleep_df.empty else None,
}
recovery_sources = {
    "sleep_hrs": "Intervals.icu" if latest_recovery["sleep_hrs"] is not None else "—",
    "sleep_score": "Intervals.icu" if latest_recovery["sleep_score"] is not None else "—",
}
if latest_recovery["sleep_hrs"] is None:
    latest_recovery["sleep_hrs"] = _latest_valid(notion_sleep_df, "sleep_hrs")
    if latest_recovery["sleep_hrs"] is not None:
        recovery_sources["sleep_hrs"] = "Notion"
if latest_recovery["sleep_score"] is None:
    latest_recovery["sleep_score"] = _latest_valid(notion_sleep_df, "sleepScore")
    if latest_recovery["sleep_score"] is not None:
        recovery_sources["sleep_score"] = "Notion"

# PMC chart: use Intervals.icu CTL/ATL/TSB only when actually populated; otherwise estimate from Notion
pmc_df = pd.DataFrame()
if iv_connected and not iv_wellness_df.empty and {"Date_dt", "ctl", "atl", "tsb"}.issubset(iv_wellness_df.columns):
    iv_pmc = iv_wellness_df[["Date_dt", "ctl", "atl", "tsb"]].dropna(subset=["ctl"]).copy()
    if not iv_pmc.empty and iv_pmc["ctl"].abs().sum() > 0:
        pmc_df = iv_pmc
        pmc_source = "Intervals.icu (live)"
if pmc_df.empty:
    pmc_df = compute_training_load_pmc(c_runs_df, today)
    pmc_source = "Estimated from Notion logs"

# Daily training load df for Sleep & Recovery context
daily_load_df = pd.DataFrame()
if iv_connected and not iv_activities_df.empty and {"Date_dt", "load"}.issubset(iv_activities_df.columns) and iv_activities_df["load"].sum() > 0:
    daily_load_df = iv_activities_df.groupby("Date_dt", as_index=False)["load"].sum().sort_values("Date_dt")
elif not c_runs_df.empty and {"Date_dt", "Effective km"}.issubset(c_runs_df.columns):
    tmp = c_runs_df.groupby("Date_dt", as_index=False)["Effective km"].sum()
    tmp["load"] = tmp["Effective km"] * 6.5
    daily_load_df = tmp[tmp["load"] > 0][["Date_dt", "load"]].sort_values("Date_dt")

# ---------------- Derive Steps Metrics (Per-date merge: Intervals.icu preferred, Notion fills gaps) ----------------
iv_st = pd.DataFrame(columns=["Date_dt", "steps"])
if iv_connected and not iv_wellness_df.empty and "steps" in iv_wellness_df.columns:
    tmp_iv = iv_wellness_df[["Date_dt", "steps"]].dropna(subset=["Date_dt", "steps"]).copy()
    tmp_iv = tmp_iv[tmp_iv["steps"] > 0]
    if not tmp_iv.empty:
        iv_st = tmp_iv.groupby("Date_dt", as_index=False)["steps"].sum()

n_st = pd.DataFrame(columns=["Date_dt", "steps"])
if not c_runs_df.empty and {"Date_dt", "Steps"}.issubset(c_runs_df.columns):
    tmp_n = c_runs_df[["Date_dt", "Steps"]].rename(columns={"Steps": "steps"}).dropna(subset=["Date_dt", "steps"]).copy()
    tmp_n = tmp_n[tmp_n["steps"] > 0]
    if not tmp_n.empty:
        n_st = tmp_n.groupby("Date_dt", as_index=False)["steps"].sum()

if not iv_st.empty and not n_st.empty:
    steps_df = (
        iv_st.set_index("Date_dt")
        .combine_first(n_st.set_index("Date_dt"))
        .reset_index()
        .sort_values("Date_dt")
        .reset_index(drop=True)
    )
    steps_source = "Intervals.icu + Notion fallback"
elif not iv_st.empty:
    steps_df = iv_st.sort_values("Date_dt").reset_index(drop=True)
    steps_source = "Intervals.icu (live)"
elif not n_st.empty:
    steps_df = n_st.sort_values("Date_dt").reset_index(drop=True)
    steps_source = "Notion Daily Run Log"
else:
    steps_df = pd.DataFrame(columns=["Date_dt", "steps"])
    steps_source = "Not yet synced"

steps_today, steps_week, steps_overall, steps_avg = 0, 0, 0, 0
if not steps_df.empty:
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)
    steps_today = int(steps_df.loc[steps_df["Date_dt"] == today, "steps"].sum())
    steps_week = int(steps_df.loc[(steps_df["Date_dt"] >= week_start) & (steps_df["Date_dt"] <= week_end), "steps"].sum())
    steps_overall = int(steps_df["steps"].sum())
    steps_avg = int(round(steps_df["steps"].mean()))

# ---------------- Macro-Pace & Safe +5%/wk Multi-Week Spillover ----------------
macro_pace = compute_macro_pace(c_weekly_df, today, comrades_logged_km, goal_km=COMRADES_GOAL_KM)
base_week_target_km = week_target_km
if macro_pace.get("spillover_km", 0.0) > 0:
    week_target_km = float(macro_pace["effective_cur_target_km"])

# ---------------- Smart Coach Context (Always targets Today's run OR Next scheduled run!) ----------------
coach_day = today
coach_planned_km = today_planned_km
coach_is_long_run = False
coach_heading = "Recommended Today"
coach_day_label = f"Today ({today.strftime('%a, %b %d')})"
coach_session_name = ""
coach_today_note = ""
remaining_week_planned_km = 0.0
cur_week_start = today - timedelta(days=today.weekday())
cur_week_end = cur_week_start + timedelta(days=6)

if not c_runs_df.empty and "Date_dt" in c_runs_df.columns and "Planned km" in c_runs_df.columns:
    today_is_rest = (not today_done) and (today_planned_km <= 0)
    if today_done or today_is_rest:
        # Look ahead for the next actual RUN day (Planned km > 0)
        up_runs = c_runs_df[(c_runs_df["Date_dt"] > today) & (c_runs_df["Planned km"].fillna(0.0) > 0)]
        if not up_runs.empty:
            nxt = up_runs.iloc[0]
            coach_day = nxt["Date_dt"]
            coach_planned_km = float(nxt["Planned km"])
            coach_session_name = str(nxt.get("Session", "Next Run"))
            coach_is_long_run = "Long Run" in str(nxt.get("Workout Type", ""))
            rel = "Tomorrow" if (coach_day - today).days == 1 else coach_day.strftime("%a, %b %d")
            coach_heading = f"Next Run Preview ({rel})"
            coach_day_label = f"{rel} ({coach_day.strftime('%a, %b %d')})"
            if today_is_rest:
                coach_today_note = f"Today ({today.strftime('%a, %b %d')}) is a scheduled <b>Rest / Strength Day</b>. Below is your Smart Coach preview for <b>{coach_session_name}</b> on {coach_day.strftime('%a, %b %d')}."
            else:
                coach_today_note = f"Today's run is done ✅. Below is your Smart Coach preview for <b>{coach_session_name}</b> on {coach_day.strftime('%a, %b %d')}."
    else:
        tr_rows = c_runs_df[c_runs_df["Date_dt"] == today]
        if not tr_rows.empty:
            coach_session_name = str(tr_rows.iloc[0].get("Session", "Today's Run"))
            coach_is_long_run = "Long Run" in str(tr_rows.iloc[0].get("Workout Type", ""))

    rem_mask = c_runs_df["Date_dt"].apply(
        lambda d: (coach_day <= d <= cur_week_end) if pd.notna(d) else False
    )
    remaining_week_planned_km = float(c_runs_df.loc[rem_mask, "Planned km"].fillna(0.0).sum())

latest_tsb = float(pmc_df["tsb"].iloc[-1]) if not pmc_df.empty and "tsb" in pmc_df.columns and pd.notna(pmc_df["tsb"].iloc[-1]) else None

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
    "today_done": today_done,
    "today_actual_km": today_actual_km,
    "tomorrow_session_html": tomorrow_session_html,
    "tomorrow_planned_km": tomorrow_planned_km,
    "recent_runs_df": recent_runs_df,
    "sleep_df": sleep_df,
    "daily_load_df": daily_load_df,
    "pmc_df": pmc_df,
    "latest_tsb": latest_tsb,
    "remaining_week_planned_km": remaining_week_planned_km,
    "target_is_long_run": coach_is_long_run,
    "pmc_source": pmc_source,
    "steps_df": steps_df,
    "steps_today": steps_today,
    "steps_week": steps_week,
    "steps_overall": steps_overall,
    "steps_avg": steps_avg,
    "steps_source": steps_source,
    "iv_connected": iv_connected,
    "iv_runs_count": int(len(iv_runs_df)) if not iv_runs_df.empty else 0,
    "iv_runs_km": float(iv_runs_df["distance_km"].sum()) if not iv_runs_df.empty else 0.0,
    "iv_wellness_df": iv_wellness_df,
    "iv_activities_df": iv_activities_df,
    "iv_meta": iv_meta,
    "recovery_sources": recovery_sources,
    "coach_heading": coach_heading,
    "coach_day_label": coach_day_label,
    "coach_planned_km": coach_planned_km,
    "coach_session_name": coach_session_name,
    "coach_today_note": coach_today_note,
    "coach_is_long_run": coach_is_long_run,
    "macro_pace": macro_pace,
    "base_week_target_km": base_week_target_km,
    "remaining_week_df": c_runs_df[c_runs_df["Date_dt"].apply(lambda d: (today <= d <= cur_week_end) if pd.notna(d) else False) & (c_runs_df["Effective km"].fillna(0) <= 0)] if (not c_runs_df.empty and "Date_dt" in c_runs_df.columns and "Effective km" in c_runs_df.columns) else pd.DataFrame(),
}

st.markdown(
    f"""
    <div class="hero-card">
        <div>
            <div class="hero-title">Good to see you — 2027 Command Center</div>
            <div class="hero-sub">Live finances, habit momentum, sleep recovery & Comrades prep synced automatically</div>
        </div>
        <div class="hero-badge">● {"Notion + Intervals.icu Live" if iv_connected else "Live Notion Sync"} · {pct_done:.1f}% to K100k</div>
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