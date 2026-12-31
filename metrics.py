from datetime import date
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from config import DEFAULT_MONTHLY_GOALS_K


def to_num(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").fillna(0.0)


def get_checkbox_cols(df: pd.DataFrame) -> List[str]:
    return [c for c in df.columns if df[c].dtype == bool]


def compute_streaks(active_flags: List[bool]) -> Tuple[int, int]:
    best = 0
    cur = 0
    for ok in active_flags:
        if ok:
            cur += 1
            best = max(best, cur)
        else:
            cur = 0
    trailing = 0
    for ok in reversed(active_flags):
        if ok:
            trailing += 1
        else:
            break
    return trailing, best


def build_pace_table(goals_df: pd.DataFrame, today: date) -> pd.DataFrame:
    if goals_df.empty:
        return pd.DataFrame()
    df = goals_df.copy()
    df["Remaining (K)"] = (df["Target (K)"] - df["Total Saved (K)"]).clip(lower=0.0)
    df["Progress %"] = (df["Total Saved (K)"] / df["Target (K)"].replace(0, pd.NA) * 100.0).fillna(0.0).clip(0, 100)

    def calc_months(t_str: Any) -> Optional[float]:
        if not t_str or pd.isna(t_str):
            return None
        try:
            td = pd.to_datetime(t_str).date()
            return max((td - today).days / 30.44, 0.25)
        except Exception:
            return None

    if "Target Date" in df.columns:
        df["Days Left"] = df["Target Date"].apply(
            lambda s: (pd.to_datetime(s).date() - today).days if pd.notna(s) and s else None
        )
        df["Months Left"] = df["Target Date"].apply(calc_months)
        df["Req. / Mo (K)"] = df.apply(
            lambda r: 0.0
            if r["Remaining (K)"] <= 0
            else (r["Remaining (K)"] / r["Months Left"] if r["Months Left"] else None),
            axis=1,
        )
    else:
        df["Days Left"] = None
        df["Req. / Mo (K)"] = None

    def pace_status(r: pd.Series) -> str:
        if r["Remaining (K)"] <= 0:
            return "✅ Funded"
        req = r.get("Req. / Mo (K)")
        if req is None or pd.isna(req):
            return "—"
        if req <= DEFAULT_MONTHLY_GOALS_K:
            return "🟢 Feasible"
        if req <= 9500:
            return "🟡 Tight"
        return "🔴 Stretch"

    df["Pace Status"] = df.apply(pace_status, axis=1)
    return df


def find_crossing_month(df_proj: pd.DataFrame, col: str, target: float) -> Optional[str]:
    if df_proj.empty or col not in df_proj.columns:
        return None
    hit = df_proj[df_proj[col] >= target]
    if hit.empty:
        return None
    return str(hit.iloc[0]["Month"])


def reset_progress(df: pd.DataFrame) -> Tuple[int, int]:
    if df.empty:
        return 0, 0
    chk = get_checkbox_cols(df)
    if not chk:
        return 0, len(df)
    done = int((df[chk].mean(axis=1) >= 0.995).sum())
    return done, len(df)


def compute_readiness_adjustment(
    planned_km: float,
    sleep_hrs: Optional[float] = None,
    sleep_score: Optional[float] = None,
    energy: Optional[float] = None,
    soreness: Optional[float] = None,
    tsb: Optional[float] = None,
    week_logged_km: Optional[float] = None,
    week_target_km: Optional[float] = None,
    remaining_week_planned_km: Optional[float] = None,
    is_long_run: bool = False,
) -> Dict[str, Any]:
    """Smart Coach: compute 0-100 readiness score, TSB fatigue adjustment,
    and weekly mileage rebalancing so extra/unplanned runs trim upcoming days.
    """
    scores: List[Tuple[float, float]] = []
    reasons: List[str] = []

    if sleep_hrs is not None and pd.notna(sleep_hrs):
        s_hrs = min(max((float(sleep_hrs) - 4.0) / 4.0, 0.0), 1.0) * 100.0
        scores.append((s_hrs, 0.30))

    if sleep_score is not None and pd.notna(sleep_score):
        s_sc = min(max(float(sleep_score), 0.0), 100.0)
        scores.append((s_sc, 0.25))

    if energy is not None and pd.notna(energy):
        s_en = min(max((float(energy) - 1.0) / 4.0, 0.0), 1.0) * 100.0
        scores.append((s_en, 0.25))

    if soreness is not None and pd.notna(soreness):
        s_so = min(max((5.0 - float(soreness)) / 4.0, 0.0), 1.0) * 100.0
        scores.append((s_so, 0.20))

    if not scores:
        return {
            "score": None,
            "multiplier": 1.0,
            "adjusted_km": planned_km,
            "tier": "No Data",
            "color": "#64748b",
            "pill_cls": "pill-indigo",
            "advice": "Log sleep, energy, or soreness to get an auto-adjusted distance.",
            "reasons": [],
            "rebalance_delta_km": 0.0,
        }

    total_w = sum(w for _, w in scores)
    score = sum(val * w for val, w in scores) / total_w

    severe_flag = (
        (sleep_hrs is not None and pd.notna(sleep_hrs) and float(sleep_hrs) < 5.5)
        or (soreness is not None and pd.notna(soreness) and float(soreness) >= 4.5)
        or (energy is not None and pd.notna(energy) and float(energy) <= 1.5)
    )

    if planned_km <= 0:
        return {
            "score": round(score),
            "multiplier": 1.0,
            "adjusted_km": 0.0,
            "tier": "Recovery / Strength",
            "color": "#10b981",
            "pill_cls": "pill-green",
            "advice": "Scheduled Rest / Strength Day. If you do run anyway, the coach will trim upcoming easy miles to keep your weekly target balanced.",
            "reasons": [f"Readiness {round(score)}/100 · Scheduled non-running day"],
            "rebalance_delta_km": 0.0,
        }

    # Step 1: Readiness multiplier (sleep, energy, soreness)
    if severe_flag or score < 50:
        multiplier = 0.0 if (soreness is not None and pd.notna(soreness) and float(soreness) >= 4.5) else 0.55
        tier, color, pill_cls = "Red — Dial Back", "#ef4444", "pill-red"
        advice = (
            "Skip running today (mobility/stretch only) — soreness is too high."
            if multiplier == 0.0
            else "Shorten to an easy RPE 1–2 shakeout; no hard hills today."
        )
        reasons.append(f"Readiness {round(score)}/100 → scaled to {int(multiplier * 100)}%")
    elif score < 72:
        multiplier = 0.80
        tier, color, pill_cls = "Amber — Moderate", "#f59e0b", "pill-amber"
        advice = "Trim ~20% and keep effort strictly conversational (RPE 2–3)."
        reasons.append(f"Readiness {round(score)}/100 → scaled to 80%")
    else:
        multiplier = 1.0
        tier, color, pill_cls = "Green — Primed", "#10b981", "pill-green"
        advice = "Full distance approved — execute the workout purpose cleanly."
        reasons.append(f"Readiness {round(score)}/100 → 100% cleared")

    # Step 2: Form (TSB) fatigue guardrail from PMC chart
    if tsb is not None and pd.notna(tsb) and multiplier > 0:
        tsb_f = float(tsb)
        if tsb_f < -25:
            multiplier *= 0.85
            if tier.startswith("Green"):
                tier, color, pill_cls = "Amber — High Fatigue", "#f59e0b", "pill-amber"
            advice = f"Deep cumulative fatigue (TSB {tsb_f:+.1f}) — trimmed an extra 15% to absorb training."
            reasons.append(f"Form TSB {tsb_f:+.1f} (deep fatigue) → −15%")
        elif tsb_f < -15:
            multiplier *= 0.95
            reasons.append(f"Form TSB {tsb_f:+.1f} (heavy load) → −5% easy bias")
        elif tsb_f > 10:
            reasons.append(f"Form TSB {tsb_f:+.1f} (fresh legs) → no cut needed")
        else:
            reasons.append(f"Form TSB {tsb_f:+.1f} (optimal build zone)")

    base_km = round(planned_km * multiplier * 2) / 2
    adjusted_km = base_km
    rebalance_delta = 0.0

    # Step 3: Weekly mileage rebalance (absorbs extra/unplanned runs on rest days)
    if (
        multiplier > 0
        and week_logged_km is not None
        and week_target_km is not None
        and week_target_km > 0
        and remaining_week_planned_km is not None
    ):
        remaining_budget = max(float(week_target_km) - float(week_logged_km), 0.0)
        if remaining_budget <= 0:
            adjusted_km = 0.0
            rebalance_delta = -base_km
            tier, color, pill_cls = "Blue — Target Hit", "#22d3ee", "pill-cyan"
            advice = f"You already hit this week's {week_target_km:.0f} km target ({week_logged_km:.1f} km logged) — take a bonus rest day or easy mobility."
            reasons.append(f"Weekly rebalance: {week_logged_km:.1f}/{week_target_km:.0f} km already hit")
        elif remaining_budget < float(remaining_week_planned_km) - 0.5:
            overshoot = float(remaining_week_planned_km) - remaining_budget
            share = float(planned_km) / max(float(remaining_week_planned_km), float(planned_km))
            raw_cut = overshoot * share
            max_cut = planned_km * (0.20 if is_long_run else 0.35)
            cut_km = min(raw_cut, max_cut)
            if cut_km >= 0.5:
                rebalanced = max(round((base_km - cut_km) * 2) / 2, 0.0)
                rebalance_delta = round(rebalanced - base_km, 1)
                if rebalance_delta < 0:
                    adjusted_km = rebalanced
                    advice += f" Rebalanced {rebalance_delta:.1f} km to absorb extra miles run earlier this week."
                    reasons.append(f"Weekly rebalance: {rebalance_delta:.1f} km ({remaining_budget:.1f} km left for {remaining_week_planned_km:.0f} km planned)")
        else:
            reasons.append(f"Weekly budget on track ({remaining_budget:.1f} km left of {week_target_km:.0f} km)")

    eff_mult = (adjusted_km / planned_km) if planned_km > 0 else 1.0
    return {
        "score": round(score),
        "multiplier": eff_mult,
        "adjusted_km": adjusted_km,
        "tier": tier,
        "color": color,
        "pill_cls": pill_cls,
        "advice": advice,
        "reasons": reasons,
        "rebalance_delta_km": rebalance_delta,
    }


def compute_training_load_pmc(runs_df: pd.DataFrame, today: date) -> pd.DataFrame:
    """Build an Intervals.icu-style Performance Management Chart (CTL, ATL, TSB).

    Estimates daily load from Actual km * RPE weight when Intervals.icu API isn't connected.
    """
    if runs_df.empty or "Date_dt" not in runs_df.columns or ("Effective km" not in runs_df.columns and "Actual km" not in runs_df.columns):
        return pd.DataFrame()
    logged = runs_df.dropna(subset=["Date_dt"]).copy()
    logged = logged[logged["Date_dt"] <= today]
    if logged.empty:
        return pd.DataFrame()

    rpe_mult = {"1-3 Easy": 4.2, "4-6 Steady": 5.5, "7-8 Hard": 7.0, "9-10 All-Out": 8.5}

    def est_load(row: pd.Series) -> float:
        km = float(row.get("Effective km") if pd.notna(row.get("Effective km")) else (row.get("Actual km") or 0.0))
        wtype = str(row.get("Workout Type") or "")
        if km <= 0:
            return 22.0 if ("Strength" in wtype and bool(row.get("Done"))) else 0.0
        mult = rpe_mult.get(str(row.get("Effort / RPE") or ""), 4.8)
        return km * mult

    logged["load"] = logged.apply(est_load, axis=1)
    daily = logged.groupby("Date_dt", as_index=False)["load"].sum()
    start_dt = min(daily["Date_dt"].min(), today)
    full_idx = pd.date_range(start=start_dt, end=today, freq="D").date
    pmc = pd.DataFrame({"Date_dt": full_idx}).merge(daily, on="Date_dt", how="left")
    pmc["load"] = pmc["load"].fillna(0.0)

    ctl_vals, atl_vals = [], []
    ctl, atl = 0.0, 0.0
    for ld in pmc["load"]:
        ctl = ctl + (ld - ctl) / 42.0
        atl = atl + (ld - atl) / 7.0
        ctl_vals.append(round(ctl, 1))
        atl_vals.append(round(atl, 1))
    pmc["ctl"] = ctl_vals
    pmc["atl"] = atl_vals
    pmc["tsb"] = [round(c - a, 1) for c, a in zip(ctl_vals, atl_vals)]
    return pmc
