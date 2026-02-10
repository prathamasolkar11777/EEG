# BrainVigil EEG System: From Generation to Transmission

This document provides a simple, high-level explanation of how the EEG simulator works, covering everything from the creation of synthetic brain waves to sending that data over the network or serial ports.

---

## 1. Data Generation: Creating the Brain Waves

The system generates EEG data in two ways:

### A. Synthetic Generation (`eeg_generator.py`)
The `MockEEGGenerator` class acts like a digital brain. It creates waves for multiple channels (e.g., 8 or 16) by combining several frequency bands:
*   **Delta (0.5-4Hz)**: Associated with deep sleep.
*   **Theta (4-8Hz)**: Associated with drowsiness or light sleep.
*   **Alpha (8-13Hz)**: Associated with relaxed wakefulness.
*   **Beta (13-30Hz)**: Associated with active thinking.
*   **Gamma (30-100Hz)**: Associated with high-level processing.

The generator adds random "noise" and "artifacts" (like eye blinks or muscle movements) to make the signal look realistic.

### B. File Playback (`common/eeg_loader.py`)
Instead of generating math-based waves, the system can read real EEG recordings from a `.csv` file (like `Session1/1.csv`) and replay them at the original speed.

---

## 2. Neurological States: Specialized Presets

In the **Simulation Lab**, you can select specific states. These are defined as "Presets" in the backend (`server.py`). When you click a button like "Deep Sleep", the backend automatically adjusts the generator's settings:
*   **Deep Sleep**: Boosts Delta waves and lowers Alpha/Beta.
*   **Seizure**: Boosts Gamma and Alpha while increasing overall signal amplitude (spikes).
*   **Anesthesia**: Creates a specific low-frequency, high-amplitude pattern.

---

## 3. Data Processing & Visualization

The data flows into the **FastAPI Server** (`server.py`). The server performs two main jobs:
1.  **WebSocket Streaming**: It sends the raw data points to the **React Frontend** dashboard instantly.
2.  **UI Feedback**: The dashboard uses a **Canvas-based Oscilloscope** to draw the waves and a **Bandpower Graph** to show how much "energy" is in each frequency band (Delta, Theta, etc.).

---

## 4. The EEG Packet Specification

Before sending data to external devices (like a Raspberry Pi), the raw numbers are packed into a compact, secure binary format. This happens in `common/eeg_packet.py`.

### The "Unpacked" Structure (Header + Data)
A single "frame" of data looks like this:
1.  **Header (11 bytes)**: 
    *   `Type` & `Version`: Identifies the protocol.
    *   `Sequence`: A counter (0-255) to detect if any packets were lost.
    *   `Timestamp`: Exactly when the data was recorded (in milliseconds).
    *   `Sample Rate`: How fast the data is being recorded.
    *   `Channel Count`: Number of EEG channels included.
    *   `Flags`: Technical settings (e.g., binary format types).
2.  **EEG Samples**: Each sample is converted into a **24-bit signed integer**. 
    *   *Why 24-bit?* Real medical EEG devices use 24-bit precision to capture tiny micro-volt changes.
3.  **CRC-16 Checksum (2 bytes)**: A mathematical signature used to ensure the data wasn't corrupted during transmission.

### The "Packing" Process (COBS)
To make sure the receiving device knows exactly where one packet ends and the next begins, we use **COBS (Consistent Overhead Byte Stuffing)**.
*   It removes all "zero" bytes from the data and replaces them with markers.
*   It adds a single `0x00` byte at the very end of the packet.
*   **Benefit**: The receiver just looks for a `0x00` to know it has a full packet.

### C. JSON Protocol (Software Layer)
For web applications and easier debugging, we also support a standard JSON format.
*   **Structure**: Human-readable text (e.g., `{"type": "eeg", "samples": [...]}`).
*   **Delimiters**: Newline (`\n`) for stream separation.
*   **Ref**: See `JSON_TRANSMISSION_SPEC.md` for full details.

---

## 5. Transmission: How Data is Sent

The `TransmissionManager` in `server.py` handles the actual delivery. You can choose between two "roads" for your data:

### A. MQTT (Network/Internet)
*   **Protocol**: A "Publish/Subscribe" system.
*   **Mechanism**: The server "publishes" the EEG packets to a "Topic" (like `brainvigil/eeg/data`).
*   **Usage**: Ideal for cloud monitoring or Raspberry Pi's running a Mosquitto broker.

### B. UART (Serial/USB)
*   **Protocol**: Point-to-point serial communication.
*   **Mechanism**: The server writes strings or binary data directly to a COM port (Windows) or `/dev/tty` port (Linux/Pi).
*   **Usage**: Ideal for direct hardware-to-hardware connections.

---

## Summary Flow Chart

```mermaid
graph TD
    A[Mock Generator / CSV File] -->|Raw Samples| B[FastAPI Server]
    B -->|WebSocket| C[React UI Dashboard]
    B -->|EEG Packet + COBS| D[Transmission Manager]
    D --> E{Protocol Selection}
    E --> F[MQTT Broker]
    E --> G[Serial/UART Port]
```
