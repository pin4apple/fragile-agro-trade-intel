import numpy as np
import pandas as pd

from src.config import AGGREGATE_REPORTER_CODES, COMMODITIES, PROCESSED_DIR, RAW_DIR

DEMAND_YEARS = [2022, 2023, 2024]
MIN_FRAGILE_3Y_EXPORT_CIF = 2_500_000.0  # Only discover markets for commodities the country actually exports
MIN_IMPORTER_ANNUAL_DEMAND_USD = 1_000_000.0  # Ignore tiny importers (< $1M/yr global imports)


def _classify_penetration(share_pct: float) -> str:
    if share_pct <= 0.0:
        return "Untapped Whitespace (0% Share)"
    if share_pct < 2.0:
        return "Under-Penetrated (<2% Share)"
    return "Established Corridor (>=2% Share)"


def build_untapped_markets() -> pd.DataFrame:
    gd_raw = pd.read_parquet(RAW_DIR / "global_demand_raw.parquet")
    ref_df = pd.read_parquet(RAW_DIR / "reporters_ref.parquet")
    buyers_df = pd.read_parquet(PROCESSED_DIR / "bilateral_buyers.parquet")

    if gd_raw.empty:
        raise ValueError("global_demand_raw.parquet is empty. Run fetch_global_demand.py first.")

    # 1) Clean global demand records
    gd = gd_raw.copy()
    gd["period_year"] = pd.to_numeric(gd["period"], errors="coerce").astype("Int64")
    gd["reporterCode"] = pd.to_numeric(gd["reporterCode"], errors="coerce").astype("Int64")
    gd["cmdCode"] = gd["cmdCode"].astype(str).str.zfill(6)
    gd["primaryValue"] = pd.to_numeric(gd["primaryValue"], errors="coerce").fillna(0.0)
    gd["netWgt"] = pd.to_numeric(gd["netWgt"], errors="coerce")

    gd = gd[
        (gd["period_year"].isin(DEMAND_YEARS))
        & (gd["partner2Code"].fillna(0).astype(int) == 0)
        & (gd["motCode"].fillna(0).astype(int) == 0)
        & (gd["customsCode"].fillna("C00").astype(str) == "C00")
    ].copy()

    gd = gd.merge(ref_df, on="reporterCode", how="left")
    gd["is_group"] = gd["is_group"].fillna(False)
    gd = gd[(~gd["is_group"]) & (~gd["reporterCode"].isin(AGGREGATE_REPORTER_CODES))].copy()

    gd = (
        gd.groupby(["period_year", "reporterCode", "reporter_name", "reporter_iso3", "cmdCode"], as_index=False, dropna=False)
        .agg(
            global_import_cif_usd=("primaryValue", "max"),
            global_net_wgt_kg=("netWgt", "max"),
        )
    )
    valid_wgt = gd["global_net_wgt_kg"].notna() & (gd["global_net_wgt_kg"] > 0) & (gd["global_import_cif_usd"] > 0)
    gd["gd_matched_cif_usd"] = np.where(valid_wgt, gd["global_import_cif_usd"], 0.0)
    gd["gd_matched_wgt_kg"] = np.where(valid_wgt, gd["global_net_wgt_kg"], 0.0)

    # 2) Identify material (fragile_country, cmdCode) export pairs in 2022-2024
    bi = buyers_df[buyers_df["period_year"].isin(DEMAND_YEARS)].copy()
    active_pairs = (
        bi.groupby(["_target_fragile_code", "fragile_country", "region", "cmdCode", "commodity_name"], as_index=False)
        .agg(
            fragile_3y_cif_usd=("buyer_import_cif_usd", "sum"),
            fragile_matched_cif=("matched_cif_usd", "sum"),
            fragile_matched_wgt=("matched_net_wgt_kg", "sum"),
        )
    )
    active_pairs = active_pairs[active_pairs["fragile_3y_cif_usd"] >= MIN_FRAGILE_3Y_EXPORT_CIF].copy()
    active_pairs["fragile_avg_cif_usd_per_kg"] = np.where(
        active_pairs["fragile_matched_wgt"] > 0,
        active_pairs["fragile_matched_cif"] / active_pairs["fragile_matched_wgt"],
        np.nan,
    )

    # 3) Match global demand and bilateral mirror flows on EXACT same (period_year, reporterCode) to prevent 2024 lag bias
    all_frames = []
    for _, pair in active_pairs.iterrows():
        f_code = int(pair["_target_fragile_code"])
        f_name = pair["fragile_country"]
        f_region = pair["region"]
        cmd = pair["cmdCode"]
        cmd_name = pair["commodity_name"]
        f_avg_cif_px = pair["fragile_avg_cif_usd_per_kg"]

        gd_cmd = gd[(gd["cmdCode"] == cmd) & (gd["reporterCode"] != f_code)].copy()
        bi_pair = bi[(bi["_target_fragile_code"] == f_code) & (bi["cmdCode"] == cmd)][
            ["period_year", "reporterCode", "buyer_import_cif_usd"]
        ].copy()

        merged = gd_cmd.merge(bi_pair, on=["period_year", "reporterCode"], how="left")
        merged["buyer_import_cif_usd"] = merged["buyer_import_cif_usd"].fillna(0.0)

        agg = (
            merged.groupby(["reporterCode", "reporter_name", "reporter_iso3"], as_index=False, dropna=False)
            .agg(
                years_reported=("period_year", "nunique"),
                sum_global_import_cif=("global_import_cif_usd", "sum"),
                sum_from_fragile_cif=("buyer_import_cif_usd", "sum"),
                sum_matched_cif=("gd_matched_cif_usd", "sum"),
                sum_matched_wgt=("gd_matched_wgt_kg", "sum"),
                latest_year=("period_year", "max"),
            )
        )
        agg["avg_annual_global_import_cif"] = agg["sum_global_import_cif"] / agg["years_reported"]
        agg["avg_annual_from_fragile_cif"] = agg["sum_from_fragile_cif"] / agg["years_reported"]

        # Keep meaningful global import markets (>= $1M/yr)
        agg = agg[agg["avg_annual_global_import_cif"] >= MIN_IMPORTER_ANNUAL_DEMAND_USD].copy()
        if agg.empty:
            continue

        agg["fragile_share_pct"] = np.where(
            agg["sum_global_import_cif"] > 0,
            (agg["sum_from_fragile_cif"] / agg["sum_global_import_cif"]) * 100.0,
            0.0,
        )
        agg["global_buyer_cif_usd_per_kg"] = np.where(
            agg["sum_matched_wgt"] > 0, agg["sum_matched_cif"] / agg["sum_matched_wgt"], np.nan
        )
        agg["fragile_current_avg_cif_usd_per_kg"] = f_avg_cif_px
        agg["price_premium_vs_current_pct"] = np.where(
            pd.notna(f_avg_cif_px) & (f_avg_cif_px > 0) & agg["global_buyer_cif_usd_per_kg"].notna(),
            ((agg["global_buyer_cif_usd_per_kg"] - f_avg_cif_px) / f_avg_cif_px) * 100.0,
            np.nan,
        )
        agg["penetration_tier"] = agg["fragile_share_pct"].map(_classify_penetration)

        # Opportunity Score (0-100): 50% Market Scale + 30% Global Willingness-to-Pay ($/kg) + 20% Headroom
        scale_rank = agg["avg_annual_global_import_cif"].rank(pct=True) * 100.0
        price_rank = agg["global_buyer_cif_usd_per_kg"].rank(pct=True).fillna(0.5) * 100.0
        headroom_score = np.where(
            agg["fragile_share_pct"] == 0.0,
            100.0,
            np.where(agg["fragile_share_pct"] < 2.0, 85.0, np.maximum(0.0, 50.0 - agg["fragile_share_pct"])),
        )
        agg["untapped_opportunity_score"] = (
            0.50 * scale_rank + 0.30 * price_rank + 0.20 * headroom_score
        ).round(1)

        # Illustrative 1% market-share capture benchmark (gross annual CIF)
        agg["illustrative_1pct_capture_cif_usd"] = (agg["avg_annual_global_import_cif"] * 0.01).round(0)

        agg["fragile_country"] = f_name
        agg["region"] = f_region
        agg["cmdCode"] = cmd
        agg["commodity_name"] = cmd_name
        all_frames.append(agg)

    out = pd.concat(all_frames, ignore_index=True) if all_frames else pd.DataFrame()
    out.to_parquet(PROCESSED_DIR / "untapped_markets.parquet", index=False)
    print(f"[DONE] untapped_markets.parquet: {len(out)} market-corridor rows")
    return out


if __name__ == "__main__":
    df = build_untapped_markets()
    if not df.empty:
        print("\n--- Top Untapped / Under-Penetrated High-Value Opportunities (Sample) ---")
        non_est = df[df["penetration_tier"] != "Established Corridor (>=2% Share)"].copy()
        top_sample = (
            non_est.sort_values(["fragile_country", "untapped_opportunity_score"], ascending=[True, False])
            .groupby(["fragile_country", "commodity_name"])
            .head(2)
            .sort_values("avg_annual_global_import_cif", ascending=False)
        )
        print(
            top_sample[
                [
                    "fragile_country",
                    "commodity_name",
                    "reporter_name",
                    "penetration_tier",
                    "avg_annual_global_import_cif",
                    "global_buyer_cif_usd_per_kg",
                    "price_premium_vs_current_pct",
                    "untapped_opportunity_score",
                ]
            ]
            .head(14)
            .to_string(index=False)
        )
