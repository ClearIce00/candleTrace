@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
py -3 -c "import sys;sys.exit(sys.version_info < (3,10))" 2>nul
if not errorlevel 1 goto launcher
python -c "import sys;sys.exit(sys.version_info < (3,10))" 2>nul
if not errorlevel 1 goto python
winget install --exact --id Python.Python.3.12 --scope user
if errorlevel 1 goto missing
if not exist "%LocalAppData%\Programs\Python\Python312\python.exe" goto missing
"%LocalAppData%\Programs\Python\Python312\python.exe" start.py %*
goto done
:launcher
py -3 start.py %*
goto done
:python
python start.py %*
goto done
:missing
echo https://www.python.org/downloads/  Python 3.10+
pause
exit /b 1
:done
if errorlevel 1 (
  pause
  exit /b 1
)
