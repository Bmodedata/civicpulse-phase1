# Week 4 – Privacy Verification and Pipeline Rebuild

**Project:** CivicPulse Phase 1
**Task:** Week 4, Step 3
**Date:** 16 December 2026
**Branch:** task/week4-privacy-rebuild

## 1\. Objective

Verify that personal information is excluded from processed analytical outputs and that the complete pipeline can rebuild the database and warehouse from the supplied raw files.

## 2\. Pipeline components

* load\_month.py: loads and validates the 12 monthly source files using the existing ingestion rules.
* build\_warehouse.py: builds the established warehouse tables and exports eight Parquet datasets.
* pipeline.py: orchestrates loading, warehouse construction, validation, testing and publication.

## 3\. Rebuild command

Run from the repository root with the virtual environment active:
python .\\pipeline.py

## 4\. Rebuild results

* Source rows read: 36,518
* Clean dockets: 30,475
* Rejected rows: 6,043
* Duplicate audit: 0
* Run log: 12
* Calendar dimension: 365
* Category dimension: 6
* Subdivision dimension: 15
* Fact complaints: 30,475
* Daily backlog fact: 365

Reconciliation: 36,518 = 30,475 + 6,043.
All 12 monthly files and the targets CSV passed the input check. The November 2025 repeat-load check passed; stored contents remained unchanged.

## 5\. Parquet validation

All eight Parquet exports passed row-count and schema checks: clean\_dockets (30,475), dim\_calendar (365), dim\_categories (6), dim\_subdivisions (15), fact\_complaints (30,475), fact\_daily\_backlog (365), rejects (6,043), and run\_log (12).

## 6\. Privacy verification

Schema checks found no personal-information columns such as CONSUMER\_NAME, CONTACT, PHONE, MOBILE, EMAIL or ADDRESS in the inspected processed schemas. The review covered the canonical database, existing backup and review databases, and rebuilt outputs.

The value-level check collected 81 distinct consumer-name reference values and 35,450 contact-number reference values. The automated staging check found no exact matches in the staged DuckDB tables, eight Parquet exports or generated CSV summaries. An earlier manual scan also covered the existing databases and processed CSV and Parquet outputs.

Limitation: the value-level check detects exact matches only. It does not establish that partial, embedded, reformatted or transformed personal information is absent. It is a targeted check, not a comprehensive personal-data detection system.

## 7\. Raw source integrity

The 12 monthly CSV files and targets CSV were compared with their original Desktop copies using SHA-256. All 13 files matched, with zero mismatches. The pipeline reads the raw files and does not modify them.

## 8\. Tests and technical validation

Python compilation completed without errors. The automated test suite passed: 25 tests. The full pipeline completed successfully, including database row-count and privacy-schema checks, all eight Parquet checks, value-level privacy verification and publication of validated outputs.

## 9\. BRD scope

This task did not intentionally change the agreed BRD rules, ingestion definitions, cleaning logic, service targets, measures or dashboard business definitions. Existing decisions and outstanding stakeholder definitions remain subject to the project documentation and stakeholder agreement.

## 10\. Conclusion

The one-command rebuild completed successfully on 16 December 2026. The database and Parquet outputs passed their validation checks, all 25 automated tests passed, the targeted privacy check found no exact personal-value matches, and the raw source files remained unchanged.
