import json
import time
from typing import Any

import pandas as pd
import requests

from src.config import COMMODITIES, COMTRADE_PREVIEW_URL, RAW_DIR

HEADERS = {"Accept": "application/json", "User-Agent": "fragile-agro-trade-intel/1.3"}
DEMAND_YEARS = [2022, 2023, 2024]


def _request_preview(params: dict[str, Any], retries: int = 5, pause: float = 2.0) -> list[dict[str, Any]]:
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(COMTRADE_PREVIEW_URL, params=params, headers=HEADERS, timeout=30)
            if resp.status_code == 429:
                wait = pause * (2**attempt)
                print(f"[RATE LIMIT] 429, sleeping {wait:.1f}s...")
                time.sleep(wait)
                continue
            if resp.status_code >= 400:
                print(f"[HTTP {resp.status_code}] params={params} body={resp.text[:160]}")
                return []
            payload = resp.json()
            rows = payload.get("data", []) if isinstance(payload, dict) else []
            return rows if isinstance(rows, list) else []
        except requests.RequestException as exc:
            print(f"[REQ ERR] attempt={attempt} err={exc}")
            if attempt == retries:
                return []
            time.sleep(pause * attempt)
    return []


def fetch_global_import_demand(years: list[int] | None = None, sleep_sec: float = 2.2) -> pd.DataFrame:
    """Fetch total imports from World (partnerCode=0) for ALL reporting countries per HS6 commodity."""
    years = years or DEMAND_YEARS
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    cmd_codes = list(COMMODITIES.keys())
    records: list[dict[str, Any]] = []

    total_calls = len(years) * len(cmd_codes)
    call_idx = 0

    for year in years:
        for cmd in cmd_codes:
            call_idx += 1
            params = {
                "partnerCode": "0",
                "partner2Code": "0",
                "cmdCode": cmd,
                "flowCode": "M",
                "customsCode": "C00",
                "motCode": "0",
                "period": str(year),
            }
            rows = _request_preview(params)
            for r in rows:
                if isinstance(r, dict):
                    records.append(r)
            print(f"[{call_idx}/{total_calls}] Global Demand M (World) | {year} HS {cmd} -> {len(rows)} countries")
            time.sleep(sleep_sec)

    with (RAW_DIR / "global_demand_raw.json").open("w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False)

    keep_cols = [
        "period",
        "reporterCode",
        "partnerCode",
        "partner2Code",
        "cmdCode",
        "flowCode",
        "customsCode",
        "motCode",
        "primaryValue",
        "netWgt",
    ]
    if not records:
        empty_df = pd.DataFrame(columns=keep_cols)
        empty_df.to_parquet(RAW_DIR / "global_demand_raw.parquet", index=False)
        return empty_df

    df = pd.DataFrame(records)
    for col in keep_cols:
        if col not in df.columns:
            df[col] = None

    clean_df = df[keep_cols].copy()
    clean_df.to_parquet(RAW_DIR / "global_demand_raw.parquet", index=False)
    print(f"\n[DONE] Saved {len(clean_df)} global demand rows -> data/raw/global_demand_raw.parquet")
    return clean_df


if __name__ == "__main__":
    fetch_global_import_demand()
