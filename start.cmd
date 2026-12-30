@echo off
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" if exist "..\.venv\Scripts\python.exe" set "PY=..\.venv\Scripts\python.exe"
if not exist "%PY%" python -m venv .venv
"%PY%" -c "import streamlit,openai,mcp,openpyxl,plotly,dotenv,docx,pypdf,bs4,faster_whisper" 2>nul || "%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto fail
"%PY%" -m streamlit run app.py --server.address=127.0.0.1
if errorlevel 1 goto fail
exit /b 0
:fail
echo Check Python and requirements.txt
pause
