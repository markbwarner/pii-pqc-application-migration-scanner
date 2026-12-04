# Run Script Helpers

These scripts scan a repository for sensitive-data references (`pii`), post-quantum migration indicators (`pqc`), or both. Run the examples below from the project root. The default input is `sample_code`, and the default output directory is `reports`.

## Quick Start

Windows:

```bat
deploy\run-pii-full-assessment.bat sample_code
deploy\run-pqc-full-assessment.bat sample_code
deploy\run-combined-full-assessment.bat sample_code
```

macOS/Linux:

```sh
sh deploy/run-pii-full-assessment.sh sample_code
sh deploy/run-pqc-full-assessment.sh sample_code
sh deploy/run-combined-full-assessment.sh sample_code
```

The full assessments write timestamped JSON and CSV exports, a detailed HTML report, and an individual interactive dashboard. PII full assessments also write DBA planning SQL; PQC full assessments also write a CBOM JSON file. The individual dashboard links to the detailed report.

For a PII-only or PQC-only report named `<report-stem>.html`, the individual dashboard is `<report-stem>_dashboard.html`. A combined assessment generates a PQC dashboard with that name and a PII dashboard named `<report-stem>_pii_dashboard.html`.

## Scan Profiles

The following profiles are available as both `.bat` and `.sh` files:

- `run-pii-summary-only`, `run-pii-summary-dba`, `run-pii-detailed-report-only`, and `run-pii-full-assessment`.
- `run-pqc-summary-only`, `run-pqc-detailed-report-only`, and `run-pqc-full-assessment`.
- `run-combined-summary-only`, `run-combined-detailed-report-only`, and `run-combined-full-assessment`.

PII and combined helpers accept the input directory, custom-patterns JSON, and output directory as their first three arguments. PQC helpers accept the input directory, output directory, and optional CBOM input path. PII and combined helpers default to `config/pii/examples/custom-patterns.example.json`.

## Consolidated Dashboards

The PII and PQC portfolio dashboards are separate, but use the same input tree:

```text
reports/portfolio/
  inputs/<repository>/<YYYYMMDD_HHMMSS>/
  pii-consolidated-dashboard.html
  consolidated-dashboard.html
```

Follow these steps for either domain:

1. **Scan each repository.** Use the relevant full-assessment script from the quick start. For example, `deploy\run-pii-full-assessment.bat sample_code` or `deploy\run-pqc-full-assessment.bat sample_code`.
2. **Organize each run.** Create a folder under `reports/portfolio/inputs/<repository>/` named with the timestamp in the generated files. Place that run's matching required JSON exports there. Include its individual dashboard and detailed report in the same folder for navigation; for PII, include the DBA SQL file too if desired.
3. **Build the portfolio dashboard.** Run the corresponding portfolio script below. Re-run it after adding or updating exports.

| Domain | Required JSON exports in each run folder | Dashboard output |
| --- | --- | --- |
| PII | `*_pii_impact-summary_<timestamp>.json` and `*_pii_file-reports_<timestamp>.json` | `reports/portfolio/pii-consolidated-dashboard.html` |
| PQC | `*_pqc_impact-summary_<timestamp>.json`, `*_pqc_file-reports_<timestamp>.json`, and `*_pqc_cbom_<timestamp>.json` | `reports/portfolio/consolidated-dashboard.html` |

The timestamp in each export must match its run folder. Alternatively, PII exports can be named `pii-impact-summary.json` and `pii-file-reports.json`; PQC exports can be named `impact-summary.json`, `file-reports.json`, and `cbom.json`. These simplified names do not establish that files came from the same execution, so take care to copy matching exports.

Windows:

```bat
deploy\run-pii-portfolio-dashboard.bat
deploy\run-pqc-portfolio-dashboard.bat
```

macOS/Linux:

```sh
sh deploy/run-pii-portfolio-dashboard.sh
sh deploy/run-pqc-portfolio-dashboard.sh
```

The Windows aliases `run-pii-consolidated-dashboard.bat` and `run-pqc-consolidated-dashboard.bat` invoke the same respective generators. All portfolio launchers accept `--input-dir` and `--output` arguments. The tools default to the latest complete scan per repository, provide history selection, and flag incomplete or inconsistent runs. They do not run scans or automatically move exports into the portfolio tree.

When the individual dashboard is present, the portfolio links to it, and the individual dashboard links to the detailed report. When only the detailed report is present, the portfolio links directly to it. Keep linked HTML files together in the same run folder.

PII ownership, JDBC candidates, table associations, and PQC status are scanner indicators for review, not confirmed changes, verified database schemas, or proof of production protection. For further details, see the [project README](../README.md).
