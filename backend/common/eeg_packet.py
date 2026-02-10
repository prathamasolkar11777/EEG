"""
EEG Packet Encoder/Decoder.

Implements robust encoding/decoding of EEG data frames with:
- COBS framing with 0x00 delimiter
- CRC-16-CCITT-FALSE validation
- Signed 24-bit sample handling
- Strict format validation
"""

import struct
from typing import Tuple, List, Optional
import math

# Use the same CRC-16-CCITT-FALSE implementation
def crc16_ccitt_false(data: bytes) -> int:
    """
    Calculate CRC-16-CCITT-FALSE over data.
    Poly=0x1021, init=0xFFFF, refin=False, refout=False, xorout=0x0000
    """
    crc = 0xFFFF
    for byte in data:
        crc ^= (byte << 8)
        for _ in range(8):
            crc <<= 1
            if crc & 0x10000:
                crc ^= 0x1021
            crc &= 0xFFFF
    return crc

# COBS Implementation
def cobs_encode(data: bytes) -> bytes:
    """
    COBS (Consistent Overhead Byte Stuffing) encode.
    Returns the encoded bytes. Does NOT append the zero delimiter.
    """
    if not data:
        return b'\x01'
    
    encoded = bytearray()
    i = 0
    while i < len(data):
        block_len = 0
        while i + block_len < len(data) and data[i + block_len] != 0x00:
            block_len += 1
            if block_len == 254: # Max block length in COBS
                break
        
        encoded.append(block_len + 1)
        encoded.extend(data[i:i + block_len])
        i += block_len
        if i < len(data) and data[i] == 0x00:
            i += 1
            if i == len(data):
                # Trailing zero means an empty block follows
                encoded.append(0x01)
            
    return bytes(encoded)

def cobs_decode(data: bytes) -> bytes:
    """
    COBS decode.
    Args:
        data: COBS-encoded bytes (must NOT include the trailing zero delimiter)
    """
    if not data:
        raise ValueError("Empty COBS data")
    
    decoded = bytearray()
    i = 0
    while i < len(data):
        block_len = data[i]
        if block_len == 0:
            raise ValueError("Invalid COBS: block length cannot be 0")
        
        i += 1
        if i + block_len - 1 > len(data):
            raise ValueError("Invalid COBS: block exceeds data length")
        
        chunk = data[i:i + block_len - 1]
        decoded.extend(chunk)
        i += block_len - 1
        
        if i < len(data):
            decoded.append(0x00)
            
    return bytes(decoded)

# 24-bit integer conversion
def be24_to_s32(b0: int, b1: int, b2: int) -> int:
    """Convert 3 big-endian bytes to signed 32-bit integer."""
    x = (b0 << 16) | (b1 << 8) | b2
    if x & 0x800000:
        x -= 0x1000000
    return x

def s32_to_be24(value: int) -> Tuple[int, int, int]:
    """Convert signed 32-bit integer to 3 big-endian bytes."""
    # Clamp to 24-bit signed range
    if value < -8388608: value = -8388608
    if value > 8388607: value = 8388607
    
    if value < 0:
        x = value + 0x1000000
    else:
        x = value
        
    return (x >> 16) & 0xFF, (x >> 8) & 0xFF, x & 0xFF

# Packet Construction
def eeg_build_frame(
    sequence: int,
    timestamp_ms: int,
    sample_rate_code: int,
    samples: List[int],
    flags: int = 0x03,
) -> bytes:
    """
    Build a complete EEG frame with COBS encoding.
    
    Packet Structure (Decoded):
    [0] Packet Type (0x01)
    [1] Version (0x01)
    [2] Sequence (u8)
    [3-6] Timestamp (u32 big-endian, milliseconds)
    [7] Sample Rate Code
    [8] Channel Count (u8)
    [9] Flags
    [10] Reserved (0x00)
    [11...] Data Samples (3 bytes per channel)
    [End-2, End-1] CRC16
    """
    channel_count = len(samples)
    if channel_count > 32:
        raise ValueError(f"Too many channels: {channel_count} (max 32)")
        
    payload = bytearray()
    payload.append(0x01)             # Packet Type
    payload.append(0x01)             # Version
    payload.append(sequence & 0xFF)
    payload.extend(struct.pack('>I', timestamp_ms & 0xFFFFFFFF))
    payload.append(sample_rate_code)
    payload.append(channel_count)
    payload.append(flags)
    payload.append(0x00)             # Reserved
    
    for sample in samples:
        b0, b1, b2 = s32_to_be24(sample)
        payload.extend([b0, b1, b2])
        
    crc = crc16_ccitt_false(payload)
    payload.extend(struct.pack('>H', crc))
    
    encoded = cobs_encode(payload)
    return encoded + b'\x00'

def eeg_parse_frame(frame: bytes) -> Tuple[int, int, int, List[int]]:
    """
    Parse a complete EEG frame.
    Returns: (sequence, timestamp_ms, sample_rate_code, samples_list)
    """
    if not frame or frame[-1] != 0x00:
        raise ValueError("Frame must end with 0x00 delimiter")
        
    try:
        payload = cobs_decode(frame[:-1])
    except ValueError as e:
        raise ValueError(f"COBS decode error: {e}")
        
    if len(payload) < 13: # Header(11) + CRC(2) min
        raise ValueError("Payload too short")
        
    # Header Parsing
    if payload[0] != 0x01: raise ValueError("Invalid Packet Type")
    if payload[1] != 0x01: raise ValueError("Invalid Version")
    
    sequence = payload[2]
    timestamp_ms = struct.unpack('>I', payload[3:7])[0]
    sample_rate_code = payload[7]
    channel_count = payload[8]
    flags = payload[9]
    # reserved = payload[10]
    
    expected_len = 11 + (channel_count * 3) + 2
    if len(payload) != expected_len:
        raise ValueError(f"Payload length mismatch: got {len(payload)}, expected {expected_len}")
        
    # Verify CRC
    data_for_crc = payload[:-2]
    received_crc = struct.unpack('>H', payload[-2:])[0]
    calculated_crc = crc16_ccitt_false(data_for_crc)
    
    if received_crc != calculated_crc:
        raise ValueError("CRC mismatch")
        
    # Extract Samples
    samples = []
    offset = 11
    for _ in range(channel_count):
        b0, b1, b2 = payload[offset], payload[offset+1], payload[offset+2]
        samples.append(be24_to_s32(b0, b1, b2))
        offset += 3
        
    return sequence, timestamp_ms, sample_rate_code, samples
