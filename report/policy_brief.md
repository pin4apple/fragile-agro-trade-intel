# Reconstructing Invisible Trade: Mirror-Statistics Diagnostics of Agricultural Value-Chain Fragility and Diversification in Afghanistan and the Central Sahel (2019–2024)

**Author:** Emir Yasin Kılıç — B.A. Candidate in International Trade, Boğaziçi University  
**Interactive Market Intelligence Tool:** [Live Streamlit Dashboard](https://fragile-agro-trade-intel-2kdzkxhkf6usmdxr4frssz.streamlit.app/) | **Code & Reproducible Data:** [GitHub Repository](https://github.com/pin4apple/fragile-agro-trade-intel)

---

### Executive Summary

Designing private-sector resilience and agricultural value-chain interventions in conflict-affected economies faces a foundational data bottleneck: national customs reporting routinely breaks down precisely when empirical trade intelligence is most needed. Using an automated Python pipeline querying the **UN Comtrade Public API v1** across all reporting countries worldwide (2019–2024), this brief reconstructs bilateral agricultural trade flows for **Afghanistan** and the **Central Sahel (Mali, Burkina Faso, Niger)** across eight strategic HS6 value chains—almonds (in-shell and shelled), cashews (in-shell and shelled), raisins, saffron, sesame seeds, and raw cotton.

Applying a landlocked **15% CIF-to-FOB logistics baseline** (with interactive 5%–30% sensitivity testing) and strict weight-matched unit valuation, four policy-relevant findings emerge:

1. **Severe Customs Blindspots:** Across 2019–2024, Afghanistan’s direct UN Comtrade export reporting collapsed to **$0 after 2019**, masking **$1.88 billion** in reconstructed mirror exports (**90.9% reporting gap**, reaching **$388.4 million** in 2024 alone). Niger officially reported just **$1.78 million** across tracked commodities over six years against **$1.75 billion** in global mirror imports (**99.9% gap**).
2. **Acute Monopsony Fragility:** Even high-volume export sectors face extreme single-buyer dependency. In 2024, **99.4%** of Afghanistan’s raw cotton (`$192.2M`, **HHI = 9,877**) went to Pakistan, **99.6%** of Burkina Faso’s raw cashew (`$63.3M`, **HHI = 9,913**) went to India, and **89.8%** of Niger’s sesame (`$487.0M`, **HHI = 8,117**) went to China. Even Afghanistan’s widely traded raisins (45 buyer countries) exhibit high concentration (**HHI = 4,512**, India at **66.1%**).
3. **Value-Chain Upgrading Potential vs. Margin Compression:** Burkina Faso exported **72.0%–81.8%** of its cashew value in-shell during 2023–2024 at a **4.9x–6.2x** unit-price discount relative to shelled kernels, implying **$10.4 million–$29.5 million** in annual gross export upgrading headroom. Conversely, Mali’s 2024 cashew corridor reveals negative gross shelling margins (`$1.00/kg` raw vs. `$3.71/kg` shelled at 24% recovery yield), underscoring that processing investments require cost and quality competitiveness rather than blanket subsidies.
4. **Actionable B2B Diversification Corridors:** Matching 2022–2024 global import demand against bilateral penetration identifies high-premium, already-proven ("under-penetrated `<2%` share") entry corridors—most notably **Japan (+55.1% price premium)** and **France (+30.0%)** for Afghan raisins, **France (+5.0%)** and **Switzerland (+17.4%)** for Afghan shelled almonds, and **Spain (+14.8%)** and **France (+7.4%)** for Burkinabé shelled cashews.

---

### 1. Data Architecture & Mirror-Statistics Methodology

Standard trade diagnostics rely on exporter-filed records (`flowCode = X`), which fail in fragile settings due to conflict disruptions, informal cross-border trade, and institutional under-reporting. To overcome this, the accompanying open-source engine implements a four-stage reconciliation pipeline:

* **Complete Global Mirror Pull:** Rather than pre-selecting a narrow set of trade partners, import queries omit `reporterCode` and pull `flowCode = M` for `partnerCode = target_fragile_economy` across **all 256 UN Comtrade reporting entities**. Total-trade filters (`partner2Code = 0`, `motCode = 0`, `customsCode = C00`) and UN `Reporters.json` (`isGroup = False`) remove regional aggregates (e.g., EU-97, World-0) and multi-modal duplicates, yielding **1,598 cleaned bilateral records** (2019–2024).
* **Landlocked CIF-to-FOB Adjustment:** Partner imports are valued CIF (Cost, Insurance, Freight). While the IMF/WTO global benchmark is ~10%, all four target economies are landlocked and face elevated transport and conflict-insurance spreads. This brief adopts a **15% CIF-to-FOB deduction (`0.85`)** as baseline; the interactive dashboard allows real-time sensitivity checks across **5%–30%**.
* **Weight-Matched Unit Valuation (`$/kg`):** To prevent partner filings with missing net weights from inflating unit prices, all `$/kg` metrics are computed strictly on records reporting both positive USD value and positive physical mass (`netWgt > 0`). An automated audit verified **99.2%–100.0% weight coverage** across all material corridors (`>=$500K`).
* **Year-Aligned Untapped Market Discovery:** Global HS6 import demand (`partnerCode = 0`, 2022–2024; 3,540 country-commodity records) is joined with bilateral mirror imports on identical `(period_year, reporterCode)` pairs prior to annualization, neutralizing 2024 late-reporter bias. An objective **$2.5 million 3-year mirror CIF materiality threshold** filters out sub-scale re-exports and HS classification anomalies (such as West African `0802` nut records clearing at roughly one-third of global sweet-almond prices) without dropping them from raw datasets.

---

### 2. Empirical Findings

#### A. Reconciling Customs Blindspots and Landlocked Asymmetries

| Fragile Economy | Direct Reported Exports (2019–2024) | Reconstructed Global Mirror FOB (-15% CIF) | Unreported Trade Gap (USD) | Reporting Blindspot (%) | Dominant Diagnostic Pattern |
| :--- | ---: | ---: | ---: | ---: | :--- |
| **Afghanistan** | $171.2M | $1,884.0M | $1,712.8M | **90.9%** | Complete post-2019 UN reporting blackout ($0 direct, 2020–2024) |
| **Niger** | $1.8M | $1,754.5M | $1,752.7M | **99.9%** | Near-total omission of sesame boom ($487.0M mirror in 2024 alone) |
| **Mali** | $295.6M | $790.4M | $494.8M | **62.6%** | Intermittent cotton & sesame reporting gaps |
| **Burkina Faso** | $3,169.0M | $1,136.6M | $0.0M | **0.0%*** | *Direct > Mirror:* Coastal transit-port origin masking (Abidjan/Tema/Lomé) |

Two asymmetric realities stand out for UNDP Country Offices. First, relying on national filings in Afghanistan or Niger leads to a near-total underestimation of active private-sector agricultural capacity: Afghanistan’s mirror exports across these eight commodities actually **expanded from $234.2M (2019) to $388.4M (2024)** despite complete reporting absence after 2019. Second, Burkina Faso’s `Direct > Mirror` inversion (`$3.17B` direct vs. `$1.14B` mirror) exposes a structural feature of landlocked West African trade: raw cotton and cashew shipments consolidated through coastal ports (Côte d'Ivoire, Togo, Ghana) are frequently recorded under transit-country origin in destination customs.

#### B. Buyer Concentration and Monopsony Fragility (2024)

Export resilience depends not on headline buyer count alone, but on market-share dispersion measured via the **Herfindahl-Hirschman Index (HHI, 0–10,000)**.

| Economy & Commodity (2024) | Mirror FOB (-15% CIF) | Active Buyers | HHI Score | Top-1 Buyer (Share) | Top-3 Share | Fragility Tier |
| :--- | ---: | ---: | ---: | :--- | ---: | :--- |
| **Burkina Faso — Raw Cashew (`080131`)** | $63.3M | 7 | **9,913** | India (99.6%) | 100.0% | Extreme Monopsony |
| **Afghanistan — Raw Cotton (`520100`)** | $192.2M | 6 | **9,877** | Pakistan (99.4%) | 100.0% | Extreme Monopsony |
| **Niger — Sesame Seeds (`120740`)** | $487.0M | 15 | **8,117** | China (89.8%) | 99.4% | Extreme Monopsony |
| **Mali — Raw Cotton (`520100`)** | $138.9M | 16 | **7,230** | India (84.8%) | 91.7% | Extreme Monopsony |
| **Afghanistan — Shelled Almonds (`080212`)** | $22.4M | 27 | **5,222** | India (71.3%) | 85.7% | Extreme Monopsony |
| **Afghanistan — Raisins (`080620`)** | $110.6M | 45 | **4,512** | India (66.1%) | 81.0% | High Concentration |
| **Afghanistan — Saffron (`091020`)** | $50.9M | 32 | **3,900** | India (56.5%) | 87.8% | High Concentration |
| **Burkina Faso — Sesame (`120740`)** | $69.8M | 18 | **3,243** | Japan (48.2%) | 87.4% | High Concentration |

Notably, **every single top-10 agricultural corridor exceeds the 2,500 high-concentration threshold**, and five surpass 5,000. Afghanistan’s raisin sector illustrates why buyer-count metrics deceive: 45 countries import Afghan raisins, yet a single policy or transit disruption with India threatens two-thirds of export revenues.

#### C. Value-Chain Upgrading Potential vs. Real-World Margin Compression

Comparing raw in-shell exports against shelled kernels (assuming standard physical recovery yields of **24% for cashews** and **35% for almonds**) reveals divergent value-chain realities:

* **High Upgrading Headroom — Burkina Faso Cashews:** Raw in-shell nuts accounted for **72.0% (2023)** and **81.8% (2024)** of Burkina Faso’s mirror cashew value. Shelled kernels realized **$5.80/kg** in 2023 (**6.24x** raw `$0.93/kg`) and **$4.73/kg** in 2024 (**4.85x** raw `$0.97/kg`), corresponding to **$29.5M (2023)** and **$10.4M (2024)** in gross incremental export value under full domestic processing.
* **Margin Compression Warning — Mali Cashews (2024):** While Mali realized a **6.53x** processing multiple in 2023 (`$0.74/kg` raw vs. `$4.82/kg` shelled; `$534K` gross uplift), rising raw nut prices (`$1.00/kg`) combined with weaker shelled realization (`$3.71/kg`) erased gross shelling margins in 2024 (`$3.71 x 0.24 = $0.89 < $1.00`). Domestic MSME processors cannot survive raw-input spikes unless supported by quality grading, reliable power, and access to premium European buyers.
* **Already-Upgraded Benchmark — Afghanistan Almonds:** Unlike Sahel cashews, **81.6%** of Afghanistan’s 2024 almond value is already exported shelled (`$4.36/kg` vs. `$1.40/kg` in-shell), leaving modest domestic shelling headroom (`$476K`) and shifting the priority from basic shelling toward SPS compliance and market diversification away from India (`71.3%` share).

#### D. High-Priority B2B Diversification Corridors (2022–2024)

Cross-referencing global import demand (`>=$1M/yr`) with bilateral penetration highlights immediate "low-friction" targets—particularly **Under-Penetrated (`<2%` share)** markets where customs clearance is already demonstrated:

* **Afghanistan — Raisins (`080620`):** **Japan** (`$88.1M/yr`, `$3.09/kg` CIF, **+55.1%** above Afghanistan’s current average, `<2%` share), **France** (`$62.5M/yr`, `$2.59/kg`, **+30.0%**), and the **United Kingdom** (`$180.0M/yr`, `$2.31/kg`, **+15.6%**).
* **Afghanistan — Shelled Almonds (`080212`):** **France** (`$244.8M/yr`, `$5.53/kg`, **+5.0%**, `<2%` share), **Switzerland** (`$64.9M/yr`, `$6.18/kg`, **+17.4%**), and **Austria** (`$28.7M/yr`, `$6.67/kg`, **+26.8%**).
* **Burkina Faso — Shelled Cashews (`080132`):** **Spain** (`$108.7M/yr`, `$7.47/kg`, **+14.8%**, `<2%` share), **France** (`$127.5M/yr`, `$6.98/kg`, **+7.4%**), and **Switzerland** (`$29.5M/yr`, `$8.32/kg`, **+27.9%**).
* **Niger — Sesame Seeds (`120740`):** **United States** (`$90.7M/yr`, `$2.73/kg`, **+70.8%**, `0%` share) and **Egypt** (`$93.4M/yr`, `$2.39/kg`, **+49.4%**, `0%` share) offer major diversification away from 89.8% China dependence.

---

### 3. Policy Recommendations for Private-Sector Resilience

1. **Institutionalize Automated Mirror-Data Monitoring:** Development partners and Country Offices operating in fragile contexts should deploy automated global mirror dashboards as a baseline monitoring layer, preventing conflict-driven reporting blackouts from distorting sectoral funding allocations.
2. **Pair Domestic Processing Grants with Cost & Energy Interventions:** As Mali’s 2024 cashew margin compression demonstrates, financing shelling equipment alone is insufficient. MSME resilience programs must pair processing CAPEX with decentralized solar/energy access for agro-industrial parks, working-capital credit lines (including Islamic finance instruments), and direct contracts with premium buyers to protect processor margins.
3. **Prioritize "Under-Penetrated" Corridors for B2B Matchmaking & SPS Upgrades:** Rather than targeting zero-share markets blindly, trade facilitation programs should focus initial B2B matchmaking and phytosanitary/aflatoxin laboratory certification on `<2%` share markets (e.g., Japan/France for Afghan dried fruits; Spain/France for Burkinabé shelled cashews), where bilateral trade pathways are already operational and unit-price premiums of **7%–55%** can finance compliance costs.

---

### 4. Methodological Caveats & Analytical Boundaries

* **Conservative Lower Bound:** Mirror totals exclude non-reporting regional neighbors and late-filing countries for 2024, making reconstructed Global Mirror FOB volumes a conservative floor.
* **Reconciled Upper-Envelope Bias:** In the accompanying interactive dashboard, `Reconciled Exports` takes `max(Direct, Mirror FOB)` at each country–commodity–year cell to provide an operational reference where reporting regimes invert (such as Burkina Faso’s transit-port masking). Because taking cell-level maxima introduces systematic upward bias under valuation noise or year-end shipment timing lags, all headline figures in this brief rely on pure Global Mirror FOB as the conservative baseline.
* **Gross vs. Net Upgrading Gains:** Value-chain simulations measure *gross incremental FOB export value* and exclude domestic shelling CAPEX, generator/electricity OPEX, labor, and SPS certification costs.
* **Geopolitical & Market-Access Overlay Required:** Quantitative demand scores evaluate purely economic headroom (scale, `$/kg`, and share) and do not encode bilateral diplomatic relations, sanctions, or trade-finance restrictions. For example, raw sesame scoring flags Israel (`$120.9M/yr`, `+48.1%` premium) mathematically, but operational B2B shortlists must apply an explicit geopolitical feasibility screen alongside MFN/preferential tariff and SPS checks.
