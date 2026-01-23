# EEG Data Transmission and Visualization System

A complete Python-based system for generating synthetic EEG data, transmitting it over COM port or WiFi, and visualizing it in real-time using a GUI.

## Features

- **Synthetic EEG Generation**: Generates realistic EEG signals with multiple frequency bands (Delta, Theta, Alpha, Beta, Gamma)
- **Multi-channel Support**: 1, 16, or 32 channel configurations
- **Dual Transmission Modes**: 
  - WiFi (TCP socket) - for local network or localhost testing
  - COM Port (USB-UART) - for hardware serial connections
- **Real-time Visualization**: Live plotting of EEG data with Tkinter GUI
- **JSON/Binary Formats**: Flexible data serialization
- **Configurable Parameters**: Sampling rate, data format, connection settings

## System Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                    Transmitter (transmitter.py)              │
│                                                              │
│  EEG Generator  →  Data Packet  →  COM/WiFi Connection      │
│  (1/16/32 ch)       Formatter        (Serial/Socket)         │
└────────────────┬──────────────────────────────────────────────┘
                 │
         ┌───────┴────────┐
         │                │
    [COM3/USB]        [WiFi/TCP 5005]
         │                │
         └───────┬────────┘
                 │
┌────────────────▼──────────────────────────────────────────────┐
│                   Receiver (receiver.py)                      │
│                                                              │
│  COM/WiFi Connection  →  Data Parser  →  Plot Display        │
│  (Serial/Socket)          (JSON/Binary)  (Real-time GUI)      │
└──────────────────────────────────────────────────────────────┘
```

## Installation

### Prerequisites
- Python 3.7 or higher
- Windows/Linux/Mac

### Setup

1. **Navigate to the project directory**:
   ```bash
   cd "c:\Users\pasolkar\OneDrive - Capgemini\Documents\EEG\USB_UART\eeg_system"
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

### Quick Start (Windows)
Double-click `quickstart.bat` to see menu options and start transmitter/receiver.

### Command Line Usage

#### WiFi Mode (Local Network / Localhost)

**Terminal 1 - Start Receiver:**
```bash
# Single channel
python receiver.py --channels 1 --mode wifi

# 16 channels
python receiver.py --channels 16 --mode wifi

# 32 channels
python receiver.py --channels 32 --mode wifi
```

**Terminal 2 - Start Transmitter:**
```bash
# Single channel
python transmitter.py --channels 1 --mode wifi --verbose

# 16 channels
python transmitter.py --channels 16 --mode wifi --verbose

# 32 channels
python transmitter.py --channels 32 --mode wifi --verbose
```

#### COM Port Mode (USB-UART)

**Terminal 1 - Start Receiver:**
```bash
python receiver.py --channels 1 --mode com --port COM3 --baudrate 115200
```

**Terminal 2 - Start Transmitter:**
```bash
python transmitter.py --channels 1 --mode com --port COM3 --baudrate 115200 --verbose
```

### Command Line Arguments

#### Transmitter Options
```
--channels {1,16,32}     Number of EEG channels (default: 1)
--rate                   Sampling rate in Hz (default: 256)
--mode {com,wifi}        Transmission mode (default: wifi)
--port                   COM port or WiFi port (default: COM3/5005)
--host                   Host address for WiFi (default: localhost)
--baudrate               Baud rate for COM (default: 115200)
--duration               Stream duration in seconds (None for infinite)
--format {json,binary}   Data format (default: json)
--verbose                Enable verbose output
```

#### Receiver Options
```
--channels {1,16,32}     Number of EEG channels (default: 1)
--rate                   Sampling rate in Hz (default: 256)
--mode {com,wifi}        Reception mode (default: wifi)
--port                   COM port or WiFi port (default: COM3/5005)
--host                   Host address for WiFi (default: localhost)
--baudrate               Baud rate for COM (default: 115200)
```

## File Descriptions

### `eeg_generator.py`
Generates synthetic EEG data with realistic frequency components.

**Key Classes:**
- `EEGDataGenerator`: Main generator class
  - Methods: `generate_sample()`, `generate_batch()`, `stream_data()`
  - Supports 1, 16, 32 channels
  - Generates multiple frequency bands (Delta, Theta, Alpha, Beta, Gamma)

### `transmitter.py`
Sends EEG data over COM port or WiFi.

**Key Classes:**
- `EEGTransmitter`: Handles transmission
  - Methods: `send_sample()`, `stream_data()`, `close()`
  - Supports JSON and binary packet formats
  - Real-time transmission with proper sampling rate control

**Packet Format (JSON):**
```json
{
  "format_version": 1,
  "num_channels": 1,
  "sampling_rate": 256,
  "timestamp": 1674420000.123,
  "data": [45.67, 52.34, ...]
}
```

### `receiver.py`
Receives EEG data and displays in real-time GUI.

**Key Classes:**
- `EEGReceiver`: Handles data reception
  - Methods: `start_receiving()`, `stop_receiving_data()`, `get_data()`, `close()`
  - Runs in background thread
  - Supports both WiFi and COM modes

- `EEGVisualizerGUI`: Tkinter-based GUI
  - Real-time plotting with matplotlib
  - Shows all channels simultaneously
  - Live statistics (sample count, data rate)
  - Displays last 5 seconds of data

### `config.py`
Central configuration file for system parameters.

### `requirements.txt`
Python package dependencies.

### `quickstart.bat`
Menu-driven batch file for quick start on Windows.

## EEG Frequency Bands

The synthetic generator produces realistic EEG data with these frequency components:

| Band | Frequency (Hz) | Amplitude (µV) | Characteristics |
|------|---|---|---|
| Delta | 0.5-4 | 50-100 | Deep sleep, slow waves |
| Theta | 4-8 | 30-50 | Drowsiness, meditation |
| Alpha | 8-13 | 50-100 | Relaxed, eyes closed |
| Beta | 13-30 | 20-40 | Alert, active thinking |
| Gamma | 30-100 | 5-30 | High cognitive load |

## Usage Examples

### Example 1: Basic WiFi Communication

**Start receiver in one terminal:**
```bash
python receiver.py --channels 1 --mode wifi
```

**Start transmitter in another terminal:**
```bash
python transmitter.py --channels 1 --mode wifi --duration 60 --verbose
```

This will stream 1-channel EEG data for 60 seconds with verbose output.

### Example 2: 16-Channel Recording

**Receiver:**
```bash
python receiver.py --channels 16 --mode wifi
```

**Transmitter:**
```bash
python transmitter.py --channels 16 --mode wifi --format json
```

### Example 3: COM Port Connection

**Receiver:**
```bash
python receiver.py --channels 1 --mode com --port COM3 --baudrate 115200
```

**Transmitter:**
```bash
python transmitter.py --channels 1 --mode com --port COM3 --baudrate 115200 --verbose
```

## Troubleshooting

### COM Port Issues

1. **Port not found**: Check Device Manager to find correct COM port
   ```powershell
   Get-WmiObject Win32_SerialPort
   ```

2. **Permission denied**: Run terminal as Administrator

3. **Device in use**: Close other applications using the COM port

### WiFi Issues

1. **Connection refused**: Ensure receiver is started before transmitter
2. **Port in use**: Change port number or wait for socket timeout
3. **Firewall blocking**: Add Python to Windows Firewall exceptions

### Data Transmission Issues

1. **Slow data rate**: Check network latency or increase buffer sizes
2. **Missing samples**: May occur due to network congestion - check verbose output
3. **Corrupted packets**: Use JSON format (more error-tolerant) instead of binary

## Real-time Visualization Features

- **Multi-channel plots**: All channels displayed simultaneously
- **5-second window**: Shows recent data for temporal analysis
- **Live statistics**: 
  - Sample counter
  - Data rate in Hz
  - Connection status indicator
- **Smooth plotting**: Updates every 100ms for smooth visualization
- **Auto-scaling**: Y-axis limited to ±300 µV (typical EEG range)

## Performance Considerations

- **Sampling Rate**: Default 256 Hz (common clinical standard)
- **Buffer Size**: WiFi packets up to 1024 bytes
- **Display Update**: 100ms intervals (~10 Hz display rate)
- **Network**: WiFi can handle 32 channels at 256 Hz easily
- **CPU**: Lightweight (matplotlib rendering is main consumer)

## Future Enhancements

- [ ] Support for multiple simultaneous connections
- [ ] Data recording to file (HDF5, CSV)
- [ ] Signal processing (filtering, FFT, artifact removal)
- [ ] Remote configuration interface
- [ ] Data encryption for WiFi transmission
- [ ] Support for hardware EEG devices

## License

MIT License

## Contact

For questions or issues, refer to the project documentation.

---

**Last Updated**: January 2026
**System Requirements**: Python 3.7+, Windows/Linux/Mac
**Dependencies**: numpy, matplotlib, pyserial
