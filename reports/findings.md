
# CivicPulse Phase 1 — Service Standard & Rural Restoration Findings Report
**Prepared for:** Prakash Deshmukh, Chief Engineer (Consumer Services), Vidarbha Urja Vitaran Limited (VUVL)  
**Reporting Period:** 12-Month Docket Dataset (36,518 source records audited)  
**Dashboard Reference:** https://civicpulse-phase1-bcj2d5g8qkq58asaw3pk2j.streamlit.app/

---

## 1. Executive Answer: Do Rural Consumers Wait Longer Than the Standard Allows?
**[Write 3–4 plain-English sentences here once we plug in your exact numbers—e.g.:]**
**Yes.** Across the 12-month reporting period, rural consumers wait longer than the permitted Standard of Performance (SoP) thresholds more frequently than urban consumers—even though rural complaint categories are granted longer restoration windows under VUVL's SLA targets. Overall, **[X.XX]%** of closed rural complaints were restored within the allowed standard compared to **[Y.YY]%** in urban subdivisions, with rural P90 restoration times reaching **[Z.Z] hours**. These delays are heavily concentrated in **[Top 2–3 Rural Subdivisions]**, particularly for **[Top Breaching Complaint Category, e.g., No Supply / Transformer / Line Fault]** dockets.

---

## 2. Whether Rural Consumers Wait Longer: Standards of Performance Comparison
*(Modeled on VUVL Standards of Performance: Monthly Statement; sourced via `measures.py` -> `calculate_share_closed_within_allowed_time`, `calculate_median_time_to_close`, `calculate_p90_time_to_close`)*

### 2.1 Overall Urban vs. Rural Summary
| Area Classification | Total Logged | Closed (Valid) | Within Std. | Beyond Std. (Late) | Pending | % Within Std. | Median Hrs | P90 Hrs |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Rural** | `[N]` | `[N]` | `[N]` | `[N]` | `[N]` | **`[XX.XX]%`** | `[X.X]` | `[XX.X]` |
| **Urban** | `[N]` | `[N]` | `[N]` | `[N]` | `[N]` | **`[XX.XX]%`** | `[X.X]` | `[XX.X]` |
| **Total (Mapped)** | `[N]` | `[N]` | `[N]` | `[N]` | `[N]` | **`[XX.XX]%`** | `[X.X]` | `[XX.X]` |

![Chart 1: Urban vs. Rural SLA Compliance & P90 Restoration Hours](charts/01_urban_vs_rural_sla.png)

### 2.2 Standards of Performance by Complaint Nature (Urban vs. Rural)
| Nature of Complaint | Area | Allowed Std. (Hrs) | Received | Within Std. | Late (Beyond Std.) | Pending | % Within Std. |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| No Supply | Rural | `[RURAL_HRS]` | `[N]` | `[N]` | `[N]` | `[N]` | `[XX.XX]%` |
| No Supply | Urban | `[URBAN_HRS]` | `[N]` | `[N]` | `[N]` | `[N]` | `[XX.XX]%` |
| Voltage | Rural | `[RURAL_HRS]` | `[N]` | `[N]` | `[N]` | `[N]` | `[XX.XX]%` |
| Voltage | Urban | `[URBAN_HRS]` | `[N]` | `[N]` | `[N]` | `[N]` | `[XX.XX]%` |
| *(Add remaining categories)* | | | | | | | |

![Chart 2: SLA Compliance & Restoration Duration by Complaint Nature](charts/02_category_performance.png)

---

## 3. Where Delays Are Concentrated: Subdivision Docket Position
*(Modeled on VUVL Weekly Docket Position statement; ranked by `Beyond std.` breaches and lowest `% within std.`)*

### 3.1 Ranked Subdivision Docket Position (12-Month Cumulative)
| Subdivision | Area | Logged | Closed | Pending | Beyond Std. | % Within Std. | Remarks (Repeat Feeder Faults) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `[Subdivision 1]` | Rural | `[N]` | `[N]` | `[N]` | **`[N]`** | `[XX.XX]%` | Top feeder: `[Feeder_ID]` (`[N]` dockets) |
| `[Subdivision 2]` | Rural | `[N]` | `[N]` | `[N]` | **`[N]`** | `[XX.XX]%` | Top feeder: `[Feeder_ID]` (`[N]` dockets) |
| *(List all 14 subdivisions)* | | | | | | | |

![Chart 3: Subdivisions Ranked by Beyond-Standard Dockets](charts/03_subdivision_ranked.png)

![Chart 4: Monthly Trend of Rural vs. Urban SLA Compliance](charts/04_monthly_trend.png)

---

## 4. Data Traceability & Operational Caveats
Every figure in this report is reproducible from `Bmodedata/civicpulse-phase1`:
* **Data Ingestion & Audit (`load_month.py` / `run_log.csv`):** All **36,518** raw rows across 12 monthly files are accounted for across `clean_dockets`, `rejects` (`rejects_summary.csv`), and `duplicate_audit`.
* **Business Measures (`measures.py` & `sql/`):** Volume, median/P90 closure duration, open backlog, and SLA compliance are computed using validated functions in `measures.py` against `VUVL_dockets_targets.csv`.
* **Batch-Closure & Unallocated Sensitivity (`dashboard.py`):** Shift-handover batch closures (`is_batch_closed = True`) and `Unallocated` subdivision rows are tracked explicitly in the dashboard filters so operational performance is not distorted.

---

## 5. Recommendations (Action Plan)
1. **Deploy Dedicated Mobile Restoration Crews to Top Breaching Rural Subdivisions:** Prioritize field-crew staffing and spare distribution transformers in **`[Top 2–3 Rural Subdivisions]`**, which together account for **`[X]%`** of all beyond-standard rural breaches.
2. **Target Preventive Maintenance on Repeat-Fault Feeders:** Schedule pre-monsoon/preventive line inspections on the top recurring feeders identified in the Subdivision Docket Position remarks (`[Top Feeder IDs]`), reducing repeat `No Supply` and `Voltage` complaints at the root cause.
3. **Enforce Real-Time Docket Closure & Subdivision Tagging at Intake:** Replace end-of-shift batch closures (`is_batch_closed`) with mobile crew timestamp capture and make `SUBDIVISION` selection mandatory at call-center intake to eliminate `Unallocated` records and improve SoP audit accuracy.
