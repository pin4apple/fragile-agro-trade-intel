import numpy as np
import pandas as pd

from src.config import CIF_FOB_DISCOUNT, PROCESSED_DIR

VALUE_CHAIN_PAIRS = [
    {
        "group": "Almonds",
        "raw_cmd": "080211",
        "proc_cmd": "080212",
        "kernel_yield": 0.35,
    },
    {
        "group": "Cashew",
        "raw_cmd": "080131",
        "proc_cmd": "080132",
        "kernel_yield": 0.24,
    },
]


def _classify_hhi(hhi: float) -> str:
    if pd.isna(hhi):
        return "No Data"
    if hhi >= 5000:
        return "Extreme Fragility (Single-Buyer Dominant)"
    if hhi >= 2500:
        return "High Concentration Risk"
    if hhi >= 1500:
        return "Moderate Concentration"
    return "Diversified Market Base"


def build_concentration_risk(buyers_df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    grouped = buyers_df.groupby(
        ["period_year", "_target_fragile_code", "fragile_country", "region", "cmdCode", "commodity_name", "value_chain_stage"],
        dropna=False,
    )

    for keys, grp in grouped:
        g = grp.sort_values("buyer_import_cif_usd", ascending=False)
        total_cif = float(g["buyer_import_cif_usd"].sum())
        if total_cif <= 0:
            continue

        shares = g["buyer_import_cif_usd"] / total_cif
        hhi = float(((shares * 100.0) ** 2).sum())
        top1_share = float(shares.iloc[0] * 100.0)
        top3_share = float(shares.iloc[:3].sum() * 100.0)
        top1_buyer = str(g["reporter_name"].iloc[0])
        top3_buyers = ", ".join(g["reporter_name"].astype(str).iloc[:3].tolist())

        rows.append(
            {
                "period_year": keys[0],
                "_target_fragile_code": keys[1],
                "fragile_country": keys[2],
                "region": keys[3],
                "cmdCode": keys[4],
                "commodity_name": keys[5],
                "value_chain_stage": keys[6],
                "total_mirror_cif_usd": total_cif,
                "total_mirror_fob_usd": total_cif * CIF_FOB_DISCOUNT,
                "active_buyer_countries": int(g["reporterCode"].nunique()),
                "hhi_score": round(hhi, 1),
                "risk_tier": _classify_hhi(hhi),
                "top1_buyer": top1_buyer,
                "top1_share_pct": round(top1_share, 1),
                "top3_share_pct": round(top3_share, 1),
                "top3_buyers": top3_buyers,
            }
        )

    out = pd.DataFrame(rows)
    out.to_parquet(PROCESSED_DIR / "concentration_risk.parquet", index=False)
    print(f"[DONE] concentration_risk.parquet: {len(out)} rows")
    return out


def build_value_chain_gap(summary_df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    country_map = summary_df.drop_duplicates("_target_fragile_code").set_index("_target_fragile_code")[
        ["fragile_country", "region"]
    ]

    for pair in VALUE_CHAIN_PAIRS:
        raw_df = summary_df[summary_df["cmdCode"] == pair["raw_cmd"]].copy()
        proc_df = summary_df[summary_df["cmdCode"] == pair["proc_cmd"]].copy()

        # Benchmark processed CIF price from rows with valid weight >= 1 metric ton
        proc_valid = proc_df[
            proc_df["implied_cif_usd_per_kg"].notna() & (proc_df["matched_net_wgt_kg"] >= 1000)
        ]
        bench_cif_by_year = proc_valid.groupby("period_year")["implied_cif_usd_per_kg"].median().to_dict()
        global_bench_cif = float(proc_valid["implied_cif_usd_per_kg"].median()) if not proc_valid.empty else np.nan

        merged = pd.merge(
            raw_df[
                [
                    "period_year",
                    "_target_fragile_code",
                    "world_mirror_cif_usd",
                    "matched_net_wgt_kg",
                    "wgt_coverage_pct",
                    "implied_cif_usd_per_kg",
                ]
            ],
            proc_df[
                [
                    "period_year",
                    "_target_fragile_code",
                    "world_mirror_cif_usd",
                    "matched_net_wgt_kg",
                    "wgt_coverage_pct",
                    "implied_cif_usd_per_kg",
                ]
            ],
            on=["period_year", "_target_fragile_code"],
            how="outer",
            suffixes=("_raw", "_proc"),
        )
        merged["fragile_country"] = merged["_target_fragile_code"].map(country_map["fragile_country"])
        merged["region"] = merged["_target_fragile_code"].map(country_map["region"])

        for _, r in merged.iterrows():
            raw_cif = float(r["world_mirror_cif_usd_raw"]) if pd.notna(r["world_mirror_cif_usd_raw"]) else 0.0
            proc_cif = float(r["world_mirror_cif_usd_proc"]) if pd.notna(r["world_mirror_cif_usd_proc"]) else 0.0
            if raw_cif + proc_cif <= 0:
                continue

            raw_cif_px = float(r["implied_cif_usd_per_kg_raw"]) if pd.notna(r["implied_cif_usd_per_kg_raw"]) else np.nan
            proc_cif_px = float(r["implied_cif_usd_per_kg_proc"]) if pd.notna(r["implied_cif_usd_per_kg_proc"]) else np.nan
            ref_proc_cif_px = (
                proc_cif_px if pd.notna(proc_cif_px) else bench_cif_by_year.get(r["period_year"], global_bench_cif)
            )

            # Extrapolate implied total raw physical volume using clean matched $/kg
            implied_raw_kg = (raw_cif / raw_cif_px) if (pd.notna(raw_cif_px) and raw_cif_px > 0) else np.nan
            upgraded_gross_cif = (
                implied_raw_kg * pair["kernel_yield"] * ref_proc_cif_px
                if (pd.notna(implied_raw_kg) and pd.notna(ref_proc_cif_px))
                else np.nan
            )
            gross_uplift_cif = max(0.0, upgraded_gross_cif - raw_cif) if pd.notna(upgraded_gross_cif) else np.nan
            price_ratio = (
                (ref_proc_cif_px / raw_cif_px)
                if (pd.notna(raw_cif_px) and raw_cif_px > 0 and pd.notna(ref_proc_cif_px))
                else np.nan
            )
            raw_share_pct = (raw_cif / (raw_cif + proc_cif)) * 100.0

            rows.append(
                {
                    "period_year": r["period_year"],
                    "fragile_country": r["fragile_country"],
                    "region": r["region"],
                    "commodity_group": pair["group"],
                    "raw_cif_usd": raw_cif,
                    "processed_cif_usd": proc_cif,
                    "raw_fob_usd": raw_cif * CIF_FOB_DISCOUNT,
                    "processed_fob_usd": proc_cif * CIF_FOB_DISCOUNT,
                    "raw_share_of_value_pct": round(raw_share_pct, 1),
                    "raw_wgt_coverage_pct": round(float(r["wgt_coverage_pct_raw"]), 1) if pd.notna(r["wgt_coverage_pct_raw"]) else np.nan,
                    "raw_cif_usd_per_kg": round(raw_cif_px, 3) if pd.notna(raw_cif_px) else np.nan,
                    "processed_cif_usd_per_kg": round(ref_proc_cif_px, 3) if pd.notna(ref_proc_cif_px) else np.nan,
                    "raw_usd_per_kg": round(raw_cif_px * CIF_FOB_DISCOUNT, 2) if pd.notna(raw_cif_px) else np.nan,
                    "processed_usd_per_kg": round(ref_proc_cif_px * CIF_FOB_DISCOUNT, 2) if pd.notna(ref_proc_cif_px) else np.nan,
                    "processing_price_multiple": round(price_ratio, 2) if pd.notna(price_ratio) else np.nan,
                    "kernel_yield_assumption": pair["kernel_yield"],
                    "gross_upgrading_uplift_cif_usd": round(gross_uplift_cif, 0) if pd.notna(gross_uplift_cif) else np.nan,
                    "potential_upgrading_gain_usd": round(gross_uplift_cif * CIF_FOB_DISCOUNT, 0) if pd.notna(gross_uplift_cif) else np.nan,
                }
            )

    out = pd.DataFrame(rows)
    out.to_parquet(PROCESSED_DIR / "value_chain_gap.parquet", index=False)
    print(f"[DONE] value_chain_gap.parquet: {len(out)} rows")
    return out


def build_buyer_intelligence(buyers_df: pd.DataFrame) -> pd.DataFrame:
    df = buyers_df.copy()
    max_year = int(df["period_year"].max())
    early_year = int(df["period_year"].min())
    recent_years = [max_year - 2, max_year - 1, max_year]

    agg = (
        df.groupby(
            ["fragile_country", "region", "cmdCode", "commodity_name", "reporterCode", "reporter_name", "reporter_iso3"],
            as_index=False,
            dropna=False,
        )
        .agg(
            total_cif_usd=("buyer_import_cif_usd", "sum"),
            matched_cif_usd=("matched_cif_usd", "sum"),
            matched_net_wgt_kg=("matched_net_wgt_kg", "sum"),
            active_years=("period_year", "nunique"),
            last_active_year=("period_year", "max"),
        )
    )
    agg["total_fob_usd"] = agg["total_cif_usd"] * CIF_FOB_DISCOUNT
    agg["wgt_coverage_pct"] = np.where(
        agg["total_cif_usd"] > 0, (agg["matched_cif_usd"] / agg["total_cif_usd"]) * 100.0, np.nan
    )
    agg["weighted_cif_usd_per_kg"] = np.where(
        agg["matched_net_wgt_kg"] > 0, agg["matched_cif_usd"] / agg["matched_net_wgt_kg"], np.nan
    )
    agg["weighted_usd_per_kg"] = agg["weighted_cif_usd_per_kg"] * CIF_FOB_DISCOUNT

    recent_agg = (
        df[df["period_year"].isin(recent_years)]
        .groupby(["fragile_country", "cmdCode", "reporterCode"], as_index=False)["buyer_import_cif_usd"]
        .sum()
        .rename(columns={"buyer_import_cif_usd": "recent_3y_cif_usd"})
    )
    agg = agg.merge(recent_agg, on=["fragile_country", "cmdCode", "reporterCode"], how="left")
    agg["recent_3y_cif_usd"] = agg["recent_3y_cif_usd"].fillna(0.0)
    agg["recent_3y_fob_usd"] = agg["recent_3y_cif_usd"] * CIF_FOB_DISCOUNT

    # Vectorized 0-100 Active-Corridor B2B Prioritization Score (invariant to uniform CIF-FOB scaling)
    agg["valid_price_for_rank"] = agg["weighted_cif_usd_per_kg"].where(agg["total_cif_usd"] >= 10_000)
    vol_rank = agg.groupby(["fragile_country", "cmdCode"])["recent_3y_cif_usd"].rank(pct=True) * 100.0
    price_rank = (
        agg.groupby(["fragile_country", "cmdCode"])["valid_price_for_rank"].rank(pct=True).fillna(0.5) * 100.0
    )
    persist_score = (agg["active_years"] / max(1, (max_year - early_year + 1))) * 100.0

    agg["market_attractiveness_score"] = (
        0.50 * vol_rank + 0.30 * price_rank + 0.20 * persist_score
    ).round(1)
    agg = agg.drop(columns=["valid_price_for_rank"])

    agg.to_parquet(PROCESSED_DIR / "buyer_intelligence.parquet", index=False)
    print(f"[DONE] buyer_intelligence.parquet: {len(agg)} rows")
    return agg


def run_all_analytics() -> None:
    summary_df = pd.read_parquet(PROCESSED_DIR / "mirror_summary.parquet")
    buyers_df = pd.read_parquet(PROCESSED_DIR / "bilateral_buyers.parquet")

    build_concentration_risk(buyers_df)
    vc = build_value_chain_gap(summary_df)
    build_buyer_intelligence(buyers_df)

    print("\n--- Audited Value-Chain Upgrading Corridors (Raw >= $500K) ---")
    mat = vc[vc["raw_fob_usd"] >= 500_000].sort_values(["period_year", "potential_upgrading_gain_usd"], ascending=[False, False])
    print(
        mat[
            ["period_year", "fragile_country", "commodity_group", "raw_share_of_value_pct", "raw_wgt_coverage_pct", "raw_usd_per_kg", "processed_usd_per_kg", "potential_upgrading_gain_usd"]
        ]
        .head(10)
        .to_string(index=False)
    )


if __name__ == "__main__":
    run_all_analytics()
