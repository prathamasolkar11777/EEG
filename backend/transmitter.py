# -*- coding: utf-8 -*-
"""
EEG Data Transmitter
Sends synthetic EEG data over COM port (USB-UART) or WiFi using EEG packet format
"""

import serial
import socket
import time
import argparse
import json
from .eeg_generator import MockEEGGenerator as EEGDataGenerator
from .common.eeg_packet import eeg_build_frame
from typing import Optional
import importlib
from .common import config


class EEGTransmitter:
    """Transmit EEG data over COM port or WiFi using EEG packet format"""
    
    # EEG packet format constants
    SAMPLE_RATE_250HZ = 0xFA
    SAMPLE_RATE_500HZ = 0xF4
    PACKET_TYPE = 0x01
    VERSION = 0x01
    CHANNEL_COUNT = 0x08  # Must be 8
    FLAGS = 0x03  # Bit 0: signed 24-bit, Bit 1: big-endian
    
    def __init__(self, num_channels: int = 8, sampling_rate: int = 256,
                 transmission_mode: str = 'wifi', **kwargs):
        """
        Initialize transmitter.
        
        Args:
            num_channels: Number of EEG channels (8, 16, or 32)
            sampling_rate: Sampling rate in Hz (250 or 500 supported)
            transmission_mode: 'com' or 'wifi'
            **kwargs: Additional arguments for the specific mode
        """
        if num_channels not in [8, 16, 32]:
            raise ValueError("Number of channels must be 8, 16, or 32")
        self.num_channels = num_channels
        
        if transmission_mode not in ['com', 'wifi']:
            raise ValueError("transmission_mode must be 'com' or 'wifi'")
        
        if sampling_rate not in [250, 500]:
            raise ValueError("Sampling rate must be 250 or 500 Hz")
        
        self.sampling_rate = sampling_rate
        self.sample_rate_code = self.SAMPLE_RATE_250HZ if sampling_rate == 250 else self.SAMPLE_RATE_500HZ
        self.transmission_mode = transmission_mode
        self.eeg_gen = EEGDataGenerator(num_channels, sampling_rate)
        self.connection = None
        self.is_connected = False
        self.sequence = 0
        self.start_time = time.time()
        
        if transmission_mode == 'com':
            self._init_com_connection(kwargs)
        else:
            self._init_wifi_connection(kwargs)
    
    def _init_com_connection(self, kwargs):
        """Initialize COM/Serial connection"""
        port = kwargs.get('port', 'COM6')
        baudrate = kwargs.get('baudrate', 115200)
        timeout = kwargs.get('timeout', 1.0)
        
        try:
            self.connection = serial.Serial(
                port=port,
                baudrate=baudrate,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=timeout
            )
            self.is_connected = True
            print(f"? Connected to {port} at {baudrate} baud")
        except serial.SerialException as e:
            print(f"? Failed to connect to COM port: {e}")
            self.is_connected = False
    
    def _init_wifi_connection(self, kwargs):
        """Initialize WiFi socket connection"""
        host = kwargs.get('host', 'localhost')
        port = kwargs.get('port', 5005)
        
        try:
            self.connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.connection.connect((host, port))
            self.is_connected = True
            print(f"? Connected to {host}:{port} via WiFi")
        except socket.error as e:
            print(f"? Failed to connect via WiFi: {e}")
            self.is_connected = False
    
    def _create_packet(self, sample) -> bytes:
        """
        Create an EEG packet frame per specification.
        
        Uses COBS framing with 0x00 delimiter and CRC-16-CCITT-FALSE.
        
        Args:
            sample: 8-channel EEG sample (array-like)
            
        Returns:
            COBS-encoded frame with trailing 0x00 delimiter
        """
        # Convert floating-point samples to signed 24-bit integers
        # Typical EEG range: -1000 to +1000 ï¿½V, map to 24-bit range
        samples_int24 = []
        for value in sample:
            # Scale from float to 24-bit signed (-8388608 to 8388607)
            int_value = int(value * 8388607 / 1000.0)  # Normalize to 1mV = 8388.607 units
            int_value = max(-8388608, min(8388607, int_value))  # Clamp to 24-bit range
            samples_int24.append(int_value)
        
        # Calculate timestamp in microseconds since start
        elapsed = time.time() - self.start_time
        timestamp_us = int(elapsed * 1_000_000) & 0xFFFFFFFF  # Keep in 32-bit range
        
        # Build frame
        frame = eeg_build_frame(
            sequence=self.sequence,
            timestamp_us=timestamp_us,
            sample_rate_code=self.sample_rate_code,
            samples=samples_int24,
            flags=self.FLAGS
        )
        
        # Increment sequence for next packet
        self.sequence = (self.sequence + 1) & 0xFF
        
        return frame
    
    def _create_json_packet(self, sample) -> bytes:
        """Create standard JSON-formatted packet"""
        # Create packet dict matching the spec
        packet = {
            'type': 'eeg', # Explicit type
            'version': self.VERSION,
            'sequence': self.sequence,
            'timestamp': time.time() - self.start_time, # Relative time in seconds
            'rate_code': self.sample_rate_code,
            'channels': self.num_channels,
            'samples': sample.tolist() if hasattr(sample, 'tolist') else list(sample)
        }
        
        # Increment sequence
        self.sequence = (self.sequence + 1) & 0xFF
        
        return json.dumps(packet).encode('utf-8') + b'\n'
    
    def send_sample(self, use_json: bool = True) -> bool:
        """
        Send a single EEG sample.
        
        Args:
            use_json: Ignored (now uses EEG packet format)
            
        Returns:
            True if successful, False otherwise
        """
        if not self.is_connected:
            print("Not connected")
            return False
        
        try:
            sample = self.eeg_gen.generate_sample()
            if use_json:
                packet = self._create_json_packet(sample)
            else:
                packet = self._create_packet(sample)
            
            if self.transmission_mode == 'com':
                bytes_sent = self.connection.write(packet)
                # Debug: print first few packets or if explicitly requested
                if self.sequence <= 3:
                     print(f"[TX] Sent {'JSON' if use_json else 'Binary'} packet {self.sequence}: {len(packet)} bytes")
            else:
                self.connection.sendall(packet)
                if self.sequence <= 3:
                    print(f"[TX] Sent {'JSON' if use_json else 'Binary'} packet {self.sequence}: {len(packet)} bytes via WiFi")
            
            return True
        except Exception as e:
            print(f"Error sending data: {e}")
            self.is_connected = False
            return False
    
    def stream_data(self, duration: float = None, use_json: bool = True, 
                   verbose: bool = False):
        """
        Stream EEG data continuously.
        
        Args:
            duration: Duration to stream in seconds (None for infinite)
            use_json: Ignored (now uses EEG packet format)
            verbose: Print status messages
        """
        if not self.is_connected:
            print("? Not connected. Cannot stream data.")
            return
        
        start_time = time.time()
        sample_count = 0
        
        print(f"Starting data stream ({self.num_channels} channels, {self.sampling_rate} Hz)...")
        print(f"Using EEG packet format: COBS+0x00, CRC-16-CCITT-FALSE")
        
        try:
            while True:
                if duration and (time.time() - start_time) > duration:
                    break
                
                # Reload config to check for mode switches (simulating real-time switch)
                # In a real app, this might be event-driven or less frequent
                if sample_count % 10 == 0:
                    importlib.reload(config)
                
                # Check format
                current_format = config.DATA_FORMAT
                
                if self.send_sample(use_json=(current_format == 'json')):
                    sample_count += 1
                    
                    if verbose and sample_count % 100 == 0:
                        elapsed = time.time() - start_time
                        rate = sample_count / elapsed
                        print(f"Sent {sample_count} packets ({rate:.1f} Hz) | Format: {current_format}")
                
                # Respect sampling rate
                time.sleep(1 / self.sampling_rate)
        
        except KeyboardInterrupt:
            print(f"\n? Stream stopped. Total packets sent: {sample_count}")
    
    def close(self):
        """Close the connection"""
        if self.connection:
            try:
                if self.transmission_mode == 'com':
                    self.connection.close()
                else:
                    self.connection.close()
                self.is_connected = False
                print("? Connection closed")
            except Exception as e:
                print(f"? Error closing connection: {e}")


# Command-line interface
def main():
    parser = argparse.ArgumentParser(description='EEG Data Transmitter (EEG Packet Format)')
    parser.add_argument('--channels', type=int, default=8, choices=[8, 16, 32],
                       help='Number of channels (8, 16, or 32; default: 8)')
    parser.add_argument('--rate', type=int, default=250, choices=[250, 500],
                       help='Sampling rate in Hz (250 or 500, default: 250)')
    parser.add_argument('--mode', type=str, default='wifi', choices=['com', 'wifi'],
                       help='Transmission mode: com or wifi (default: wifi)')
    parser.add_argument('--port', type=str, default='COM6',
                       help='COM port (if using COM mode) or port number (default: COM6/5005)')
    parser.add_argument('--host', type=str, default='localhost',
                       help='Host address for WiFi mode (default: localhost)')
    parser.add_argument('--baudrate', type=int, default=115200,
                       help='Baud rate for COM mode (default: 115200)')
    parser.add_argument('--duration', type=float, default=None,
                       help='Duration to stream in seconds (None for infinite)')
    parser.add_argument('--verbose', action='store_true',
                       help='Enable verbose output')
    
    args = parser.parse_args()
    
    # Validate sampling rate
    if args.rate not in [250, 500]:
        args.rate = 250  # Adjust to nearest valid rate
        print("? Adjusting rate to 250 Hz (maps to 250 Hz code 0xFA)")
    
    # Create transmitter
    if args.mode == 'com':
        tx = EEGTransmitter(
            num_channels=args.channels,
            sampling_rate=args.rate,
            transmission_mode='com',
            port=args.port,
            baudrate=args.baudrate
        )
    else:
        # For WiFi, port argument is used as the server port
        try:
            port_num = int(args.port)
        except ValueError:
            port_num = 5005
        
        tx = EEGTransmitter(
            num_channels=args.channels,
            sampling_rate=args.rate,
            transmission_mode='wifi',
            host=args.host,
            port=port_num
        )
    
    # Stream data
    tx.stream_data(duration=args.duration, verbose=args.verbose)
    tx.close()

if __name__ == "__main__":
    main()
