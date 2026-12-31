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
) -> Dict[str, Any]:
    """Compute a 0–100 readiness score and auto-adjusted run distance.

    Uses only the metrics provided (weights re-normalize automatically).
    """
    scores: List[Tuple[float, float]] = []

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
        # Lower soreness = higher readiness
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
        }

    total_w = sum(w for _, w in scores)
    score = sum(val * w for val, w in scores) / total_w

    # Hard safety overrides to prevent injury & junk fatigue
    severe_flag = (
        (sleep_hrs is not None and pd.notna(sleep_hrs) and float(sleep_hrs) < 5.5)
        or (soreness is not None and pd.notna(soreness) and float(soreness) >= 4.5)
        or (energy is not None and pd.notna(energy) and float(energy) <= 1.5)
    )

    if planned_km <= 0:
        multiplier = 1.0
        tier, color, pill_cls = "Recovery / Strength", "#10b981", "pill-green"
        advice = "Non-running day — stick to mobility, strength, or full rest."
    elif severe_flag or score < 50:
        multiplier = 0.0 if (soreness is not None and pd.notna(soreness) and float(soreness) >= 4.5) else 0.55
        tier, color, pill_cls = "Red — Dial Back", "#ef4444", "pill-red"
        advice = (
            "Skip running today (mobility/stretch only) — soreness is too high."
            if multiplier == 0.0
            else "Shorten to an easy RPE 1–2 shakeout; no hard hills today."
        )
    elif score < 72:
        multiplier = 0.80
        tier, color, pill_cls = "Amber — Moderate", "#f59e0b", "pill-amber"
        advice = "Trim ~20% and keep effort strictly conversational (RPE 2–3)."
    else:
        multiplier = 1.0
        tier, color, pill_cls = "Green — Primed", "#10b981", "pill-green"
        advice = "Full distance approved — execute today's workout purpose cleanly."

    adjusted_km = round(planned_km * multiplier * 2) / 2  # nearest 0.5 km
    return {
        "score": round(score),
        "multiplier": multiplier,
        "adjusted_km": adjusted_km,
        "tier": tier,
        "color": color,
        "pill_cls": pill_cls,
        "advice": advice,
    }
