import argparse
import json
import time
from typing import Any

import pandas as pd
import requests

from src.config import (
    COMMODITIES,
    COMTRADE_PREVIEW_URL,
    COMTRADE_REPORTERS_REF_URL,
    FRAGILE_COUNTRIES,
    RAW_DIR,
    YEARS,
)

HEADERS = {"Accept": "application/json", "User-Agent": "fragile-agro-trade-intel/1.2"}


def fetch_reporters_reference() -> pd.DataFrame:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    ref_path = RAW_DIR / "reporters_ref.parquet"

    resp = requests.get(COMTRADE_REPORTERS_REF_URL, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    payload = json.loads(resp.content.decode("utf-8-sig"))
    items = payload.get("results", [])

    rows = []
    for item in items:
        code = pd.to_numeric(item.get("id"), errors="coerce")
        if pd.isna(code):
            continue
        rows.append(
            {
                "reporterCode": int(code),
                "reporter_name": item.get("text", str(int(code))),
                "reporter_iso3": item.get("reporterCodeIsoAlpha3") or item.get("iso3"),
                "is_group": bool(item.get("isGroup", False)),
            }
        )

    ref_df = pd.DataFrame(rows).drop_duplicates(subset=["reporterCode"])
    ref_df.to_parquet(ref_path, index=False)
    print(f"[REF] Saved {len(ref_df)} UN Comtrade reporters -> {ref_path.name}")
    return ref_df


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


def fetch_all_trade_data(
    years: list[int] | None = None,
    fragile_codes: list[int] | None = None,
    cmd_codes: list[str] | None = None,
    sleep_sec: float = 2.2,
) -> pd.DataFrame:
    years = years or YEARS
    fragile_codes = fragile_codes or list(FRAGILE_COUNTRIES.keys())
    cmd_codes = cmd_codes or list(COMMODITIES.keys())

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    fetch_reporters_reference()

    records: list[dict[str, Any]] = []
    all_cmds_str = ",".join(cmd_codes)
    total_calls = len(years) * len(fragile_codes) * 2
    call_idx = 0

    for year in years:
        for frag_code in fragile_codes:
            frag_name = FRAGILE_COUNTRIES[frag_code]["name"]

            # 1) Direct exports reported by fragile country (1 year x 8 HS6 codes)
            call_idx += 1
            params_direct = {
                "reporterCode": str(frag_code),
                "partnerCode": "0",
                "partner2Code": "0",
                "cmdCode": all_cmds_str,
                "flowCode": "X",
                "customsCode": "C00",
                "motCode": "0",
                "period": str(year),
            }
            rows_direct = _request_preview(params_direct)
            for r in rows_direct:
                if isinstance(r, dict):
                    r["_pull_type"] = "direct_export_world"
                    r["_target_fragile_code"] = frag_code
                    records.append(r)
            print(f"[{call_idx}/{total_calls}] Direct X | {frag_name} {year} -> {len(rows_direct)} rows")
            time.sleep(sleep_sec)

            # 2) Global mirror imports (1 year x 8 HS6 codes, ALL reporting countries)
            call_idx += 1
            params_mirror = {
                "partnerCode": str(frag_code),
                "partner2Code": "0",
                "cmdCode": all_cmds_str,
                "flowCode": "M",
                "customsCode": "C00",
                "motCode": "0",
                "period": str(year),
            }
            rows_mirror = _request_preview(params_mirror)

            # Safety fallback if a batch approaches the 500-row preview limit
            if len(rows_mirror) >= 490:
                print(f"[FALLBACK] {frag_name} {year} hit {len(rows_mirror)} rows; splitting by HS6...")
                rows_mirror = []
                for cmd in cmd_codes:
                    params_single = {**params_mirror, "cmdCode": cmd}
                    rows_mirror.extend(_request_preview(params_single))
                    time.sleep(sleep_sec)

            for r in rows_mirror:
                if isinstance(r, dict):
                    r["_pull_type"] = "global_mirror_import"
                    r["_target_fragile_code"] = frag_code
                    records.append(r)
            print(f"[{call_idx}/{total_calls}] Mirror M | {frag_name} {year} (all 8 HS6) -> {len(rows_mirror)} rows")
            time.sleep(sleep_sec)

    with (RAW_DIR / "comtrade_raw_records.json").open("w", encoding="utf-8") as f:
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
        "cifvalue",
        "fobvalue",
        "netWgt",
        "qty",
        "_pull_type",
        "_target_fragile_code",
    ]
    if not records:
        empty_df = pd.DataFrame(columns=keep_cols)
        empty_df.to_parquet(RAW_DIR / "comtrade_raw.parquet", index=False)
        return empty_df

    df = pd.DataFrame(records)
    for col in keep_cols:
        if col not in df.columns:
            df[col] = None

    clean_df = df[keep_cols].copy()
    clean_df.to_parquet(RAW_DIR / "comtrade_raw.parquet", index=False)
    print(f"\n[DONE] Saved {len(clean_df)} total rows -> data/raw/comtrade_raw.parquet")
    return clean_df


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true", help="Quick 1-year Afghanistan smoke test")
    args = parser.parse_args()

    if args.test:
        fetch_all_trade_data(years=[2023], fragile_codes=[4], sleep_sec=2.0)
    else:
        fetch_all_trade_data()
