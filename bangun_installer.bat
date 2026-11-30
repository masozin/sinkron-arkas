@echo off
chcp 65001 >nul
REM ============================================================
REM  Membangun installer Sinkron MySchool (Windows, Python 3.11)
REM  Hasil akhir: Output\SinkronMySchool-Setup.exe
REM  Syarat sekali saja:
REM    - Python 3.11 (py -3.11) + paket di requirements.txt
REM    - Inno Setup 6 (untuk langkah terakhir) - unduh gratis:
REM      https://jrsoftware.org/isdl.php
REM ============================================================
cd /d %~dp0

echo [1/3] Memasang PyInstaller...
py -3.11 -m pip install --upgrade pyinstaller
if errorlevel 1 goto gagal

echo [2/3] Membungkus aplikasi dengan PyInstaller...
py -3.11 -m PyInstaller --clean --noconfirm sinkron_myschool.spec
if errorlevel 1 goto gagal

echo [3/3] Membuat installer dengan Inno Setup...
set ISCC=
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe
if "%ISCC%"=="" goto tanpa_inno
"%ISCC%" installer.iss
if errorlevel 1 goto gagal

echo.
echo SELESAI - berkas installer: Output\SinkronMySchool-Setup.exe
pause
exit /b 0

:tanpa_inno
echo.
echo Inno Setup 6 belum terpasang, jadi installer belum dibuat.
echo Unduh dari https://jrsoftware.org/isdl.php , pasang, lalu jalankan berkas ini lagi.
echo Sementara itu program tanpa installer tersedia di folder dist\SinkronMySchool\
echo (seluruh folder itu bisa disalin ke komputer lain dan SinkronMySchool.exe langsung jalan).
pause
exit /b 0

:gagal
echo.
echo GAGAL - lihat pesan kesalahan di atas, tangkap layar bila perlu.
pause
exit /b 1
