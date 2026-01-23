@echo off
REM Quick start batch files for Windows

echo EEG System - Quick Start
echo.
echo Choose an option:
echo 1. Start Transmitter (WiFi, 1 channel)
echo 2. Start Transmitter (WiFi, 16 channels)
echo 3. Start Transmitter (WiFi, 32 channels)
echo 4. Start Receiver (WiFi, 1 channel)
echo 5. Start Receiver (WiFi, 16 channels)
echo 6. Start Receiver (WiFi, 32 channels)
echo 7. Start Transmitter (COM, 1 channel)
echo 8. Start Receiver (COM, 1 channel)
echo.

set /p choice="Enter your choice (1-8): "

if "%choice%"=="1" (
    python transmitter.py --channels 1 --mode wifi --verbose
) else if "%choice%"=="2" (
    python transmitter.py --channels 16 --mode wifi --verbose
) else if "%choice%"=="3" (
    python transmitter.py --channels 32 --mode wifi --verbose
) else if "%choice%"=="4" (
    python receiver.py --channels 1 --mode wifi
) else if "%choice%"=="5" (
    python receiver.py --channels 16 --mode wifi
) else if "%choice%"=="6" (
    python receiver.py --channels 32 --mode wifi
) else if "%choice%"=="7" (
    python transmitter.py --channels 1 --mode com --port COM3 --verbose
) else if "%choice%"=="8" (
    python receiver.py --channels 1 --mode com --port COM3
) else (
    echo Invalid choice
)
