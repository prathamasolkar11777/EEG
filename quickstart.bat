@echo off
REM Quick start batch files for Windows

echo EEG System - Quick Start (PyQt6)
echo.
echo Choose an option:
echo 1. Start WiFi Transmitter (8 channels)
echo 2. Start WiFi Receiver (GUI)
echo 3. Start Serial Transmitter (COM3)
echo 4. Start Serial Receiver (COM4)
echo.

set /p choice="Enter your choice (1-4): "

if "%choice%"=="1" (
    python transmitter.py --mode wifi --channels 8 --verbose
) else if "%choice%"=="2" (
    python receiver.py --mode wifi --verbose
) else if "%choice%"=="3" (
    python transmitter.py --mode com --com-port COM3 --verbose
) else if "%choice%"=="4" (
    python receiver.py --mode com --com-port COM4 --verbose
) else (
    echo Invalid choice
)
pause
