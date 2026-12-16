# CivicPulse Phase 1 — Service Standard & Rural Restoration Findings Report

**Prepared for:** Prakash Deshmukh, Chief Engineer (Consumer Services), Vidarbha Urja Vitaran Limited (VUVL)  
**Reporting Period:** 12-Month Docket Dataset (Nov 2025 – Oct 2026; 36,518 source records audited)  
**Dashboard Reference:** https://civicpulse-phase1-bcj2d5g8qkq58asaw3pk2j.streamlit.app/

---

## 1. Executive Answer: Do Rural Consumers Wait Longer Than the Standard Allows?

**Yes—rural consumers wait nearly twice as long for power restoration overall and breach VUVL's Standard of Performance (SoP) thresholds in more than one out of every five closed complaints, even though rural categories are granted longer restoration windows.** Across the 29,240 mapped dockets, closed rural complaints have a median restoration time of **14.45 hours** (P90: **80.72 hours**) compared to **8.28 hours** (P90: **61.42 hours**) in urban subdivisions, with **78.53%** of closed rural dockets (`6,225` of `7,927`) meeting the allowed standard and **1,702** exceeding it. Rural delays are most heavily concentrated in **Butibori** (`703` breaches; `73.91%` within standard) and **Hingna** (`522` breaches; `73.19%` within standard; P90 `130.04` hours), particularly for **No Supply** (`1,340` breaches) and **Meter** (`107` breaches) complaints. In addition, three outer-district subdivisions provisionally mapped as Urban—**Umred** (`1,801` breaches; `19.49%` within standard; median `24.51` hrs), **Katol** (`1,490` breaches; `23.86%` within standard; median `21.07` hrs), and **Saoner** (`1,138` breaches; `31.03%` within standard; median `18.12` hrs)—exhibit rural-length restoration times and represent the largest concentration of long-wait delays if reclassified as rural.

---

## 2. Whether Rural Consumers Wait Longer: Standards of Performance Comparison

*(Modeled on VUVL Standards of Performance: Monthly Statement; sourced via `measures.py` -> `calculate_share_closed_within_allowed_time`, `calculate_median_time_to_close`, `calculate_p90_time_to_close` and `sql/review_queries.sql`)*

### 2.1 Overall Urban vs. Rural Summary

| Area Classification | Total Logged | Closed (Valid) | Within Std. | Beyond Std. (Late) | Pending | % Within Std. | Median Hrs | P90 Hrs |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Rural** *(CL-004 + AG CL-005)* | 8,578 | 7,927 | 6,225 | 1,702 | 651 | **78.53%** | 14.45 | 80.72 |
| **Urban** *(incl. provisional outer)* | 20,662 | 18,848 | 9,746 | 9,102 | 1,814 | **51.71%** | 8.28 | 61.42 |
| **Total (Mapped)** | **29,240** | **26,775** | **15,971** | **10,804** | **2,465** | **59.65%** | **10.30** | **66.12** |

*Batch-closure sensitivity (`is_batch_closed = False`):* Excluding the `2,277` mapped shift-end batch-closed dockets (`26,963` total mapped; `24,498` closed), overall SLA compliance rises from **59.65%** to **62.63%** (**81.01%** Rural vs. **55.37%** Urban), while Rural P90 increases from **80.72** to **94.79** hours.

![Chart 1: Urban vs. Rural SLA Compliance & P90 Restoration Hours](charts/01_urban_vs_rural_sla.png)

### 2.2 Standards of Performance by Complaint Nature (Urban vs. Rural)

| Nature of Complaint | Area | Allowed Std. (Hrs) | Received | Within Std. | Late (Beyond Std.) | Pending | % Within Std. |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| No Supply | Rural | 24 | 6,532 | 4,713 | 1,340 | 479 | 77.86% |
| No Supply | Urban | 4 | 14,636 | 5,464 | 7,900 | 1,272 | 40.89% |
| Line Snapped | Rural | 24 | 204 | 140 | 44 | 20 | 76.09% |
| Line Snapped | Urban | 6 | 596 | 297 | 245 | 54 | 54.80% |
| Transformer | Rural | 48 | 262 | 158 | 85 | 19 | 65.02% |
| Transformer | Urban | 24 | 837 | 447 | 307 | 83 | 59.28% |
| Voltage | Rural | 240 | 880 | 725 | 86 | 69 | 89.40% |
| Voltage | Urban | 240 | 2,492 | 2,169 | 95 | 228 | 95.80% |
| Meter | Rural | 360 | 558 | 394 | 107 | 57 | 78.64% |
| Meter | Urban | 168 | 1,655 | 1,126 | 393 | 136 | 74.13% |
| Street Light | Rural | 168 | 142 | 95 | 40 | 7 | 70.37% |
| Street Light | Urban | 72 | 446 | 243 | 162 | 41 | 60.00% |

![Chart 2: SLA Compliance & Restoration Duration by Complaint Nature](charts/02_category_performance.png)

---

## 3. Where Delays Are Concentrated: Subdivision Docket Position

*(Modeled on VUVL Weekly Docket Position statement; ranked by `Beyond Std.` breaches and lowest `% Within Std.`)*

### 3.1 Ranked Subdivision Docket Position (12-Month Cumulative)

| Subdivision | Area | Logged | Closed | Pending | Beyond Std. | % Within Std. | Remarks (Repeat Feeder Faults) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| Umred | Urban *(Provisional)* | 2,436 | 2,237 | 199 | **1,801** | 19.49% | Top feeder: `F-UMR-09` (258 dockets) |
| Katol | Urban *(Provisional)* | 2,124 | 1,957 | 167 | **1,490** | 23.86% | Top feeder: `F-KAT-09` (194 dockets) |
| Saoner | Urban *(Provisional)* | 1,789 | 1,650 | 139 | **1,138** | 31.03% | Top feeder: `F-SAO-05` (207 dockets) |
| Trimurti Nagar | Urban | 2,121 | 1,946 | 175 | **801** | 58.84% | Top feeder: `F-TRI-05` (226 dockets) |
| **Butibori** | **Rural** | 2,889 | 2,695 | 194 | **703** | 73.91% | Top feeder: `F-BUT-04` (389 dockets) |
| Gandhibagh | Urban | 2,019 | 1,857 | 162 | **692** | 62.74% | Top feeder: `F-GAN-07` (171 dockets) |
| Dharampeth | Urban | 2,438 | 2,211 | 227 | **659** | 70.19% | Top feeder: `F-DHA-05` (145 dockets) |
| Sadar | Urban | 1,994 | 1,835 | 159 | **640** | 65.12% | Top feeder: `F-SAD-03` (153 dockets) |
| Nandanvan | Urban | 2,155 | 1,955 | 200 | **605** | 69.05% | Top feeder: `F-NAN-01` (225 dockets) |
| Sitabuldi | Urban | 2,106 | 1,907 | 199 | **556** | 70.84% | Top feeder: `F-SIT-06` (127 dockets) |
| **Hingna** | **Rural** | 2,112 | 1,947 | 165 | **522** | 73.19% | Top feeder: `F-HIN-02` (292 dockets) |
| Mahal | Urban | 1,951 | 1,771 | 180 | **512** | 71.09% | Top feeder: `F-MAH-06` (85 dockets) |
| Manewada | Urban | 1,605 | 1,439 | 166 | **428** | 70.26% | Top feeder: `F-MAN-04` (66 dockets) |
| **Kamptee** | **Rural** | 1,501 | 1,368 | 133 | **257** | 81.21% | Top feeder: `F-KAM-04` (88 dockets) |

*Note:* An additional **1,235** `Unallocated` subdivision dockets exist in `clean_dockets.parquet` (`30,475` total clean rows) and are excluded from subdivision-level SLA scoring pending intake cleanup.

![Chart 3: Subdivisions Ranked by Beyond-Standard Dockets](charts/03_subdivision_ranked.png)

![Chart 4: Monthly Trend of Rural vs. Urban SLA Compliance](charts/04_monthly_trend.png)

---

## 4. Data Traceability & Operational Caveats

Every figure in this report is reproducible from `Bmodedata/civicpulse-phase1`:
* **Data Ingestion & Audit (`load_month.py` / `run_log.csv`):** All **36,518** raw rows across 12 monthly files (Nov 2025 – Oct 2026) are accounted for across `clean_dockets.parquet` (**30,475** rows) and `rejects.parquet` (**6,043** rows, summarized in `rejects_summary.csv`).
* **Business Measures (`measures.py` & `sql/review_queries.sql`):** Volume (`29,240`), median (`10.30` hrs), P90 (`66.12` hrs), open backlog (`2,465`), and SLA compliance (`59.65%`) are computed using validated functions in `measures.py` against `VUVL_dockets_targets.csv` (incorporating `CL-004` rural subdivision mapping and `CL-005` Agricultural `AG` rural SLA).
* **Batch-Closure & Unallocated Sensitivity (`dashboard.py`):** Shift-handover batch closures (`is_batch_closed = True`, `2,277` mapped dockets) and `Unallocated` subdivision rows (`1,235` dockets) are tracked explicitly in the dashboard filters so operational performance is not distorted.

---

## 5. Recommendations (Action Plan)

1. **Deploy Dedicated Mobile Restoration Crews to Top Breaching Rural Subdivisions & Confirm Outer-District Mapping:** Prioritize field-crew staffing and spare distribution transformers in **Butibori** (`703` breaches) and **Hingna** (`522` breaches), which together account for **82.66%** (`1,225` of `1,482`) of confirmed rural-subdivision breaches (and **71.97%** of all `1,702` rural breaches including `AG` consumers). Concurrently, confirm with VUVL whether **Umred**, **Katol**, and **Saoner** (`4,429` combined breaches under 4-hour urban targets) should be formally classified as Rural.
2. **Target Preventive Maintenance on Repeat-Fault Feeders:** Schedule pre-monsoon and preventive line inspections on the highest-volume recurring feeders identified in the Subdivision Docket Position remarks—especially `F-BUT-04` (389 dockets), `F-HIN-02` (292 dockets), `F-UMR-09` (258 dockets), `F-TRI-05` (226 dockets), `F-NAN-01` (225 dockets), `F-SAO-05` (207 dockets), and `F-KAT-09` (194 dockets)—to reduce repeat `No Supply` and `Transformer` failures at the root cause.
3. **Enforce Real-Time Docket Closure & Subdivision Tagging at Intake:** Replace end-of-shift batch closures (`2,277` dockets closed at `00:00`, `08:00`, or `16:00` IST) with mobile crew timestamp capture and make `SUBDIVISION` selection mandatory at call-center intake to eliminate the `1,235` `Unallocated` records and improve SoP audit accuracy.
