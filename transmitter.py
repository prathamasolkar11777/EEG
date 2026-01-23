"""
EEG Data Transmitter
Sends synthetic EEG data over COM port (USB-UART) or WiFi
"""

import json
import serial
import socket
import struct
import time
import argparse
from eeg_generator import EEGDataGenerator
from typing import Optional

class EEGTransmitter:
    """Transmit EEG data over COM port or WiFi"""
    
    # Data format version for compatibility
    DATA_FORMAT_VERSION = 1
    
    def __init__(self, num_channels: int = 1, sampling_rate: int = 256,
                 transmission_mode: str = 'wifi', **kwargs):
        """
        Initialize transmitter.
        
        Args:
            num_channels: Number of EEG channels (1, 16, or 32)
            sampling_rate: Sampling rate in Hz
            transmission_mode: 'com' or 'wifi'
            **kwargs: Additional arguments for the specific mode
        """
        if transmission_mode not in ['com', 'wifi']:
            raise ValueError("transmission_mode must be 'com' or 'wifi'")
        
        self.num_channels = num_channels
        self.sampling_rate = sampling_rate
        self.transmission_mode = transmission_mode
        self.eeg_gen = EEGDataGenerator(num_channels, sampling_rate)
        self.connection = None
        self.is_connected = False
        
        if transmission_mode == 'com':
            self._init_com_connection(kwargs)
        else:
            self._init_wifi_connection(kwargs)
    
    def _init_com_connection(self, kwargs):
        """Initialize COM/Serial connection"""
        port = kwargs.get('port', 'COM3')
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
            print(f"✓ Connected to {port} at {baudrate} baud")
        except serial.SerialException as e:
            print(f"✗ Failed to connect to COM port: {e}")
            self.is_connected = False
    
    def _init_wifi_connection(self, kwargs):
        """Initialize WiFi socket connection"""
        host = kwargs.get('host', 'localhost')
        port = kwargs.get('port', 5005)
        
        try:
            self.connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.connection.connect((host, port))
            self.is_connected = True
            print(f"✓ Connected to {host}:{port} via WiFi")
        except socket.error as e:
            print(f"✗ Failed to connect via WiFi: {e}")
            self.is_connected = False
    
    def _create_packet(self, sample) -> bytes:
        """
        Create a data packet from EEG sample.
        
        Packet structure:
        - 1 byte: format version
        - 1 byte: number of channels
        - 2 bytes: sampling rate (uint16)
        - timestamp (4 bytes, float32)
        - channel data (num_channels * 4 bytes, float32 each)
        """
        packet = bytearray()
        
        # Header
        packet.append(self.DATA_FORMAT_VERSION)  # Format version
        packet.append(self.num_channels)  # Number of channels
        
        # Sampling rate (as uint16)
        packet.extend(struct.pack('>H', self.sampling_rate))
        
        # Timestamp
        timestamp = time.time()
        packet.extend(struct.pack('>f', timestamp))
        
        # Channel data
        for channel_value in sample:
            packet.extend(struct.pack('>f', float(channel_value)))
        
        return bytes(packet)
    
    def _create_json_packet(self, sample) -> bytes:
        """Create JSON-formatted packet (easier to debug)"""
        packet = {
            'format_version': self.DATA_FORMAT_VERSION,
            'num_channels': self.num_channels,
            'sampling_rate': self.sampling_rate,
            'timestamp': time.time(),
            'data': sample.tolist()
        }
        return json.dumps(packet).encode('utf-8') + b'\n'
    
    def send_sample(self, use_json: bool = True) -> bool:
        """
        Send a single EEG sample.
        
        Args:
            use_json: Use JSON format (True) or binary format (False)
            
        Returns:
            True if successful, False otherwise
        """
        if not self.is_connected:
            print("✗ Not connected")
            return False
        
        try:
            sample = self.eeg_gen.generate_sample()
            
            if use_json:
                packet = self._create_json_packet(sample)
            else:
                packet = self._create_packet(sample)
            
            if self.transmission_mode == 'com':
                self.connection.write(packet)
            else:
                self.connection.sendall(packet)
            
            return True
        except Exception as e:
            print(f"✗ Error sending data: {e}")
            self.is_connected = False
            return False
    
    def stream_data(self, duration: float = None, use_json: bool = True, 
                   verbose: bool = False):
        """
        Stream EEG data continuously.
        
        Args:
            duration: Duration to stream in seconds (None for infinite)
            use_json: Use JSON format (True) or binary format (False)
            verbose: Print status messages
        """
        if not self.is_connected:
            print("✗ Not connected. Cannot stream data.")
            return
        
        start_time = time.time()
        sample_count = 0
        
        print(f"Starting data stream ({self.num_channels} channels, {self.sampling_rate} Hz)...")
        
        try:
            while True:
                if duration and (time.time() - start_time) > duration:
                    break
                
                if self.send_sample(use_json=use_json):
                    sample_count += 1
                    
                    if verbose and sample_count % 100 == 0:
                        elapsed = time.time() - start_time
                        rate = sample_count / elapsed
                        print(f"Sent {sample_count} samples ({rate:.1f} Hz)")
                
                # Respect sampling rate
                time.sleep(1 / self.sampling_rate)
        
        except KeyboardInterrupt:
            print(f"\n✓ Stream stopped. Total samples sent: {sample_count}")
    
    def close(self):
        """Close the connection"""
        if self.connection:
            try:
                if self.transmission_mode == 'com':
                    self.connection.close()
                else:
                    self.connection.close()
                self.is_connected = False
                print("✓ Connection closed")
            except Exception as e:
                print(f"✗ Error closing connection: {e}")


# Command-line interface
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='EEG Data Transmitter')
    parser.add_argument('--channels', type=int, default=1, choices=[1, 16, 32],
                       help='Number of channels (default: 1)')
    parser.add_argument('--rate', type=int, default=256,
                       help='Sampling rate in Hz (default: 256)')
    parser.add_argument('--mode', type=str, default='wifi', choices=['com', 'wifi'],
                       help='Transmission mode: com or wifi (default: wifi)')
    parser.add_argument('--port', type=str, default='COM3',
                       help='COM port (if using COM mode) or port number (default: COM3/5005)')
    parser.add_argument('--host', type=str, default='localhost',
                       help='Host address for WiFi mode (default: localhost)')
    parser.add_argument('--baudrate', type=int, default=115200,
                       help='Baud rate for COM mode (default: 115200)')
    parser.add_argument('--duration', type=float, default=None,
                       help='Duration to stream in seconds (None for infinite)')
    parser.add_argument('--format', type=str, default='json', choices=['json', 'binary'],
                       help='Data format: json or binary (default: json)')
    parser.add_argument('--verbose', action='store_true',
                       help='Enable verbose output')
    
    args = parser.parse_args()
    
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
    use_json = args.format == 'json'
    tx.stream_data(duration=args.duration, use_json=use_json, verbose=args.verbose)
    tx.close()
