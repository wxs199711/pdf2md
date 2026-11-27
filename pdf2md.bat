@echo off
chcp 65001 >nul 2>&1
setlocal
set "PYTHONUTF8=1"
set "PY=%~dp0.venv\Scripts\python.exe"
set "SCRIPT=%~dp0pdf2md.py"

if not exist "%PY%" goto NO_VENV
if not exist "%SCRIPT%" goto NO_SCRIPT
if "%~1"=="" goto NO_ARGS

"%PY%" "%SCRIPT%" %*
set "RC=%ERRORLEVEL%"
echo.
pause
exit /b %RC%

:NO_ARGS
"%PY%" "%SCRIPT%" --help
echo.
echo Drag PDF files onto pdf2md.bat to convert them.
echo Or run: python pdf2md.py "C:\path\to\file.pdf"
echo.
pause
exit /b 0

:NO_VENV
echo [ERROR] Virtual environment not found:
echo   %PY%
echo Please install MinerU into .venv first.
echo.
pause
exit /b 1

:NO_SCRIPT
echo [ERROR] pdf2md.py not found:
echo   %SCRIPT%
echo.
pause
exit /b 1
