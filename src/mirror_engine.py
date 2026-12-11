import numpy as np
import pandas as pd

from src.config import (
    AGGREGATE_REPORTER_CODES,
    CIF_FOB_DISCOUNT,
    COMMODITIES,
    FRAGILE_COUNTRIES,
    PROCESSED_DIR,
    RAW_DIR,
)


def build_mirror_tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    raw_df = pd.read_parquet(RAW_DIR / "comtrade_raw.parquet")
    ref_df = pd.read_parquet(RAW_DIR / "reporters_ref.parquet")

    if raw_df.empty:
        raise ValueError("comtrade_raw.parquet is empty. Run fetch_comtrade.py first.")

    df = raw_df.copy()
    df["period_year"] = pd.to_numeric(df["period"], errors="coerce").astype("Int64")
    df["reporterCode"] = pd.to_numeric(df["reporterCode"], errors="coerce").astype("Int64")
    df["partnerCode"] = pd.to_numeric(df["partnerCode"], errors="coerce").astype("Int64")
    df["_target_fragile_code"] = pd.to_numeric(df["_target_fragile_code"], errors="coerce").astype("Int64")
    df["cmdCode"] = df["cmdCode"].astype(str).str.zfill(6)
    df["primaryValue"] = pd.to_numeric(df["primaryValue"], errors="coerce").fillna(0.0)
    df["netWgt"] = pd.to_numeric(df["netWgt"], errors="coerce")

    # Strict total-trade filter defensively
    df = df[
        (df["partner2Code"].fillna(0).astype(int) == 0)
        & (df["motCode"].fillna(0).astype(int) == 0)
        & (df["customsCode"].fillna("C00").astype(str) == "C00")
    ].copy()

    df = df.merge(ref_df, on="reporterCode", how="left")
    df["is_group"] = df["is_group"].fillna(False)

    direct_raw = df[df["_pull_type"] == "direct_export_world"]
    bilateral = df[
        (df["_pull_type"] == "global_mirror_import")
        & (~df["is_group"])
        & (~df["reporterCode"].isin(AGGREGATE_REPORTER_CODES))
        & (df["reporterCode"] != df["_target_fragile_code"])
    ].copy()

    bilateral = (
        bilateral.groupby(
            ["period_year", "_target_fragile_code", "reporterCode", "reporter_name", "reporter_iso3", "cmdCode"],
            as_index=False,
            dropna=False,
        )
        .agg(
            buyer_import_cif_usd=("primaryValue", "max"),
            buyer_net_wgt_kg=("netWgt", "max"),
        )
    )

    # Strict weight-matched flag: prevent missing-weight rows from inflating $/kg
    valid_wgt = (
        bilateral["buyer_net_wgt_kg"].notna()
        & (bilateral["buyer_net_wgt_kg"] > 0)
        & (bilateral["buyer_import_cif_usd"] > 0)
    )
    bilateral["matched_cif_usd"] = np.where(valid_wgt, bilateral["buyer_import_cif_usd"], 0.0)
    bilateral["matched_net_wgt_kg"] = np.where(valid_wgt, bilateral["buyer_net_wgt_kg"], 0.0)

    bilateral["buyer_fob_est_usd"] = bilateral["buyer_import_cif_usd"] * CIF_FOB_DISCOUNT
    bilateral["buyer_cif_usd_per_kg"] = np.where(
        valid_wgt, bilateral["buyer_import_cif_usd"] / bilateral["buyer_net_wgt_kg"], np.nan
    )
    bilateral["buyer_usd_per_kg"] = bilateral["buyer_cif_usd_per_kg"] * CIF_FOB_DISCOUNT

    bilateral["fragile_country"] = bilateral["_target_fragile_code"].map(
        lambda c: FRAGILE_COUNTRIES.get(int(c), {}).get("name", str(c))
    )
    bilateral["region"] = bilateral["_target_fragile_code"].map(
        lambda c: FRAGILE_COUNTRIES.get(int(c), {}).get("region", "Other")
    )
    bilateral["commodity_name"] = bilateral["cmdCode"].map(
        lambda c: COMMODITIES.get(c, {}).get("name", c)
    )
    bilateral["value_chain_stage"] = bilateral["cmdCode"].map(
        lambda c: COMMODITIES.get(c, {}).get("stage", "other")
    )
    bilateral["commodity_group"] = bilateral["cmdCode"].map(
        lambda c: COMMODITIES.get(c, {}).get("group", "Other")
    )

    mirror_global = (
        bilateral.groupby(["period_year", "_target_fragile_code", "cmdCode"], as_index=False)
        .agg(
            world_mirror_cif_usd=("buyer_import_cif_usd", "sum"),
            world_mirror_fob_est_usd=("buyer_fob_est_usd", "sum"),
            world_mirror_net_wgt_kg=("buyer_net_wgt_kg", "sum"),
            matched_wgt_cif_usd=("matched_cif_usd", "sum"),
            matched_net_wgt_kg=("matched_net_wgt_kg", "sum"),
            active_buyer_countries=("reporterCode", "nunique"),
        )
    )

    if direct_raw.empty:
        summary = mirror_global.copy()
        summary["direct_export_usd"] = 0.0
        summary["direct_net_wgt_kg"] = np.nan
    else:
        direct = (
            direct_raw.groupby(["period_year", "_target_fragile_code", "cmdCode"], as_index=False)
            .agg(
                direct_export_usd=("primaryValue", "max"),
                direct_net_wgt_kg=("netWgt", "max"),
            )
        )
        summary = pd.merge(
            mirror_global,
            direct,
            on=["period_year", "_target_fragile_code", "cmdCode"],
            how="outer",
        )

    for col in [
        "direct_export_usd",
        "world_mirror_cif_usd",
        "world_mirror_fob_est_usd",
        "matched_wgt_cif_usd",
        "matched_net_wgt_kg",
    ]:
        summary[col] = summary[col].fillna(0.0)
    summary["active_buyer_countries"] = summary["active_buyer_countries"].fillna(0).astype(int)

    summary["reconciled_export_usd"] = np.maximum(
        summary["direct_export_usd"], summary["world_mirror_fob_est_usd"]
    )
    summary["unreported_gap_usd"] = np.maximum(
        0.0, summary["world_mirror_fob_est_usd"] - summary["direct_export_usd"]
    )
    summary["reporting_gap_pct"] = np.where(
        summary["reconciled_export_usd"] > 0,
        (summary["unreported_gap_usd"] / summary["reconciled_export_usd"]) * 100.0,
        np.nan,
    )

    # Strictly weight-matched unit price & coverage transparency
    summary["wgt_coverage_pct"] = np.where(
        summary["world_mirror_cif_usd"] > 0,
        (summary["matched_wgt_cif_usd"] / summary["world_mirror_cif_usd"]) * 100.0,
        np.nan,
    )
    summary["implied_cif_usd_per_kg"] = np.where(
        summary["matched_net_wgt_kg"] > 0,
        summary["matched_wgt_cif_usd"] / summary["matched_net_wgt_kg"],
        np.nan,
    )
    summary["implied_usd_per_kg"] = summary["implied_cif_usd_per_kg"] * CIF_FOB_DISCOUNT

    summary["fragile_country"] = summary["_target_fragile_code"].map(
        lambda c: FRAGILE_COUNTRIES.get(int(c), {}).get("name", str(c))
    )
    summary["region"] = summary["_target_fragile_code"].map(
        lambda c: FRAGILE_COUNTRIES.get(int(c), {}).get("region", "Other")
    )
    summary["commodity_name"] = summary["cmdCode"].map(
        lambda c: COMMODITIES.get(c, {}).get("name", c)
    )
    summary["value_chain_stage"] = summary["cmdCode"].map(
        lambda c: COMMODITIES.get(c, {}).get("stage", "other")
    )
    summary["commodity_group"] = summary["cmdCode"].map(
        lambda c: COMMODITIES.get(c, {}).get("group", "Other")
    )

    bilateral.to_parquet(PROCESSED_DIR / "bilateral_buyers.parquet", index=False)
    summary.to_parquet(PROCESSED_DIR / "mirror_summary.parquet", index=False)

    print(f"[DONE] mirror_summary.parquet: {len(summary)} rows (weight-matched $/kg enabled)")
    print(f"[DONE] bilateral_buyers.parquet: {len(bilateral)} rows")
    return summary, bilateral


if __name__ == "__main__":
    s, _ = build_mirror_tables()
    low_cov = s[(s["world_mirror_cif_usd"] >= 500_000) & (s["wgt_coverage_pct"] < 95)]
    print(f"[AUDIT] Flows >= $500K with <95% weight coverage: {len(low_cov)} rows (now protected from $/kg bias)")
    if not low_cov.empty:
        print(
            low_cov[
                ["period_year", "fragile_country", "commodity_name", "world_mirror_cif_usd", "wgt_coverage_pct", "implied_usd_per_kg"]
            ]
            .head(8)
            .to_string(index=False)
        )
