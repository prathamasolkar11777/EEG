# JSON Data Transmission Specification

## Overview
The BrainVigil EEG System supports a unified JSON format for data transmission over MQTT, WebSocket, and Serial interfaces. This format is designed for ease of use in web applications and third-party integrations, providing a human-readable alternative to the high-efficiency binary protocol.

## 1. Message Structure
All standard EEG data packets are sent as valid JSON objects. When transmitted over a streaming interface (like TCP or Serial), each JSON object is followed by a newline character (`\n`) to serve as a delimiter.

### Schema
```json
{
  "type": "eeg",
  "version": integer,
  "sequence": integer,
  "timestamp": float,
  "rate_code": integer,
  "channels": integer,
  "samples": array<array<float>>
}
```

## 2. Field Definitions

| Field | Type | Description | Required |
| :--- | :--- | :--- | :--- |
| `type` | `string` | Must be `"eeg"` to identify the packet type. | Yes |
| `version` | `integer`| Protocol version number (Current: `1`). | Yes |
| `sequence` | `integer`| Rolling counter (0-255) used to detect packet loss. | Yes |
| `timestamp`| `float` | Source timestamp in UNIX seconds (e.g., `1707575321.123`). | Yes |
| `rate_code`| `integer`| Sampling rate in Hz (e.g., `250`). | No |
| `channels` | `integer`| Total number of channels in the data (e.g., `8`). | No |
| `samples` | `list` | A 2D array containing chunks of EEG data. | Yes |

### 2.1 The `samples` Field
To support both low-latency (single sample) and high-throughput (chunked) transmission, the `samples` field is **always** a default 2D list (List of Lists).

- **Outer List**: Represents time steps.
- **Inner List**: Represents values for each channel at that time step.

#### Example: Single Sample (8 Channels)
```json
"samples": [
  [10.5, 12.1, 9.8, 11.2, 10.0, 10.5, 9.9, 11.0]
]
```

#### Example: Chunk of 3 Samples (8 Channels)
```json
"samples": [
  [10.5, 12.1, 9.8, 11.2, 10.0, 10.5, 9.9, 11.0],
  [10.6, 12.2, 9.9, 11.3, 10.1, 10.6, 10.0, 11.1],
  [10.4, 12.0, 9.7, 11.1, 9.9, 10.4, 9.8, 10.9]
]
```

## 3. Full Example Packet

```json
{
  "type": "eeg",
  "version": 1,
  "sequence": 42,
  "timestamp": 1707575321.123,
  "rate_code": 250,
  "channels": 4,
  "samples": [
    [100.1, -50.2, 30.5, 12.0],
    [101.2, -49.8, 31.0, 11.5]
  ]
}
```

## 4. Implementation Notes

### Transmitter / Server
- **MQTT**: The JSON string is published directly as the message payload.
- **Serial/TCP**: The JSON string is appended with `\n` (newline) before sending.

### Receiver
- **Auto-Detection**: The receiver detects JSON vs Binary format.
    - If the buffer contains `\n`, it attempts to parse the preceeding data as JSON.
    - If the buffer contains `0x00`, it parses as Binary (COBS).
- **Normalization**: The receiver ensures that `samples` is always processed as a list of lists, even if the sender accidentally sends a flat list for a single sample.
