@echo off
rem YT-DLP GUI launcher for Windows: creates .venv, installs dependencies, starts the app.
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" goto :deps
call :find_python || goto :fail
echo Creating the virtual environment (.venv)...
%PY% -m venv .venv || goto :fail

:deps
rem Reinstall only when requirements.txt changed since the last install
fc /b requirements.txt ".venv\requirements.installed" >nul 2>&1
if not errorlevel 1 goto :checks
echo Installing dependencies...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto :fail
copy /y requirements.txt ".venv\requirements.installed" >nul

:checks
where ffmpeg >nul 2>&1 || echo WARNING: FFmpeg was not found on PATH. Merging, audio extraction and embedding will fail.

echo Starting YT-DLP GUI on http://localhost:8501 (Ctrl+C to stop)...
".venv\Scripts\python.exe" -m streamlit run app.py || goto :fail
exit /b 0

:find_python
set "PY=py -3"
%PY% -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>&1 && exit /b 0
set "PY=python"
%PY% -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>&1 && exit /b 0
echo ERROR: Python 3.12 or newer is required: https://www.python.org/downloads/
exit /b 1

:fail
echo.
echo Launch failed.
pause
exit /b 1
