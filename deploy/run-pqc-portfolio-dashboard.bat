@echo off
rem 1. Run deploy\run-pqc-full-assessment.bat for each repository.
rem 2. Put matching PQC exports in reports\portfolio\inputs\repository\YYYYMMDD_HHMMSS.
rem 3. Run this script to build reports\portfolio\consolidated-dashboard.html.
setlocal
pushd "%~dp0.."
python tools\pqc_portfolio_dashboard.py %*
set "EXIT_CODE=%ERRORLEVEL%"
popd
exit /b %EXIT_CODE%
