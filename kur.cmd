@echo off
REM ============================================================
REM  PYTWEAKER PRO - kurulum + yonetici baslatici
REM  - Python yoksa: once winget, olmazsa python.org kurar
REM  - Sonra pytweaker.py'yi YONETICI olarak acar
REM ============================================================
setlocal EnableExtensions
chcp 65001 >nul 2>&1
title PyTweaker Pro - Kur ve Baslat
cd /d "%~dp0"

echo ==============================================================
echo    PYTWEAKER PRO  -  kurulum + yonetici baslatici
echo ==============================================================
echo.

REM ---------- 1) Python araniyor ----------
call :find_python
if defined PYCMD goto :check_admin

echo [i] Python bulunamadi - kuruluyor...
where winget >nul 2>&1
if not errorlevel 1 (
    echo     ^> winget ile Python 3.12 kuruluyor...
    winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
) else (
    echo     ^> winget yok - python.org kurulumu indiriliyor...
    curl -L -o "%TEMP%\pytweaker_py.exe" "https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe"
    if exist "%TEMP%\pytweaker_py.exe" (
        "%TEMP%\pytweaker_py.exe" /quiet InstallAllUsers=1 PrependPath=1
        del /q "%TEMP%\pytweaker_py.exe" >nul 2>&1
    ) else (
        echo [x] Indirme basarisiz - elle kurun: https://www.python.org/downloads/
        pause
        exit /b 1
    )
)

REM ---------- 2) PATH'i bu oturum icin guncelle, tekrar ara ----------
set "PATH=%PATH%;%ProgramFiles%\Python312;%ProgramFiles%\Python312\Scripts;%LocalAppData%\Programs\Python\Python312"
call :find_python
if not defined PYCMD (
    echo.
    echo [x] Python hala bulunamadi. Kurulumdan sonra bu pencereyi
    echo     KAPATIP kur.cmd'yi tekrar calistirin.
    pause
    exit /b 1
)

:check_admin
REM ---------- 3) Yonetici haklari ----------
net session >nul 2>&1
if errorlevel 1 (
    echo [i] Yonetici haklari isteniyor ^(UAC penceresine Evet deyin^)...
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

REM ---------- 4) Baslat ----------
echo [+] Python   : hazir
echo [+] Yetki    : YONETICI
echo [+] Script   : pytweaker.py
echo.
"%PYCMD%" "%~dp0pytweaker.py"
echo.
echo [i] PyTweaker kapandi. (Klasor: %~dp0)
pause
exit /b 0

:find_python
set "PYCMD="
python --version >nul 2>&1 && set "PYCMD=python"
if not defined PYCMD (py -3 --version >nul 2>&1 && set "PYCMD=py -3")
goto :eof
