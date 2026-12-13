@echo off
setlocal
set "PY_DIR=%~dp0Python"
cd /d "%PY_DIR%"
python main.py %*
endlocal
