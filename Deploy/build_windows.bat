@echo off
setlocal enabledelayedexpansion

echo ========================================
echo   Building SystemPulse (Windows)
echo ========================================

:: Try to use the project's virtual environment if it exists
set "PYTHON_CMD=python"
if exist "..\venv\Scripts\python.exe" (
    echo Using project virtual environment...
    set "PYTHON_CMD=..\venv\Scripts\python.exe"
) else (
    echo WARNING: No local venv found. Using system Python.
    echo          For best results, create and use the project's venv.
)

:: Install / upgrade dependencies
echo Installing / upgrading dependencies...
%PYTHON_CMD% -m pip install --upgrade pip
%PYTHON_CMD% -m pip install -r requirements.txt pyinstaller

if errorlevel 1 (
    echo.
    echo [ERROR] Failed to install dependencies.
    pause
    exit /b 1
)

:: Clean previous builds
echo Cleaning previous build artifacts...
rmdir /s /q build 2>nul
rmdir /s /q dist 2>nul

:: Build using the spec file
echo Building executable with PyInstaller...
%PYTHON_CMD% -m PyInstaller SystemPulse.spec --clean --noconfirm

if errorlevel 1 (
    echo.
    echo [ERROR] PyInstaller build failed.
    pause
    exit /b 1
)

echo.
echo ========================================
echo Build successful!
echo Executable is in: dist\SystemPulse\
echo ========================================
pause