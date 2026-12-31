import os
from typing import Any, Dict, List

import pandas as pd
import requests
import streamlit as st

from config import DB_IDS, NOTION_VERSION


def get_notion_token() -> str:
    try:
        token = st.secrets.get("NOTION_TOKEN", "")
        if token:
            return token
    except Exception:
        pass
    return os.getenv("NOTION_TOKEN", "")


def extract_prop(prop: Dict[str, Any]) -> Any:
    if not prop:
        return None
    ptype = prop.get("type")
    if ptype == "title":
        return "".join(t.get("plain_text", "") for t in prop.get("title", []))
    if ptype == "rich_text":
        return "".join(t.get("plain_text", "") for t in prop.get("rich_text", []))
    if ptype == "number":
        return prop.get("number")
    if ptype == "checkbox":
        return bool(prop.get("checkbox", False))
    if ptype == "select":
        sel = prop.get("select")
        return sel.get("name") if sel else None
    if ptype == "status":
        st_val = prop.get("status")
        return st_val.get("name") if st_val else None
    if ptype == "date":
        d = prop.get("date")
        return d.get("start") if d else None
    if ptype == "formula":
        f = prop.get("formula", {})
        ftype = f.get("type")
        return f.get(ftype) if ftype else None
    if ptype == "rollup":
        r = prop.get("rollup", {})
        rtype = r.get("type")
        if rtype == "number":
            return r.get("number")
        if rtype == "array":
            return len(r.get("array", []))
        return None
    return None


@st.cache_data(ttl=120, show_spinner=False)
def query_notion_db(db_id: str, token: str) -> pd.DataFrame:
    url = f"https://api.notion.com/v1/databases/{db_id}/query"
    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }
    rows: List[Dict[str, Any]] = []
    payload: Dict[str, Any] = {"page_size": 100}

    while True:
        resp = requests.post(url, headers=headers, json=payload, timeout=20)
        if resp.status_code != 200:
            raise RuntimeError(f"Notion API {resp.status_code}: {resp.text[:300]}")
        data = resp.json()
        for page in data.get("results", []):
            props = page.get("properties", {})
            rows.append({name: extract_prop(val) for name, val in props.items()})
        if not data.get("has_more"):
            break
        payload["start_cursor"] = data.get("next_cursor")

    return pd.DataFrame(rows)


def safe_load(key: str, token: str) -> pd.DataFrame:
    try:
        return query_notion_db(DB_IDS[key], token)
    except Exception as exc:
        st.warning(f"Could not load `{key}`: {exc}")
        return pd.DataFrame()
