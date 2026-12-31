@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
set "PYTHONHOME="
set "PYTHONPATH="
set "TV_ENV=.venv"
if not exist ".venv" goto setup
call :probe
if not errorlevel 1 goto start
echo Existing .venv unavailable. Leaving it untouched.
set "TV_ENV=.runtime\env"
call :probe
if not errorlevel 1 goto start

:setup
echo Preparing a local Python runtime for TorqueVision on Windows x64...
set "UV_PYTHON_INSTALL_DIR=%CD%\.runtime\python"
set "UV_PYTHON_BIN_DIR=%CD%\.runtime\bin"
set "UV_NO_CONFIG=1"
set "UV_EXE=.runtime\uv-0.14.0.exe"
set "UV_URL=https://files.pythonhosted.org/packages/bf/58/06a44d31faa6c149eb8ff52b5f8788a1a7ab49a99600d648c49c96d0f53d/uv-0.14.0-py3-none-win_amd64.whl"
set "UV_WHEEL_HASH=bf2aa77b0798ddc74520593c4a89f37deca603761eec08a792587a934f42ecb3"
set "UV_EXE_HASH=6f6a56ca3972fb9cee588969bb47ae8578c8a19e484eb3cb6bea3aeaca8f4646"
powershell.exe -NoProfile -NonInteractive -Command ^
  "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue';" ^
  "if (-not [Environment]::Is64BitOperatingSystem) { throw 'Windows x64 is required.' };" ^
  "$null=New-Item -ItemType Directory -Force -Path '.runtime';" ^
  "if (!(Test-Path -LiteralPath $env:UV_EXE) -or (Get-FileHash -LiteralPath $env:UV_EXE).Hash -ne $env:UV_EXE_HASH) {" ^
  "  $zip=Join-Path (Resolve-Path '.runtime').Path 'uv.zip';" ^
  "  Invoke-WebRequest -UseBasicParsing -Uri $env:UV_URL -OutFile $zip;" ^
  "  if ((Get-FileHash -LiteralPath $zip).Hash -ne $env:UV_WHEEL_HASH) { throw 'Runtime manager download failed verification.' };" ^
  "  Add-Type -AssemblyName System.IO.Compression.FileSystem;" ^
  "  $file=[IO.Compression.ZipFile]::OpenRead($zip);" ^
  "  try { [IO.Compression.ZipFileExtensions]::ExtractToFile($file.GetEntry('uv-0.14.0.data/scripts/uv.exe'),(Join-Path $PWD $env:UV_EXE),$true) } finally { $file.Dispose() };" ^
  "  Remove-Item -LiteralPath $zip;" ^
  "}; if ((Get-FileHash -LiteralPath $env:UV_EXE).Hash -ne $env:UV_EXE_HASH) { throw 'Runtime manager failed verification.' }"
if errorlevel 1 goto failed
"%UV_EXE%" venv --no-project --managed-python --seed --python ">=3.11,<3.14" "%TV_ENV%"
if errorlevel 1 goto failed
call :probe
if errorlevel 1 goto failed

:start
"%TV_ENV%\Scripts\python.exe" launch.py %*
if errorlevel 1 goto failed
exit /b 0

:probe
if not exist "%TV_ENV%\Scripts\python.exe" exit /b 1
"%TV_ENV%\Scripts\python.exe" -I -c "import sys, pip; sys.exit(0 if sys.maxsize > 2**32 and (3,11) <= sys.version_info[:2] < (3,14) else 1)" >nul 2>&1
exit /b %errorlevel%

:failed
echo Startup failed. See docs\01_Getting_Started.docx for help.
if /i not "%~1"=="--check" pause
exit /b 1
