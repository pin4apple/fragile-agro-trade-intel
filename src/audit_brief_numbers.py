import numpy as np
import pandas as pd

summary = pd.read_parquet("data/processed/mirror_summary.parquet")
conc = pd.read_parquet("data/processed/concentration_risk.parquet")
vc = pd.read_parquet("data/processed/value_chain_gap.parquet")
untapped = pd.read_parquet("data/processed/untapped_markets.parquet")

FOB = 0.85  # 15% landlocked CIF->FOB baseline (matching dashboard default)
summary["mirror_fob_15"] = summary["world_mirror_cif_usd"] * FOB

print("=== 1. TOTALS BY COUNTRY (2019-2024, 15% Landlocked CIF-FOB) ===")
c_tot = summary.groupby("fragile_country", as_index=False).agg(
    direct_usd=("direct_export_usd", "sum"),
    mirror_cif_usd=("world_mirror_cif_usd", "sum"),
    mirror_fob15_usd=("mirror_fob_15", "sum"),
)
c_tot["unreported_15"] = np.maximum(0.0, c_tot["mirror_fob15_usd"] - c_tot["direct_usd"])
c_tot["gap_pct_15"] = (
    c_tot["unreported_15"] / np.maximum(c_tot["direct_usd"], c_tot["mirror_fob15_usd"]) * 100
).round(1)
print(c_tot.to_string(index=False))

print("\n=== 2. AFGHANISTAN ANNUAL TOTALS (2019-2024, 15% CIF-FOB) ===")
afg = (
    summary[summary["fragile_country"] == "Afghanistan"]
    .groupby("period_year", as_index=False)
    .agg(direct_usd=("direct_export_usd", "sum"), mirror_fob15_usd=("mirror_fob_15", "sum"))
)
print(afg.to_string(index=False))

print("\n=== 3. TOP 2024 CORRIDORS & HHI FRAGILITY (15% CIF-FOB) ===")
c24 = conc[conc["period_year"] == 2024].copy()
c24["fob15_usd"] = c24["total_mirror_cif_usd"] * FOB
print(
    c24.sort_values("fob15_usd", ascending=False)[
        ["fragile_country", "commodity_name", "fob15_usd", "active_buyer_countries", "hhi_score", "top1_buyer", "top1_share_pct", "top3_share_pct"]
    ]
    .head(10)
    .to_string(index=False)
)

print("\n=== 4. VALUE-CHAIN GAP (2023-2024, 15% CIF-FOB) ===")
vc2 = vc[vc["period_year"].isin([2023, 2024]) & (vc["raw_cif_usd"] >= 500_000)].copy()
vc2["raw_px15"] = (vc2["raw_cif_usd_per_kg"] * FOB).round(2)
vc2["proc_px15"] = (vc2["processed_cif_usd_per_kg"] * FOB).round(2)
vc2["uplift15"] = (vc2["gross_upgrading_uplift_cif_usd"] * FOB).round(0)
print(
    vc2[["period_year", "fragile_country", "commodity_group", "raw_share_of_value_pct", "raw_px15", "proc_px15", "processing_price_multiple", "uplift15"]]
    .sort_values(["period_year", "uplift15"], ascending=[False, False])
    .to_string(index=False)
)

print("\n=== 5. TOP DIVERSIFICATION TARGETS BY CORRIDOR ===")
for fc, cmd in [
    ("Afghanistan", "Grapes, dried (raisins)"),
    ("Afghanistan", "Saffron"),
    ("Afghanistan", "Almonds, shelled"),
    ("Afghanistan", "Cotton, not carded or combed"),
    ("Burkina Faso", "Cashew nuts, shelled"),
    ("Mali", "Cotton, not carded or combed"),
    ("Niger", "Sesame seeds"),
]:
    sub = (
        untapped[
            (untapped["fragile_country"] == fc)
            & (untapped["commodity_name"] == cmd)
            & (untapped["penetration_tier"] != "Established Corridor (>=2% Share)")
        ]
        .sort_values("untapped_opportunity_score", ascending=False)
        .head(4)
    )
    print(f"\n-- {fc} | {cmd} --")
    print(
        sub[["reporter_name", "penetration_tier", "avg_annual_global_import_cif", "global_buyer_cif_usd_per_kg", "price_premium_vs_current_pct", "untapped_opportunity_score"]]
        .to_string(index=False)
    )
