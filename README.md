# Fragile Economy Agro-Trade & Value-Chain Intelligence Engine

An end-to-end Python data engineering pipeline and interactive **Streamlit** decision-support tool built to diagnose agricultural trade resilience, customs reporting blindspots, single-buyer fragility, value-chain upgrading gaps, and untapped global B2B markets across **Afghanistan** and the **Central Sahel (Mali, Burkina Faso, Niger)** from **2019 to 2024**.

> **Live Interactive Dashboard:** [Launch Live Dashboard](https://fragile-agro-trade-intel-2kdzkxhkf6usmdxr4frssz.streamlit.app/)

---

## Core Analytical Modules

1. **Global Mirror-Statistics Engine (`src/fetch_comtrade.py`, `src/mirror_engine.py`)**
   - Programmatically pulls official HS6 annual trade flows from the **UN Comtrade Public API v1**.
   - Reconstructs true exports by omitting `reporterCode` on partner import queries (`flowCode=M`, `partnerCode=target_fragile_economy`), capturing **all reporting countries worldwide** rather than a pre-selected partner subset.
   - Enforces strict total-trade filtering (`partner2Code=0`, `motCode=0`, `customsCode=C00`) and excludes regional blocks (e.g., EU-97, World-0) via UN's `Reporters.json` `isGroup` flag to prevent double counting.
   - Supports dynamic **CIF-to-FOB logistics sensitivity (5%-30%; default 15%)** tailored for landlocked fragile economies and enforces **weight-matched unit pricing (`netWgt > 0`)** with explicit weight-coverage auditing (99.2%-100.0% across material corridors).

2. **Buyer Concentration & Monopsony Fragility (`src/value_chain_metrics.py`)**
   - Computes the **Herfindahl-Hirschman Index (HHI, 0-10,000)** and Top-1 / Top-3 destination shares per economy, commodity, and year to distinguish diversified value chains from single-buyer bottlenecks.

3. **Raw-vs.-Processed Value-Chain Upgrading Simulator (`src/value_chain_metrics.py`, `app.py`)**
   - Compares weight-matched FOB unit values (`$/kg`) between in-shell and shelled nut pairs (Almonds `080211`/`080212` and Cashews `080131`/`080132`).
   - Interactive MSME policy simulator quantifying **gross incremental FOB export value** under user-defined domestic processing adoption and shelling kernel-recovery yield assumptions (explicitly excluding CAPEX, energy/generator OPEX, labor, and SPS compliance costs).

4. **Active-Corridor B2B Prioritization & Untapped Global Market Discovery (`src/untapped_markets.py`)**
   - Scores active importing corridors (0-100) by recent 3-year volume, realized `$/kg`, and multi-year persistence.
   - Joins **2022-2024 global import demand (`partnerCode=0`)** with bilateral mirror imports on exact `(period_year, reporterCode)` pairs to neutralize 2024 late-reporter bias, applying an objective **$2.5M 3-year mirror CIF materiality threshold** to separate Untapped Whitespace (`0%` share) from Under-Penetrated (`<2%` share) markets.

---

## Methodological Caveats & Scope Boundaries

- **Lower-Bound Mirror Estimate:** Mirror totals represent a conservative lower bound where regional neighbors or late-reporting states have not yet submitted 2024 filings.
- **Reconciled Upper-Envelope Caveat:** Where `Reconciled Exports` is shown (`max(Direct, Mirror FOB)` per country–commodity–year cell), taking cell-level maxima systematically biases aggregate sums upward under valuation noise or year-end shipment timing lags; pure Global Mirror FOB remains the conservative lower bound.
- **Landlocked Transit-Port Origin Masking:** Exports from landlocked economies transiting coastal hubs (e.g., Abidjan, Tema, Lomé, or Dubai/Karachi) can be attributed to transit countries in destination customs, creating `Direct > Mirror` discrepancies or apparent `0%` direct share in major Asian hubs.
- **Materiality & HS Classification Hygiene:** Tab 5 applies an objective `$2.5M` 3-year mirror CIF threshold so sub-scale re-exports and HS classification anomalies (such as West African `0802` nut shipments clearing at ~1/3 of global sweet-almond prices) do not distort B2B price-premium rankings; all flows remain intact in Tab 1 and CSV exports.
- **Geopolitical & Diplomatic Accessibility:** Raw untapped-demand scores reflect purely economic demand headroom (scale and `$/kg`) and do not filter for bilateral diplomatic relations, sanctions, or trade embargoes. Operational B2B targeting must overlay a geopolitical feasibility screen alongside SPS (e.g., aflatoxin limits), tariff, and trade-finance checks.

---

## Repository Structure

```text
fragile-agro-trade-intel/
├── app.py                        # 6-tab interactive Streamlit Web App
├── requirements.txt
├── data/
│   ├── raw/                      # UN Comtrade raw Parquet pulls & Reporters reference
│   └── processed/                # Cleaned Parquet analytical tables (deployed with app)
├── src/
│   ├── config.py                 # M49 country codes, HS6 commodity pairs, parameters
│   ├── fetch_comtrade.py         # Global bilateral & direct UN Comtrade API puller
│   ├── mirror_engine.py          # CIF/FOB reconciliation & weight-matched $/kg engine
│   ├── value_chain_metrics.py    # HHI fragility, value-chain gap, active-corridor scoring
│   ├── fetch_global_demand.py    # Worldwide HS6 import demand puller (2022-2024)
│   └── untapped_markets.py       # Year-aligned whitespace & under-penetrated market discovery
└── report/                       # Applied Policy Brief (Writing Sample)
```

---

## Quick Start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Launch interactive dashboard using pre-cleaned Parquet datasets
streamlit run app.py

# (Optional) Refresh all datasets live from UN Comtrade Public API v1
python -m src.fetch_comtrade
python -m src.mirror_engine
python -m src.value_chain_metrics
python -m src.fetch_global_demand
python -m src.untapped_markets
```
