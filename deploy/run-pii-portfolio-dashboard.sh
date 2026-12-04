#!/usr/bin/env sh
# 1. Run deploy/run-pii-full-assessment.sh for each repository.
# 2. Put matching PII exports in reports/portfolio/inputs/repository/YYYYMMDD_HHMMSS.
# 3. Run this script to build reports/portfolio/pii-consolidated-dashboard.html.
set -eu
ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT_DIR"
exec python3 tools/pii_portfolio_dashboard.py "$@"
