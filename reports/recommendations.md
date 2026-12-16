# CivicPulse Phase 1 — Key Insights, Recommendations & Assumptions

**Prepared for:** Prakash Deshmukh, Chief Engineer (Consumer Services), Vidarbha Urja Vitaran Limited (VUVL)  
**Source:** `data/warehouse/clean_dockets.parquet`, `measures.py`, `sql/review_queries.sql`, `VUVL_dockets_targets.csv`

## Key Insights

- **Rural restoration takes nearly twice as long and breaches SoP in 21.47% of closed dockets:** Across 29,240 mapped dockets (`26,775` valid closed), Rural consumers experience a median restoration time of **14.45 hours** (P90: **80.72 hours**) versus **8.28 hours** (P90: **61.42 hours**) in Urban areas, with **78.53%** (`6,225 / 7,927`) meeting Rural SLA targets and **1,702** exceeding them—driven primarily by `No Supply` (`1,340` breaches) and `Meter` (`107` breaches).
- **Confirmed Rural breaches cluster in Butibori and Hingna, while outer-district subdivisions drive Urban-labeled drops:** **Butibori** (`703` breaches; `73.91%` SLA; top feeder `F-BUT-04` with 389 dockets) and **Hingna** (`522` breaches; `73.19%` SLA; P90 `130.04` hrs; top feeder `F-HIN-02` with 292 dockets) account for **82.66%** (`1,225 / 1,482`) of confirmed rural-subdivision breaches. Meanwhile, **Umred** (`1,801` breaches; `19.49%` SLA; median `24.51` hrs), **Katol** (`1,490` breaches; `23.86%` SLA; median `21.07` hrs), and **Saoner** (`1,138` breaches; `31.03%` SLA; median `18.12` hrs) exhibit rural-length wait times under provisional 4-hour Urban `No Supply` targets.
- **Monsoon-season spikes and shift-end batch closures distort monthly compliance:** Rural SLA compliance dropped to **67.28%** in July 2026 (`2,019` dockets) during peak monsoon volume, while excluding the **2,277** shift-end batch-closed `No Supply` dockets (`00:00`, `08:00`, `16:00` IST) raises overall SLA compliance from **59.65%** to **62.63%** (**81.01%** Rural vs. **55.37%** Urban).

## Key Recommendations

- **Deploy mobile restoration crews to Butibori and Hingna and confirm outer-district mapping:** Prioritize field crews and spare distribution transformers in **Butibori** and **Hingna** (`1,225` combined breaches), and obtain formal VUVL confirmation on whether **Umred**, **Katol**, and **Saoner** (`4,429` combined breaches) should be reclassified from Urban to Rural.
- **Run preventive maintenance on top repeat-fault feeders:** Schedule pre-monsoon line and transformer inspections on the highest-volume recurring feeders—led by `F-BUT-04` (389 dockets), `F-HIN-02` (292), `F-UMR-09` (258), `F-TRI-05` (226), `F-NAN-01` (225), `F-SAO-05` (207), and `F-KAT-09` (194).
- **Enforce real-time mobile closure timestamps and mandatory subdivision intake:** Replace end-of-shift batch closures (`2,277` dockets) with live field-crew closure capture and require `SUBDIVISION` selection at call-center intake to eliminate the **1,235** `Unallocated` records.

## Assumptions & Process

- **Provisional Subdivision & Consumer-Category SLA Rules (`CL-004` & `CL-005`):** **Hingna**, **Kamptee**, and **Butibori** plus all Agricultural (`CONS_CAT = 'AG'`) consumers are evaluated against Rural SLA targets (`VUVL_dockets_targets.csv`), while **Umred**, **Katol**, and **Saoner** remain provisionally mapped as Urban pending formal client confirmation.
- **End-to-End Audit & Deduplication Pipeline (`load_month.py`):** All **36,518** raw rows across 12 monthly CSVs (Nov 2025 – Oct 2026) are reconciled across `clean_dockets.parquet` (**30,475** rows, with August 2026 UTC timestamps shifted `+5:30` to IST and `CONSUMER_NAME`/`CONTACT` PII dropped) and `rejects.parquet` (**6,043** rows).
- **Exclusions & Traceability (`measures.py` & `sql/review_queries.sql`):** All reported KPIs (`29,240` distinct mapped dockets, `26,775` valid closed, `2,465` open backlog) exclude `1,235` `Unallocated` subdivision rows; `TEST`, billing, new-connection, and planned-shutdown records cannot be isolated beyond `load_month.py` rejection rules because source flags are not reliably present in the warehouse fields.
