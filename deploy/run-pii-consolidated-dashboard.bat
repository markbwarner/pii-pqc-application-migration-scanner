@echo off
rem 1. Run deploy\run-pii-full-assessment.bat for each repository.
rem 2. Put matching PII exports in reports\portfolio\inputs\repository\YYYYMMDD_HHMMSS.
rem 3. Run this script to build reports\portfolio\pii-consolidated-dashboard.html.
setlocal
pushd "%~dp0.."
python tools\pii_portfolio_dashboard.py %*
set "EXIT_CODE=%ERRORLEVEL%"
popd
exit /b %EXIT_CODE%
