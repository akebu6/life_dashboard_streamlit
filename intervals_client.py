import os
from datetime import date, timedelta
from typing import Any, Dict, Tuple

import pandas as pd
import requests
import streamlit as st

BASE_URL = "https://intervals.icu/api/v1"
RUN_TYPES = {"Run", "TrailRun", "VirtualRun"}


def get_intervals_creds() -> Tuple[str, str]:
    athlete_id = ""
    api_key = ""
    try:
        athlete_id = str(st.secrets.get("INTERVALS_ATHLETE_ID", "")).strip()
        api_key = str(st.secrets.get("INTERVALS_API_KEY", "")).strip()
    except Exception:
        pass
    if not athlete_id:
        athlete_id = os.getenv("INTERVALS_ATHLETE_ID", "").strip()
    if not api_key:
        api_key = os.getenv("INTERVALS_API_KEY", "").strip()
    return athlete_id, api_key


def is_intervals_configured() -> bool:
    aid, key = get_intervals_creds()
    return bool(aid and key)


def _fmt_duration(seconds: float) -> str:
    if pd.isna(seconds) or seconds <= 0:
        return "—"
    total_m = int(round(seconds / 60.0))
    hrs, mins = divmod(total_m, 60)
    return f"{hrs}h{mins:02d}m" if hrs else f"{mins}m"


def _fmt_pace(distance_km: float, moving_sec: float) -> str:
    if pd.isna(distance_km) or pd.isna(moving_sec) or distance_km <= 0.1 or moving_sec <= 0:
        return "—"
    sec_per_km = moving_sec / distance_km
    mins, secs = divmod(int(round(sec_per_km)), 60)
    return f"{mins}:{secs:02d} /km"


@st.cache_data(ttl=120, show_spinner=False)
def fetch_wellness(athlete_id: str, api_key: str, days: int = 120) -> pd.DataFrame:
    oldest = (date.today() - timedelta(days=days)).isoformat()
    # +1 day buffer so UTC server clock never clips today's CAT (UTC+2) synced data
    newest = (date.today() + timedelta(days=1)).isoformat()
    url = f"{BASE_URL}/athlete/{athlete_id}/wellness"
    resp = requests.get(
        url,
        params={"oldest": oldest, "newest": newest},
        auth=("API_KEY", api_key),
        timeout=20,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Intervals.icu wellness {resp.status_code}: {resp.text[:200]}")
    data = resp.json()
    if not data:
        return pd.DataFrame()
    df = pd.DataFrame(data)
    if "id" in df.columns:
        df["Date_dt"] = pd.to_datetime(df["id"], errors="coerce").dt.date
    if "sleepSecs" in df.columns:
        s_hrs = pd.to_numeric(df["sleepSecs"], errors="coerce") / 3600.0
        df["sleep_hrs"] = s_hrs.where(s_hrs > 0, pd.NA)
    for col in ("ctl", "atl", "hrv", "restingHR", "sleepScore", "soreness", "fatigue", "readiness"):
        if col in df.columns:
            num = pd.to_numeric(df[col], errors="coerce")
            if col == "sleepScore":
                num = num.where(num > 0, pd.NA)
            df[col] = num
    if "steps" in df.columns:
        st_num = pd.to_numeric(df["steps"], errors="coerce")
        df["steps"] = st_num.where(st_num > 0, pd.NA)
    elif "Steps" in df.columns:
        st_num = pd.to_numeric(df["Steps"], errors="coerce")
        df["steps"] = st_num.where(st_num > 0, pd.NA)
    if "ctl" in df.columns and "atl" in df.columns:
        df["tsb"] = df["ctl"] - df["atl"]
    return df.sort_values("Date_dt").reset_index(drop=True) if "Date_dt" in df.columns else df


@st.cache_data(ttl=120, show_spinner=False)
def fetch_activities(athlete_id: str, api_key: str, days: int = 180) -> pd.DataFrame:
    oldest = (date.today() - timedelta(days=days)).isoformat()
    newest = (date.today() + timedelta(days=1)).isoformat()
    url = f"{BASE_URL}/athlete/{athlete_id}/activities"
    resp = requests.get(
        url,
        params={"oldest": oldest, "newest": newest},
        auth=("API_KEY", api_key),
        timeout=20,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Intervals.icu activities {resp.status_code}: {resp.text[:200]}")
    data = resp.json()
    if not data:
        return pd.DataFrame()
    df = pd.DataFrame(data)
    if "start_date_local" in df.columns:
        df["Date_dt"] = pd.to_datetime(df["start_date_local"], errors="coerce").dt.date
    if "distance" in df.columns:
        df["distance_km"] = pd.to_numeric(df["distance"], errors="coerce").fillna(0.0) / 1000.0
    else:
        df["distance_km"] = 0.0
    if "moving_time" in df.columns:
        moving = pd.to_numeric(df["moving_time"], errors="coerce").fillna(0.0)
        df["moving_sec"] = moving
        df["duration_min"] = moving / 60.0
        df["duration_str"] = moving.apply(_fmt_duration)
    else:
        df["moving_sec"] = 0.0
        df["duration_min"] = 0.0
        df["duration_str"] = "—"
    df["pace_str"] = [
        _fmt_pace(d, s) if str(t) in RUN_TYPES else "—"
        for d, s, t in zip(df["distance_km"], df["moving_sec"], df.get("type", pd.Series([""] * len(df))))
    ]
    if "average_heartrate" in df.columns:
        df["avg_hr"] = pd.to_numeric(df["average_heartrate"], errors="coerce")
    else:
        df["avg_hr"] = pd.NA
    if "icu_training_load" in df.columns:
        df["load"] = pd.to_numeric(df["icu_training_load"], errors="coerce").fillna(0.0)
    else:
        df["load"] = 0.0
    if "type" in df.columns:
        df["is_run"] = df["type"].isin(RUN_TYPES)
    else:
        df["is_run"] = False
    return df.sort_values("Date_dt").reset_index(drop=True) if "Date_dt" in df.columns else df


def load_intervals_safe(days: int = 180) -> Tuple[pd.DataFrame, pd.DataFrame, bool, Dict[str, Any]]:
    aid, key = get_intervals_creds()
    meta: Dict[str, Any] = {
        "configured": bool(aid and key),
        "wellness_rows": 0,
        "latest_wellness_date": None,
        "sleep_days": 0,
        "sleep_score_days": 0,
        "steps_days": 0,
        "ctl_days": 0,
        "activities_rows": 0,
        "runs_rows": 0,
        "error": None,
    }
    if not (aid and key):
        return pd.DataFrame(), pd.DataFrame(), False, meta
    try:
        w_df = fetch_wellness(aid, key, days=min(days, 120))
        a_df = fetch_activities(aid, key, days=days)
        meta["wellness_rows"] = int(len(w_df))
        if not w_df.empty and "Date_dt" in w_df.columns:
            valid_d = w_df["Date_dt"].dropna()
            if not valid_d.empty:
                meta["latest_wellness_date"] = str(valid_d.max())
            if "sleep_hrs" in w_df.columns:
                meta["sleep_days"] = int(w_df["sleep_hrs"].notna().sum())
            if "sleepScore" in w_df.columns:
                meta["sleep_score_days"] = int(w_df["sleepScore"].notna().sum())
            if "steps" in w_df.columns:
                meta["steps_days"] = int(w_df["steps"].notna().sum())
            if "ctl" in w_df.columns:
                meta["ctl_days"] = int(w_df["ctl"].notna().sum())
        meta["activities_rows"] = int(len(a_df))
        if not a_df.empty and "is_run" in a_df.columns:
            meta["runs_rows"] = int(a_df["is_run"].sum())
        return w_df, a_df, True, meta
    except Exception as exc:
        meta["error"] = str(exc)
        st.warning(f"Intervals.icu sync issue (falling back to Notion): {exc}")
        return pd.DataFrame(), pd.DataFrame(), False, meta
