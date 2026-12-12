from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

PROCESSED_DIR = Path(__file__).resolve().parent / "data" / "processed"

st.set_page_config(
    page_title="Fragile Economy Agro-Trade Intelligence",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
    [data-testid="stMetricValue"] { font-size: 1.6rem; font-weight: 700; }
    .callout-box {
        background: rgba(28, 131, 225, 0.08);
        border-left: 4px solid #1C83E1;
        padding: 0.85rem 1rem;
        border-radius: 0.35rem;
        margin-bottom: 1rem;
        font-size: 0.93rem;
    }
    .warn-box {
        background: rgba(255, 165, 0, 0.10);
        border-left: 4px solid #F59E0B;
        padding: 0.85rem 1rem;
        border-radius: 0.35rem;
        margin-bottom: 1rem;
        font-size: 0.92rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def load_data() -> dict[str, pd.DataFrame]:
    untapped_path = PROCESSED_DIR / "untapped_markets.parquet"
    return {
        "summary": pd.read_parquet(PROCESSED_DIR / "mirror_summary.parquet"),
        "buyers": pd.read_parquet(PROCESSED_DIR / "bilateral_buyers.parquet"),
        "conc": pd.read_parquet(PROCESSED_DIR / "concentration_risk.parquet"),
        "vc": pd.read_parquet(PROCESSED_DIR / "value_chain_gap.parquet"),
        "intel": pd.read_parquet(PROCESSED_DIR / "buyer_intelligence.parquet"),
        "untapped": pd.read_parquet(untapped_path) if untapped_path.exists() else pd.DataFrame(),
    }


def fmt_usd(val: float) -> str:
    if pd.isna(val):
        return "N/A"
    if abs(val) >= 1e9:
        return f"${val / 1e9:.2f}B"
    if abs(val) >= 1e6:
        return f"${val / 1e6:.1f}M"
    if abs(val) >= 1e3:
        return f"${val / 1e3:.0f}K"
    return f"${val:,.0f}"


data = load_data()
summary_df = data["summary"]
buyers_df = data["buyers"]
conc_df = data["conc"]
vc_df = data["vc"]
intel_df = data["intel"]
untapped_df = data["untapped"]

# --- SIDEBAR FILTERS ---
st.sidebar.title("Control Panel")
st.sidebar.caption("UN Comtrade Global Mirror & Demand Engine (2019–2024)")

all_countries = sorted(summary_df["fragile_country"].dropna().unique().tolist())
selected_countries = st.sidebar.multiselect(
    "Fragile Economies",
    options=all_countries,
    default=all_countries,
)

all_years = sorted(summary_df["period_year"].dropna().astype(int).unique().tolist())
year_range = st.sidebar.select_slider(
    "Year Window",
    options=all_years,
    value=(min(all_years), max(all_years)),
)

all_commodities = sorted(summary_df["commodity_name"].dropna().unique().tolist())
selected_commodities = st.sidebar.multiselect(
    "HS6 Agricultural Commodities",
    options=all_commodities,
    default=all_commodities,
)

cif_fob_margin_pct = st.sidebar.slider(
    "CIF-to-FOB Logistics Margin (%)",
    min_value=5,
    max_value=30,
    value=15,
    step=1,
    help="IMF/WTO global benchmark is ~10%; landlocked & fragile economies typically incur 15%–25% freight/insurance spreads.",
)
fob_factor = 1.0 - (cif_fob_margin_pct / 100.0)

min_trade_filter = st.sidebar.number_input(
    "Min. Annual Flow Noise Filter (USD)",
    min_value=0,
    max_value=5_000_000,
    value=250_000,
    step=50_000,
    help="Filters out trivial re-export/noise records when analyzing concentration & unit prices.",
)

st.sidebar.markdown("---")
st.sidebar.markdown(
    f"**Active Methodology Settings**\n\n"
    f"- Mirror pull: **All reporting countries worldwide** (`reporterCode` omitted).\n"
    f"- Dynamic CIF→FOB factor: **{fob_factor:.2f}** ({cif_fob_margin_pct}% logistics spread).\n"
    f"- Unit values (`$/kg`): strictly **weight-matched** (`netWgt > 0`)."
)

# --- DYNAMICALLY APPLY CIF->FOB FACTOR ---
f_summary = summary_df[
    summary_df["fragile_country"].isin(selected_countries)
    & summary_df["period_year"].between(year_range[0], year_range[1])
    & summary_df["commodity_name"].isin(selected_commodities)
].copy()

f_summary["world_mirror_fob_est_usd"] = f_summary["world_mirror_cif_usd"] * fob_factor
f_summary["reconciled_export_usd"] = np.maximum(
    f_summary["direct_export_usd"], f_summary["world_mirror_fob_est_usd"]
)
f_summary["unreported_gap_usd"] = np.maximum(
    0.0, f_summary["world_mirror_fob_est_usd"] - f_summary["direct_export_usd"]
)
f_summary["reporting_gap_pct"] = np.where(
    f_summary["reconciled_export_usd"] > 0,
    (f_summary["unreported_gap_usd"] / f_summary["reconciled_export_usd"]) * 100.0,
    np.nan,
)
f_summary["implied_usd_per_kg"] = f_summary["implied_cif_usd_per_kg"] * fob_factor

f_buyers = buyers_df[
    buyers_df["fragile_country"].isin(selected_countries)
    & buyers_df["period_year"].between(year_range[0], year_range[1])
    & buyers_df["commodity_name"].isin(selected_commodities)
].copy()
f_buyers["buyer_fob_est_usd"] = f_buyers["buyer_import_cif_usd"] * fob_factor
f_buyers["buyer_usd_per_kg"] = f_buyers["buyer_cif_usd_per_kg"] * fob_factor

f_conc = conc_df[
    conc_df["fragile_country"].isin(selected_countries)
    & conc_df["period_year"].between(year_range[0], year_range[1])
    & conc_df["commodity_name"].isin(selected_commodities)
].copy()
f_conc["total_mirror_fob_usd"] = f_conc["total_mirror_cif_usd"] * fob_factor
f_conc = f_conc[f_conc["total_mirror_fob_usd"] >= min_trade_filter].copy()

# --- HEADER ---
st.title("Fragile Economy Agro-Trade & Value-Chain Intelligence")
st.caption(
    f"Global Mirror-Statistics & Market Discovery Engine (CIF→FOB margin: {cif_fob_margin_pct}%) | "
    "Afghanistan & Central Sahel (Mali, Burkina Faso, Niger)"
)

if f_summary.empty:
    st.warning("No records match your current sidebar filter selection.")
    st.stop()

# --- EXECUTIVE KPI BAR ---
total_reconciled = f_summary["reconciled_export_usd"].sum()
total_direct = f_summary["direct_export_usd"].sum()
total_mirror = f_summary["world_mirror_fob_est_usd"].sum()
total_unreported = f_summary["unreported_gap_usd"].sum()
blindspot_pct = (total_unreported / total_reconciled * 100.0) if total_reconciled > 0 else 0.0
weighted_hhi = (
    np.average(f_conc["hhi_score"], weights=f_conc["total_mirror_fob_usd"])
    if not f_conc.empty
    else np.nan
)
unique_global_buyers = f_buyers["reporterCode"].nunique()

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Reconciled Exports", fmt_usd(total_reconciled), help="Max(Direct, Global Mirror FOB) summed across selection.")
k2.metric(f"Global Mirror FOB ({100 - cif_fob_margin_pct}%)", fmt_usd(total_mirror))
k3.metric("Direct Reported", fmt_usd(total_direct))
k4.metric(
    "Unreported Trade Gap",
    f"{blindspot_pct:.1f}%",
    delta=f"{fmt_usd(total_unreported)} of reconciled",
    delta_color="inverse",
    help="Sum of cell-level unreported mirror gaps divided by total Reconciled Exports (consistent with row-level table).",
)
k5.metric(
    "Value-Weighted HHI",
    f"{weighted_hhi:,.0f}" if pd.notna(weighted_hhi) else "N/A",
    delta=f"{unique_global_buyers} global buyers",
    delta_color="off",
)

# --- TABS ---
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
    [
        "1. Mirror-Data & Gap",
        "2. Fragility (HHI)",
        "3. Value-Chain Simulator",
        "4. Active Corridors",
        "5. Untapped Global Markets",
        "6. Methodology & Export",
    ]
)

# ==============================================================================
# TAB 1: MIRROR-DATA & REPORTING GAP
# ==============================================================================
with tab1:
    st.markdown(
        '<div class="callout-box">'
        "<b>Why Mirror Data Matters in Fragile States:</b> National customs reporting frequently collapses during conflict "
        "(e.g., Afghanistan reported <b>$0</b> to UN Comtrade after 2019; Niger under-reported sesame exports by <b>99.9%</b>). "
        "Adjust the sidebar <b>CIF-to-FOB Logistics Margin</b> to stress-test landlocked transport cost assumptions (15%–25%)."
        "</div>",
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns([3, 2])
    with c1:
        ts_country = st.selectbox(
            "Inspect Country Time Series",
            options=["All Selected"] + sorted(f_summary["fragile_country"].unique().tolist()),
            key="ts_country",
        )
        ts_base = f_summary if ts_country == "All Selected" else f_summary[f_summary["fragile_country"] == ts_country]
        ts_agg = (
            ts_base.groupby("period_year", as_index=False)
            .agg(
                Direct_Reported=("direct_export_usd", "sum"),
                Global_Mirror_FOB=("world_mirror_fob_est_usd", "sum"),
            )
            .sort_values("period_year")
        )

        fig_ts = go.Figure()
        fig_ts.add_trace(
            go.Bar(
                x=ts_agg["period_year"],
                y=ts_agg["Direct_Reported"],
                name="Direct Reported Exports (USD)",
                marker_color="#64748B",
            )
        )
        fig_ts.add_trace(
            go.Bar(
                x=ts_agg["period_year"],
                y=ts_agg["Global_Mirror_FOB"],
                name=f"Global Mirror FOB Est. (-{cif_fob_margin_pct}% CIF)",
                marker_color="#0EA5E9",
            )
        )
        fig_ts.update_layout(
            title=f"Direct Reported vs. Global Mirror Exports ({ts_country})",
            barmode="group",
            xaxis_title="Year",
            yaxis_title="USD",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            height=420,
        )
        st.plotly_chart(fig_ts, use_container_width=True)

    with c2:
        country_gap = (
            f_summary.groupby("fragile_country", as_index=False)
            .agg(
                Direct_USD=("direct_export_usd", "sum"),
                Mirror_FOB_USD=("world_mirror_fob_est_usd", "sum"),
            )
            .sort_values("Mirror_FOB_USD", ascending=False)
        )
        fig_gap = px.bar(
            country_gap,
            x="fragile_country",
            y=["Direct_USD", "Mirror_FOB_USD"],
            barmode="group",
            title="Cumulative Direct vs. Mirror by Economy",
            labels={"value": "USD", "fragile_country": "Economy", "variable": "Series"},
            color_discrete_map={"Direct_USD": "#64748B", "Mirror_FOB_USD": "#0EA5E9"},
            height=420,
        )
        fig_gap.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
        st.plotly_chart(fig_gap, use_container_width=True)

    st.markdown(
        '<div class="warn-box">'
        "<b>Asymmetry Diagnostic:</b> When <i>Direct &gt; Mirror</i> (e.g., Burkina Faso raw cotton), exports transit via "
        "coastal West African ports (Côte d'Ivoire, Togo, Ghana), causing origin misattribution in destination customs, "
        "or key importing partners have not yet submitted latest-year returns to UN Comtrade."
        "</div>",
        unsafe_allow_html=True,
    )

    st.subheader("Commodity-Level Mirror Reconciliation Table")
    disp_cols = [
        "period_year",
        "fragile_country",
        "commodity_name",
        "direct_export_usd",
        "world_mirror_fob_est_usd",
        "unreported_gap_usd",
        "reporting_gap_pct",
        "active_buyer_countries",
        "implied_usd_per_kg",
        "wgt_coverage_pct",
    ]
    st.dataframe(
        f_summary.sort_values(["period_year", "world_mirror_fob_est_usd"], ascending=[False, False])[disp_cols],
        use_container_width=True,
        hide_index=True,
        column_config={
            "period_year": st.column_config.NumberColumn("Year", format="%d"),
            "direct_export_usd": st.column_config.NumberColumn("Direct Export (USD)", format="$%,.0f"),
            "world_mirror_fob_est_usd": st.column_config.NumberColumn("Global Mirror FOB (USD)", format="$%,.0f"),
            "unreported_gap_usd": st.column_config.NumberColumn("Unreported Gap (USD)", format="$%,.0f"),
            "reporting_gap_pct": st.column_config.NumberColumn("Blindspot (%)", format="%.1f%%"),
            "active_buyer_countries": st.column_config.NumberColumn("Buyers (#)", format="%d"),
            "implied_usd_per_kg": st.column_config.NumberColumn("Matched $/kg", format="$%.2f"),
            "wgt_coverage_pct": st.column_config.NumberColumn("Weight Cov. (%)", format="%.1f%%"),
        },
    )

# ==============================================================================
# TAB 2: CONCENTRATION & FRAGILITY (HHI)
# ==============================================================================
with tab2:
    st.markdown(
        '<div class="callout-box">'
        "<b>Single-Buyer Fragility (HHI):</b> A wide buyer count can still hide severe monopsony exposure. "
        "Herfindahl-Hirschman Index (0–10,000) above <b>2,500</b> signals high concentration; above <b>5,000</b> indicates "
        "extreme fragility where one border closure or tariff shock destabilizes rural livelihoods."
        "</div>",
        unsafe_allow_html=True,
    )

    if f_conc.empty:
        st.info("No flows exceed the minimum USD filter. Lower the sidebar noise filter to inspect smaller flows.")
    else:
        snap_year = st.selectbox(
            "Select Risk Snapshot Year",
            options=sorted(f_conc["period_year"].unique().tolist(), reverse=True),
            index=0,
        )
        snap_df = f_conc[f_conc["period_year"] == snap_year].copy()

        fig_hhi = px.scatter(
            snap_df,
            x="total_mirror_fob_usd",
            y="hhi_score",
            size="active_buyer_countries",
            color="risk_tier",
            hover_name="commodity_name",
            text="fragile_country",
            log_x=True,
            size_max=45,
            hover_data={
                "top1_buyer": True,
                "top1_share_pct": ":.1f",
                "active_buyer_countries": True,
                "total_mirror_fob_usd": ":$,.0f",
                "hhi_score": ":,.0f",
            },
            color_discrete_map={
                "Extreme Fragility (Single-Buyer Dominant)": "#DC2626",
                "High Concentration Risk": "#F97316",
                "Moderate Concentration": "#EAB308",
                "Diversified Market Base": "#16A34A",
            },
            title=f"Export Value vs. Buyer Concentration Risk (HHI) — {snap_year}",
            labels={
                "total_mirror_fob_usd": "Global Mirror Exports (USD, Log Scale)",
                "hhi_score": "Buyer Concentration HHI (0–10,000)",
                "risk_tier": "Fragility Tier",
            },
            height=480,
        )
        fig_hhi.add_hline(y=2500, line_dash="dot", line_color="#F97316", annotation_text="High Risk Threshold (2,500)")
        fig_hhi.add_hline(y=5000, line_dash="dash", line_color="#DC2626", annotation_text="Extreme Monopsony (5,000)")
        fig_hhi.update_traces(textposition="top center", textfont_size=10)
        st.plotly_chart(fig_hhi, use_container_width=True)

        st.subheader("Drilldown: Top Buyers Behind Concentration Score")
        dd_col1, dd_col2 = st.columns(2)
        with dd_col1:
            dd_country = st.selectbox("Economy", options=sorted(snap_df["fragile_country"].unique().tolist()), key="dd_c")
        with dd_col2:
            avail_cmds = sorted(snap_df[snap_df["fragile_country"] == dd_country]["commodity_name"].unique().tolist())
            dd_cmd = st.selectbox("Commodity", options=avail_cmds, key="dd_cmd")

        pair_buyers = (
            f_buyers[
                (f_buyers["period_year"] == snap_year)
                & (f_buyers["fragile_country"] == dd_country)
                & (f_buyers["commodity_name"] == dd_cmd)
            ]
            .sort_values("buyer_fob_est_usd", ascending=False)
            .head(12)
        )
        if not pair_buyers.empty:
            total_pair = pair_buyers["buyer_fob_est_usd"].sum()
            pair_buyers["share_pct"] = pair_buyers["buyer_fob_est_usd"] / total_pair * 100.0
            fig_bar = px.bar(
                pair_buyers,
                x="buyer_fob_est_usd",
                y="reporter_name",
                orientation="h",
                text=pair_buyers["share_pct"].map(lambda s: f"{s:.1f}%"),
                color="buyer_usd_per_kg",
                color_continuous_scale="Teal",
                title=f"Top Importing Partners: {dd_country} — {dd_cmd} ({snap_year})",
                labels={
                    "buyer_fob_est_usd": "Mirror FOB Value (USD)",
                    "reporter_name": "Importing Partner",
                    "buyer_usd_per_kg": "Matched $/kg",
                },
                height=390,
            )
            fig_bar.update_layout(yaxis=dict(categoryorder="total ascending"))
            st.plotly_chart(fig_bar, use_container_width=True)

# ==============================================================================
# TAB 3: VALUE-CHAIN UPGRADING SIMULATOR
# ==============================================================================
with tab3:
    st.markdown(
        '<div class="callout-box">'
        "<b>Escaping the Raw-Commodity Trap:</b> Exporting in-shell nuts forfeits domestic processing value and steep "
        "unit-price premiums. Sub-$500K re-export noise is filtered out; all unit prices use weight-matched records only."
        "</div>",
        unsafe_allow_html=True,
    )

    f_vc = vc_df[
        vc_df["fragile_country"].isin(selected_countries)
        & vc_df["period_year"].between(year_range[0], year_range[1])
    ].copy()
    f_vc["raw_fob_usd"] = f_vc["raw_cif_usd"] * fob_factor
    f_vc["processed_fob_usd"] = f_vc["processed_cif_usd"] * fob_factor
    f_vc["raw_usd_per_kg"] = (f_vc["raw_cif_usd_per_kg"] * fob_factor).round(2)
    f_vc["processed_usd_per_kg"] = (f_vc["processed_cif_usd_per_kg"] * fob_factor).round(2)
    f_vc["gross_upgrading_uplift_usd"] = (f_vc["gross_upgrading_uplift_cif_usd"] * fob_factor).round(0)
    f_vc = f_vc[f_vc["raw_fob_usd"] >= 500_000].copy()

    if f_vc.empty:
        st.info("No material (> $500K raw export) value-chain upgrading pairs in current filter selection.")
    else:
        col_l, col_r = st.columns([3, 2])
        with col_l:
            f_vc["pair_label"] = f_vc["fragile_country"] + " — " + f_vc["commodity_group"]
            fig_vc = px.bar(
                f_vc.sort_values(["period_year", "gross_upgrading_uplift_usd"], ascending=[True, False]),
                x="period_year",
                y=["raw_fob_usd", "processed_fob_usd"],
                facet_col="pair_label",
                barmode="stack",
                title="Raw (In-Shell) vs. Processed (Shelled) Export Value by Year",
                labels={"value": "Mirror FOB USD", "period_year": "Year", "variable": "Stage"},
                color_discrete_map={"raw_fob_usd": "#F59E0B", "processed_fob_usd": "#10B981"},
                height=420,
            )
            fig_vc.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.08, xanchor="right", x=1))
            st.plotly_chart(fig_vc, use_container_width=True)

        with col_r:
            st.subheader("MSME Processing Policy Simulator")
            sim_pairs = sorted(f_vc["pair_label"].unique().tolist())
            chosen_pair = st.selectbox("Target Corridor", options=sim_pairs)
            sub_pair = f_vc[f_vc["pair_label"] == chosen_pair].sort_values("period_year", ascending=False)
            latest_row = sub_pair.iloc[0]

            default_yield = float(latest_row["kernel_yield_assumption"])
            adoption_pct = st.slider(
                "Share of Raw Exports Processed Domestically (%)",
                min_value=10,
                max_value=100,
                value=50,
                step=5,
            )
            yield_pct = st.slider(
                "Domestic Shelling Kernel Recovery Yield (%)",
                min_value=18,
                max_value=45,
                value=int(round(default_yield * 100)),
                step=1,
            )

            raw_val = float(latest_row["raw_fob_usd"])
            raw_px = float(latest_row["raw_usd_per_kg"]) if pd.notna(latest_row["raw_usd_per_kg"]) else 1.0
            proc_px = float(latest_row["processed_usd_per_kg"]) if pd.notna(latest_row["processed_usd_per_kg"]) else 5.0
            est_raw_kg = raw_val / raw_px if raw_px > 0 else 0.0

            converted_kg = est_raw_kg * (adoption_pct / 100.0)
            upgraded_rev = converted_kg * (yield_pct / 100.0) * proc_px
            forgone_raw_rev = raw_val * (adoption_pct / 100.0)
            gross_uplift = upgraded_rev - forgone_raw_rev

            m1, m2 = st.columns(2)
            m1.metric("Raw FOB ($/kg)", f"${raw_px:.2f}")
            m2.metric("Shelled FOB ($/kg)", f"${proc_px:.2f}", delta=f"{proc_px / raw_px:.1f}x multiple")

            st.metric(
                f"Simulated Gross Incremental Export Value ({int(latest_row['period_year'])})",
                fmt_usd(max(0.0, gross_uplift)),
                delta=f"{(gross_uplift / forgone_raw_rev * 100):+.1f}% vs. raw export value" if forgone_raw_rev > 0 else None,
            )
            st.caption(
                f"Caveat: Reflects gross FOB export value uplift only — excludes domestic shelling CAPEX, "
                f"electricity/generator OPEX, labor, and SPS certification costs. "
                f"(Raw weight coverage: {latest_row['raw_wgt_coverage_pct']:.1f}%.)"
            )

        st.dataframe(
            f_vc[
                [
                    "period_year",
                    "fragile_country",
                    "commodity_group",
                    "raw_fob_usd",
                    "processed_fob_usd",
                    "raw_share_of_value_pct",
                    "raw_wgt_coverage_pct",
                    "raw_usd_per_kg",
                    "processed_usd_per_kg",
                    "processing_price_multiple",
                    "gross_upgrading_uplift_usd",
                ]
            ].sort_values(["period_year", "gross_upgrading_uplift_usd"], ascending=[False, False]),
            use_container_width=True,
            hide_index=True,
            column_config={
                "period_year": st.column_config.NumberColumn("Year", format="%d"),
                "raw_fob_usd": st.column_config.NumberColumn("Raw FOB (USD)", format="$%,.0f"),
                "processed_fob_usd": st.column_config.NumberColumn("Processed FOB (USD)", format="$%,.0f"),
                "raw_share_of_value_pct": st.column_config.NumberColumn("Raw Share (%)", format="%.1f%%"),
                "raw_wgt_coverage_pct": st.column_config.NumberColumn("Raw Wgt Cov.", format="%.1f%%"),
                "raw_usd_per_kg": st.column_config.NumberColumn("Raw $/kg", format="$%.2f"),
                "processed_usd_per_kg": st.column_config.NumberColumn("Processed $/kg", format="$%.2f"),
                "processing_price_multiple": st.column_config.NumberColumn("Price Multiple", format="%.2fx"),
                "gross_upgrading_uplift_usd": st.column_config.NumberColumn("100% Gross Uplift (USD)", format="$%,.0f"),
            },
        )

# ==============================================================================
# TAB 4: ACTIVE-CORRIDOR B2B PRIORITIZATION (REVEALED DEMAND)
# ==============================================================================
with tab4:
    st.markdown(
        '<div class="callout-box">'
        "<b>Active-Corridor B2B Prioritization (Revealed Demand):</b> Evaluates every destination market that has "
        "<i>actively imported</i> from the selected fragile economy (2019–2024), scoring corridors (0–100) by "
        "<b>recent 3-year volume (50%)</b>, <b>weight-matched unit price $/kg (30%)</b>, and <b>multi-year persistence (20%)</b>."
        "</div>",
        unsafe_allow_html=True,
    )

    f_intel = intel_df[
        intel_df["fragile_country"].isin(selected_countries)
        & intel_df["commodity_name"].isin(selected_commodities)
    ].copy()
    f_intel["total_fob_usd"] = f_intel["total_cif_usd"] * fob_factor
    f_intel["recent_3y_fob_usd"] = f_intel["recent_3y_cif_usd"] * fob_factor
    f_intel["weighted_usd_per_kg"] = f_intel["weighted_cif_usd_per_kg"] * fob_factor

    sel_c1, sel_c2 = st.columns(2)
    with sel_c1:
        b2b_country = st.selectbox("Origin Fragile Economy", options=sorted(f_intel["fragile_country"].unique().tolist()), key="b2b_c")
    with sel_c2:
        b2b_cmds = sorted(f_intel[f_intel["fragile_country"] == b2b_country]["commodity_name"].unique().tolist())
        b2b_cmd = st.selectbox("Target Commodity", options=b2b_cmds, key="b2b_cmd")

    target_buyers = f_intel[
        (f_intel["fragile_country"] == b2b_country) & (f_intel["commodity_name"] == b2b_cmd)
    ].sort_values("market_attractiveness_score", ascending=False)

    map_df = target_buyers[target_buyers["reporter_iso3"].notna()].copy()
    if not map_df.empty:
        fig_map = px.choropleth(
            map_df,
            locations="reporter_iso3",
            color="market_attractiveness_score",
            hover_name="reporter_name",
            hover_data={
                "reporter_iso3": False,
                "total_fob_usd": ":$,.0f",
                "recent_3y_fob_usd": ":$,.0f",
                "weighted_usd_per_kg": ":$.2f",
                "active_years": True,
                "market_attractiveness_score": ":.1f",
            },
            color_continuous_scale="YlGnBu",
            title=f"Active Global Importing Corridors & B2B Priority Score: {b2b_country} — {b2b_cmd}",
            labels={"market_attractiveness_score": "Corridor Score (0–100)"},
            height=460,
        )
        fig_map.update_layout(margin=dict(l=0, r=0, t=45, b=0))
        st.plotly_chart(fig_map, use_container_width=True)

    st.subheader(f"Active Importing Corridors ({len(target_buyers)} Countries Worldwide)")
    st.dataframe(
        target_buyers[
            [
                "reporter_name",
                "market_attractiveness_score",
                "recent_3y_fob_usd",
                "total_fob_usd",
                "weighted_usd_per_kg",
                "wgt_coverage_pct",
                "active_years",
                "last_active_year",
            ]
        ],
        use_container_width=True,
        hide_index=True,
        column_config={
            "reporter_name": "Importing Partner",
            "market_attractiveness_score": st.column_config.ProgressColumn("Corridor Score", min_value=0, max_value=100, format="%.1f"),
            "recent_3y_fob_usd": st.column_config.NumberColumn("Recent 3Y FOB (USD)", format="$%,.0f"),
            "total_fob_usd": st.column_config.NumberColumn("2019–2024 Total FOB", format="$%,.0f"),
            "weighted_usd_per_kg": st.column_config.NumberColumn("Matched $/kg", format="$%.2f"),
            "wgt_coverage_pct": st.column_config.NumberColumn("Wgt Cov.", format="%.0f%%"),
            "active_years": st.column_config.NumberColumn("Active Years", format="%d"),
            "last_active_year": st.column_config.NumberColumn("Last Active", format="%d"),
        },
    )

# ==============================================================================
# TAB 5: UNTAPPED GLOBAL MARKETS (WHITESPACE DISCOVERY)
# ==============================================================================
with tab5:
    st.markdown(
        '<div class="callout-box">'
        "<b>Untapped Global Market Discovery (2022–2024 Global Demand vs. Bilateral Penetration):</b> "
        "Identifies major global importing countries (&ge;$1M/yr) where the fragile economy currently has "
        "<b>0% share (Untapped Whitespace)</b> or <b>&lt;2% share (Under-Penetrated — customs entry already proven)</b>. "
        "Markets above the horizontal dashed line pay higher global unit prices than the fragile economy's current average."
        "</div>",
        unsafe_allow_html=True,
    )

    if untapped_df.empty:
        st.warning("Run `python -m src.fetch_global_demand && python -m src.untapped_markets` to populate this module.")
    else:
        f_un = untapped_df[
            untapped_df["fragile_country"].isin(selected_countries)
            & untapped_df["commodity_name"].isin(selected_commodities)
        ].copy()

        if f_un.empty:
            st.info("No export corridors above the $2.5M 3-year materiality threshold (2022–2024) match the current sidebar filters.")
        else:
            u1, u2, u3 = st.columns([2, 2, 2])
            with u1:
                un_country = st.selectbox(
                    "Origin Fragile Economy",
                    options=sorted(f_un["fragile_country"].unique().tolist()),
                    key="un_c",
                )
            with u2:
                un_cmds = sorted(f_un[f_un["fragile_country"] == un_country]["commodity_name"].unique().tolist())
                un_cmd = st.selectbox("Active Export Commodity", options=un_cmds, key="un_cmd")
            with u3:
                tier_options = [
                    "Untapped Whitespace (0% Share)",
                    "Under-Penetrated (<2% Share)",
                    "Established Corridor (>=2% Share)",
                ]
                chosen_tiers = st.multiselect(
                    "Market Penetration Tier",
                    options=tier_options,
                    default=["Untapped Whitespace (0% Share)", "Under-Penetrated (<2% Share)"],
                )

            sub_un = f_un[
                (f_un["fragile_country"] == un_country)
                & (f_un["commodity_name"] == un_cmd)
                & (f_un["penetration_tier"].isin(chosen_tiers))
            ].sort_values("untapped_opportunity_score", ascending=False)

            if sub_un.empty:
                st.info("No markets match the selected penetration tiers.")
            else:
                curr_avg_cif_px = sub_un["fragile_current_avg_cif_usd_per_kg"].dropna()
                ref_px = float(curr_avg_cif_px.iloc[0]) if not curr_avg_cif_px.empty else np.nan

                # Cap extreme price outliers (> 97th pct) purely for scatter readability while keeping full table intact
                plot_df = sub_un[sub_un["global_buyer_cif_usd_per_kg"].notna()].copy()
                if not plot_df.empty:
                    p97 = float(plot_df["global_buyer_cif_usd_per_kg"].quantile(0.97))
                    plot_df = plot_df[plot_df["global_buyer_cif_usd_per_kg"] <= max(p97 * 1.15, (ref_px * 3 if pd.notna(ref_px) else p97))]

                    fig_un = px.scatter(
                        plot_df,
                        x="avg_annual_global_import_cif",
                        y="global_buyer_cif_usd_per_kg",
                        color="penetration_tier",
                        size="untapped_opportunity_score",
                        hover_name="reporter_name",
                        text=np.where(plot_df["untapped_opportunity_score"] >= plot_df["untapped_opportunity_score"].nlargest(12).min(), plot_df["reporter_name"], ""),
                        log_x=True,
                        size_max=28,
                        hover_data={
                            "avg_annual_global_import_cif": ":$,.0f",
                            "avg_annual_from_fragile_cif": ":$,.0f",
                            "fragile_share_pct": ":.2f",
                            "global_buyer_cif_usd_per_kg": ":$.2f",
                            "price_premium_vs_current_pct": ":+.1f",
                            "untapped_opportunity_score": ":.1f",
                        },
                        color_discrete_map={
                            "Untapped Whitespace (0% Share)": "#2563EB",
                            "Under-Penetrated (<2% Share)": "#10B981",
                            "Established Corridor (>=2% Share)": "#94A3B8",
                        },
                        title=f"Global Demand Scale vs. Willingness-to-Pay ($/kg): {un_country} — {un_cmd}",
                        labels={
                            "avg_annual_global_import_cif": "Avg. Annual Global Imports (USD CIF, Log Scale)",
                            "global_buyer_cif_usd_per_kg": "Importer's Global Avg. Price Paid ($/kg CIF)",
                            "penetration_tier": "Penetration Tier",
                        },
                        height=470,
                    )
                    if pd.notna(ref_px):
                        fig_un.add_hline(
                            y=ref_px,
                            line_dash="dash",
                            line_color="#DC2626",
                            annotation_text=f"{un_country} Current Avg. CIF: ${ref_px:.2f}/kg",
                        )
                    fig_un.update_traces(textposition="top center", textfont_size=10)
                    st.plotly_chart(fig_un, use_container_width=True)

                st.markdown(
                    '<div class="warn-box">'
                    "<b>Market-Access Caveat:</b> Untapped demand identifies <i>theoretical demand headroom</i> (scale &amp; price realization). "
                    "Actual B2B entry into high-premium markets (e.g., EU, Japan, GCC) requires overcoming SPS/phytosanitary limits "
                    "(such as aflatoxin testing on dried fruit &amp; nuts), MFN/preferential tariffs, banking/letter-of-credit friction, and <b>transit-port origin masking</b> (e.g., landlocked Sahel raw cashews shipped via Abidjan/Tema are often booked under coastal transit countries in Asian customs)."
                    "</div>",
                    unsafe_allow_html=True,
                )

                st.subheader(f"Top Diversification Targets ({len(sub_un)} Global Markets >= $1M/yr)")
                st.dataframe(
                    sub_un[
                        [
                            "reporter_name",
                            "penetration_tier",
                            "untapped_opportunity_score",
                            "avg_annual_global_import_cif",
                            "avg_annual_from_fragile_cif",
                            "fragile_share_pct",
                            "global_buyer_cif_usd_per_kg",
                            "price_premium_vs_current_pct",
                            "illustrative_1pct_capture_cif_usd",
                        ]
                    ],
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "reporter_name": "Target Global Importer",
                        "penetration_tier": "Tier",
                        "untapped_opportunity_score": st.column_config.ProgressColumn("Opp. Score", min_value=0, max_value=100, format="%.1f"),
                        "avg_annual_global_import_cif": st.column_config.NumberColumn("Avg. Global Imports/Yr", format="$%,.0f"),
                        "avg_annual_from_fragile_cif": st.column_config.NumberColumn(f"From {un_country}/Yr", format="$%,.0f"),
                        "fragile_share_pct": st.column_config.NumberColumn("Current Share", format="%.2f%%"),
                        "global_buyer_cif_usd_per_kg": st.column_config.NumberColumn("Market $/kg (CIF)", format="$%.2f"),
                        "price_premium_vs_current_pct": st.column_config.NumberColumn("vs. Current $/kg", format="%+.1f%%"),
                        "illustrative_1pct_capture_cif_usd": st.column_config.NumberColumn("1% Share Value/Yr", format="$%,.0f"),
                    },
                )

# ==============================================================================
# TAB 6: METHODOLOGY & DATA EXPORT
# ==============================================================================
with tab6:
    st.subheader("Data Engineering & Mirror-Statistics Methodology")
    st.markdown(
        f"""
        1. **Source:** Official bilateral and global merchandise trade flows retrieved programmatically from the **UN Comtrade Public API v1** (HS6 classification, annual frequency, 2019–2024).
        2. **Complete Global Mirror Pull:** Mirror queries omit `reporterCode` and filter strictly on `partnerCode = target_fragile_economy`, `flowCode = M` (Imports), `partner2Code = 0`, `motCode = 0`, and `customsCode = C00`. Aggregate regional reporters (e.g., EU-97, World-0) are excluded via UN's official `Reporters.json` `isGroup` flag to prevent double counting.
        3. **Landlocked CIF-to-FOB Sensitivity:** Because Afghanistan, Mali, Burkina Faso, and Niger are all landlocked economies facing elevated freight and conflict-insurance spreads, the sidebar allows dynamic sensitivity testing from **5% to 30%** (default **15%** vs. IMF/WTO ~10% global average; currently active: **{cif_fob_margin_pct}%**).
        4. **Weight-Matched Unit Values (`$/kg`):** Implied unit prices are calculated strictly on records where **both** USD value and physical net weight (`netWgt > 0`) are reported, preventing missing-weight filings from inflating `$/kg` estimates. Audit check confirmed **99.2%–100.0%** weight coverage across all material corridors.
        5. **Year-Aligned Untapped Market Discovery & Materiality Threshold:** Global import demand (`partnerCode = 0`, 2022–2024) is joined with bilateral mirror imports on the exact same `(period_year, reporterCode)` pairs before annualizing, neutralizing 2024 late-reporter bias. An objective volume-based **Materiality Threshold (`>= $2.5M` 3-year mirror CIF)** is applied in Tab 5 so sub-scale re-exports and HS classification anomalies (such as West African `0802` nut records clearing at ~1/3 of global sweet-almond prices despite FAOSTAT entries) do not skew B2B price-premium rankings; all flows remain fully preserved in Tab 1 and raw/processed exports.
        6. **Scope & Known Limitations:**
           - **Lower-Bound Mirror Estimate:** Mirror totals represent a conservative lower bound where regional neighbors or late-reporting states have not yet submitted 2024 returns.
           - **Reconciled Upper-Envelope Bias:** `Reconciled Exports` takes `max(Direct, Mirror FOB)` at each country–commodity–year cell. While useful as an operational benchmark when reporting regimes invert (e.g., transit-port masking), taking cell-level maxima introduces systematic upward bias under valuation noise or cross-year shipment timing lags; pure Mirror FOB should be read as the conservative lower bound.
           - **Gross vs. Net Upgrading Value:** Tab 3 estimates *gross incremental FOB export value* from domestic shelling and excludes processing CAPEX, energy/generator OPEX, labor, and SPS certification costs.
           - **Demand Headroom vs. Market Access:** Tab 5 highlights theoretical demand headroom and unit-price premiums; actual entry requires resolving SPS compliance (e.g., aflatoxin limits), tariffs, and trade-finance barriers. In addition, raw demand scores are purely economic and do not filter for bilateral diplomatic relations, sanctions, or trade-corridor politics; operational B2B targeting requires an explicit geopolitical accessibility overlay.
        """
    )

    st.subheader("Download Cleaned Analytical Datasets")
    d1, d2, d3, d4 = st.columns(4)
    d1.download_button(
        "Mirror Summary (CSV)",
        data=f_summary.to_csv(index=False).encode("utf-8"),
        file_name="mirror_summary.csv",
        mime="text/csv",
    )
    d2.download_button(
        "HHI Fragility (CSV)",
        data=f_conc.to_csv(index=False).encode("utf-8"),
        file_name="concentration_risk.csv",
        mime="text/csv",
    )
    d3.download_button(
        "Active Corridors (CSV)",
        data=f_intel.to_csv(index=False).encode("utf-8"),
        file_name="active_corridor_b2b.csv",
        mime="text/csv",
    )
    if not untapped_df.empty:
        d4.download_button(
            "Untapped Markets (CSV)",
            data=untapped_df.to_csv(index=False).encode("utf-8"),
            file_name="untapped_global_markets.csv",
            mime="text/csv",
        )
