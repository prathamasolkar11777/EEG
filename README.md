# EEG Data Transmission System

A robust, modular Python system for generating synthetic EEG data, transmitting it over WiFi or COM port, and visualizing it in real-time.

## Features
- **Synthetic EEG Generation**: Realistic signals (Delta, Theta, Alpha, Beta) with artifacts.
- **Robust Protocol**: Custom binary protocol with COBS framing and CRC-16 validation.
- **Dynamic Channels**: Supports 1 to 32 channels.
- **Resilient**: Auto-reconnection and stream buffering.
- **Cross-Platform**: Runs on Windows (Receiver) and Raspberry Pi/Linux (Transmitter).

## Installation

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

### 1. Local Simulation (Single Machine)
Run the receiver first, then the transmitter.

**Terminal 1 (Receiver):**
```bash
python receiver.py --mode wifi --port 5005
```

**Terminal 2 (Transmitter):**
```bash
python transmitter.py --mode wifi --host localhost --port 5005 --channels 8
```

### 2. Raspberry Pi to Laptop (WiFi)
**Laptop (Receiver):**
```bash
python receiver.py --mode wifi --port 5005
```
*Note the IP address of your laptop (e.g., `192.168.1.100`).*

**Raspberry Pi (Transmitter):**
```bash
python transmitter.py --mode wifi --host 192.168.1.100 --port 5005 --channels 16
```

### 3. Serial / USB (COM Port)
**Receiver:**
```bash
python receiver.py --mode com --com-port COM3 --baud 115200
```

**Transmitter:**
```bash
python transmitter.py --mode com --com-port COM4 --baud 115200
```

## Options
| Argument | Description | Default |
|----------|-------------|---------|
| `--mode` | `wifi` or `com` | `wifi` |
| `--host` | Target Host IP | `localhost` |
| `--port` | WiFi Port | `5005` |
| `--channels`| Number of EEG channels | `8` |
| `--rate` | Sampling Rate (Hz) | `250` |
| `--verbose` | Enable debug logs | `False` |
