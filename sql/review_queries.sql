-- CivicPulse Phase 1 - Week 3 Step 4
-- Reproducible review queries
-- Source: data/warehouse/clean_dockets.parquet
-- Timestamps logged_ts and closed_ts are already converted to IST.
--
-- IMPORTANT LIMITATIONS:
-- 1. TEST, billing and new-connection exclusions cannot be identified
--    reliably from the available warehouse fields.
-- 2. Planned shutdowns cannot be identified reliably either.
-- 3. Subdivision classifications and SLA targets remain provisional.
-- 4. Volume is operationally counted using distinct nonblank DOCKET_NO.
--    Comparison with distinct DOCKET_NO + subdivision produced the
--    same result (29,240) in the currently filtered dataset.
--    Formal business-definition confirmation remains outstanding.
-- 5. Shift-change closure sensitivity applies only to No Supply
--    dockets closed at exactly 00:00, 08:00 or 16:00 IST.
-- Run each query section separately in DuckDB.

-- ============================================================
-- 1. VOLUME
-- Dashboard definition: distinct nonblank DOCKET_NO.
-- Compare all records with batch-closed records excluded.
-- ============================================================

SELECT
    'Including batch-closed' AS scenario,
    COUNT(DISTINCT DOCKET_NO) AS volume
FROM read_parquet('data/warehouse/clean_dockets.parquet')
WHERE subdivision_clean IS NOT NULL
  AND UPPER(TRIM(subdivision_clean)) <> 'UNALLOCATED'
  AND DOCKET_NO IS NOT NULL
  AND TRIM(DOCKET_NO) <> ''

UNION ALL

SELECT
    'Excluding batch-closed' AS scenario,
    COUNT(DISTINCT DOCKET_NO) AS volume
FROM read_parquet('data/warehouse/clean_dockets.parquet')
WHERE subdivision_clean IS NOT NULL
  AND UPPER(TRIM(subdivision_clean)) <> 'UNALLOCATED'
  AND DOCKET_NO IS NOT NULL
  AND TRIM(DOCKET_NO) <> ''
  AND COALESCE(is_batch_closed, FALSE) = FALSE;


-- ============================================================
-- 2. MEDIAN TIME TO CLOSE
-- Valid closed records only; duration expressed in hours.
-- ============================================================

WITH valid_closed AS (
    SELECT
        DOCKET_NO,
        is_batch_closed,
        date_diff('second', logged_ts, closed_ts) / 3600.0 AS hours_to_close
    FROM read_parquet('data/warehouse/clean_dockets.parquet')
    WHERE subdivision_clean IS NOT NULL
      AND UPPER(TRIM(subdivision_clean)) <> 'UNALLOCATED'
      AND UPPER(TRIM(STATUS)) = 'CLOSED'
      AND logged_ts IS NOT NULL
      AND closed_ts IS NOT NULL
      AND closed_ts >= logged_ts
)
SELECT
    'Including batch-closed' AS scenario,
    ROUND(MEDIAN(hours_to_close), 2) AS median_hours,
    COUNT(*) AS valid_closed_records
FROM valid_closed

UNION ALL

SELECT
    'Excluding batch-closed' AS scenario,
    ROUND(MEDIAN(hours_to_close), 2) AS median_hours,
    COUNT(*) AS valid_closed_records
FROM valid_closed
WHERE COALESCE(is_batch_closed, FALSE) = FALSE;


-- ============================================================
-- 3. P90 TIME TO CLOSE
-- Continuous 90th percentile, expressed in hours.
-- ============================================================

WITH valid_closed AS (
    SELECT
        DOCKET_NO,
        is_batch_closed,
        date_diff('second', logged_ts, closed_ts) / 3600.0 AS hours_to_close
    FROM read_parquet('data/warehouse/clean_dockets.parquet')
    WHERE subdivision_clean IS NOT NULL
      AND UPPER(TRIM(subdivision_clean)) <> 'UNALLOCATED'
      AND UPPER(TRIM(STATUS)) = 'CLOSED'
      AND logged_ts IS NOT NULL
      AND closed_ts IS NOT NULL
      AND closed_ts >= logged_ts
)
SELECT
    'Including batch-closed' AS scenario,
    ROUND(QUANTILE_CONT(hours_to_close, 0.90), 2) AS p90_hours,
    COUNT(*) AS valid_closed_records
FROM valid_closed

UNION ALL

SELECT
    'Excluding batch-closed' AS scenario,
    ROUND(QUANTILE_CONT(hours_to_close, 0.90), 2) AS p90_hours,
    COUNT(*) AS valid_closed_records
FROM valid_closed
WHERE COALESCE(is_batch_closed, FALSE) = FALSE;


-- ============================================================
-- 4. OPEN BACKLOG
-- Current dashboard definition: OPEN or IN PROGRESS records
-- with no closed timestamp.
-- ============================================================

SELECT
    'Including batch-closed' AS scenario,
    COUNT(*) AS open_backlog
FROM read_parquet('data/warehouse/clean_dockets.parquet')
WHERE subdivision_clean IS NOT NULL
  AND UPPER(TRIM(subdivision_clean)) <> 'UNALLOCATED'
  AND UPPER(TRIM(STATUS)) IN ('OPEN', 'IN PROGRESS')
  AND closed_ts IS NULL

UNION ALL

SELECT
    'Excluding batch-closed' AS scenario,
    COUNT(*) AS open_backlog
FROM read_parquet('data/warehouse/clean_dockets.parquet')
WHERE subdivision_clean IS NOT NULL
  AND UPPER(TRIM(subdivision_clean)) <> 'UNALLOCATED'
  AND UPPER(TRIM(STATUS)) IN ('OPEN', 'IN PROGRESS')
  AND closed_ts IS NULL
  AND COALESCE(is_batch_closed, FALSE) = FALSE;


-- ============================================================
-- 5. SHARE CLOSED WITHIN ALLOWED TIME
-- Targets are read from VUVL_dockets_targets.csv.
--
-- Current dashboard mapping:
-- Hingna, Kamptee and Butibori = Rural.
-- Other named subdivisions = Urban.
--
-- AG comparison:
-- AG consumers receive Rural SLA regardless of subdivision.
--
-- Shift-change comparison:
-- Report both including and excluding exact closure times
-- 00:00, 08:00 and 16:00 IST.
-- ============================================================

WITH targets AS (
    SELECT
        UPPER(TRIM(NATURE)) AS nature_key,
        CAST(URBAN_HRS AS DOUBLE) AS urban_hrs,
        CAST(RURAL_HRS AS DOUBLE) AS rural_hrs
    FROM read_csv_auto('data/raw/VUVL_dockets_targets.csv', header = TRUE)
),
closed_records AS (
    SELECT
        d.*,
        UPPER(TRIM(d.nature_clean)) AS nature_key,
        CASE
            WHEN TRIM(d.subdivision_clean) IN
                ('Hingna', 'Kamptee', 'Butibori')
            THEN 'RURAL'
            ELSE 'URBAN'
        END AS dashboard_area,
        CASE
            WHEN UPPER(TRIM(d.CONS_CAT)) = 'AG' THEN 'RURAL'
            WHEN TRIM(d.subdivision_clean) IN
                ('Hingna', 'Kamptee', 'Butibori') THEN 'RURAL'
            ELSE 'URBAN'
        END AS ag_rule_area,
        date_diff('second', d.logged_ts, d.closed_ts) / 3600.0
            AS hours_to_close,
        CASE
            WHEN LOWER(TRIM(d.nature_clean)) = 'no supply'
             AND CAST(d.closed_ts AS TIME) IN (
                TIME '00:00:00',
                TIME '08:00:00',
                TIME '16:00:00'
            )
            THEN TRUE
            ELSE FALSE
        END AS is_shift_change_closure
    FROM read_parquet('data/warehouse/clean_dockets.parquet') d
    WHERE UPPER(TRIM(d.STATUS)) = 'CLOSED'
      AND d.logged_ts IS NOT NULL
      AND d.closed_ts IS NOT NULL
      AND d.closed_ts >= d.logged_ts
      AND d.subdivision_clean IS NOT NULL
      AND UPPER(TRIM(d.subdivision_clean)) <> 'UNALLOCATED'
),
eligible AS (
    SELECT
        c.*,
        t.urban_hrs,
        t.rural_hrs,
        CASE
            WHEN c.dashboard_area = 'RURAL' THEN t.rural_hrs
            ELSE t.urban_hrs
        END AS dashboard_target_hrs,
        CASE
            WHEN c.ag_rule_area = 'RURAL' THEN t.rural_hrs
            ELSE t.urban_hrs
        END AS ag_rule_target_hrs
    FROM closed_records c
    INNER JOIN targets t
        ON c.nature_key = t.nature_key
),
scenarios AS (
    SELECT
        'Current dashboard mapping' AS rule_scenario,
        'Including shift-change closures' AS shift_scenario,
        COUNT(*) AS eligible_records,
        COUNT(*) FILTER (
            WHERE hours_to_close <= dashboard_target_hrs
        ) AS within_target
    FROM eligible

    UNION ALL

    SELECT
        'Current dashboard mapping',
        'Excluding shift-change closures',
        COUNT(*),
        COUNT(*) FILTER (
            WHERE hours_to_close <= dashboard_target_hrs
        )
    FROM eligible
    WHERE NOT is_shift_change_closure

    UNION ALL

    SELECT
        'AG rural-rule comparison',
        'Including shift-change closures',
        COUNT(*),
        COUNT(*) FILTER (
            WHERE hours_to_close <= ag_rule_target_hrs
        )
    FROM eligible

    UNION ALL

    SELECT
        'AG rural-rule comparison',
        'Excluding shift-change closures',
        COUNT(*),
        COUNT(*) FILTER (
            WHERE hours_to_close <= ag_rule_target_hrs
        )
    FROM eligible
    WHERE NOT is_shift_change_closure
)
SELECT
    rule_scenario,
    shift_scenario,
    eligible_records,
    within_target,
    ROUND(100.0 * within_target / NULLIF(eligible_records, 0), 2)
        AS percentage_within_target
FROM scenarios
ORDER BY rule_scenario, shift_scenario;

