"""
EEG Data Transmitter.

Sends synthetic EEG data over COM port or WiFi using the robust EEG packet format.
"""

import sys
import time
import argparse
import socket
import serial
import traceback
from typing import Optional, Union

from eeg_generator import MockEEGGenerator
from common import config
from common.config import get_logger, setup_logging
from common.eeg_packet import eeg_build_frame
from common.eeg_loader import EEGFileLoader

logger = get_logger(__name__)

class EEGTransmitter:
    """Handles EEG data transmission with automatic reconnection."""
    
    def __init__(self, 
                 num_channels: int, 
                 sampling_rate: int,
                 mode: str, 
                 file_path: Optional[str] = None,
                 **kwargs):
        self.num_channels = num_channels
        self.sampling_rate = sampling_rate
        self.mode = mode
        self.connection_args = kwargs
        
        # Setup Data Source
        if file_path:
            logger.info(f"Using File Source: {file_path}")
            self.loader = EEGFileLoader(file_path, sampling_rate=sampling_rate)
            # Update num_channels from file
            file_ch = self.loader.get_num_channels()
            if self.num_channels != file_ch:
                logger.warning(f"Overriding channels {self.num_channels} -> {file_ch} from file.")
                self.num_channels = file_ch
            self.generator = self.loader.stream()
        else:
            logger.info("Using Mock Generator")
            self.mock_gen = MockEEGGenerator(num_channels, sampling_rate)
            self.generator = self.mock_gen.stream()
            
        # State
        self.connection: Union[socket.socket, serial.Serial, None] = None
        self.is_connected = False
        self.sequence = 0
        self.start_time = time.time()
        
        # Rate coding for header
        if sampling_rate == 250:
            self.rate_code = 0xFA
        elif sampling_rate == 500:
            self.rate_code = 0xF4
        else:
            self.rate_code = 0x00 # Custom/Other
            
    def __enter__(self):
        self.connect()
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        
    def connect(self):
        """Establish connection based on mode."""
        if self.is_connected:
            return

        try:
            if self.mode == 'com':
                port = self.connection_args.get('port', config.COM_PORT)
                baud = self.connection_args.get('baudrate', config.COM_BAUDRATE)
                logger.info(f"Connecting to Serial {port} @ {baud}...")
                
                self.connection = serial.Serial(
                    port=port,
                    baudrate=baud,
                    timeout=1.0
                )
                self.is_connected = True
                logger.info("Serial Connected.")
                
            elif self.mode == 'wifi':
                host = self.connection_args.get('host', config.WIFI_HOST)
                port = self.connection_args.get('port', config.WIFI_PORT)
                logger.info(f"Connecting to WiFi {host}:{port}...")
                
                self.connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.connection.connect((host, port))
                self.is_connected = True
                logger.info("WiFi Connected.")
                
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            self.is_connected = False
            # We don't raise here to allow retry logic in loop if needed, 
            # but for initial connect we might want to be strict.
            
    def close(self):
        """Cleanly close connection."""
        if self.connection:
            try:
                self.connection.close()
            except Exception as e:
                logger.error(f"Error closing connection: {e}")
        self.is_connected = False
        logger.info("Connection closed.")

    def send_packet(self) -> bool:
        """Generate and send one packet."""
        if not self.is_connected:
            return False
            
        try:
            # 1. Generate Data
            sample_uv = next(self.generator)
            
            # 2. Convert to Integers (Microvolts * 10 or similar? Protocol definition)
            # eeg_packet assumes signed 24-bit.
            # Let's map typical +/- 1000uV range to +/- 8388607
            # Factor: ~8000
            # Common gain factor for 24-bit ADCs (like ADS1299)
            # simple scaling: val * 100 to keep 2 decimals
            
            sample_int = [int(x * 100) for x in sample_uv] 
            
            # 3. Build Frame
            now_ms = int((time.time() - self.start_time) * 1000)
            
            packet = eeg_build_frame(
                sequence=self.sequence,
                timestamp_ms=now_ms,
                sample_rate_code=self.rate_code,
                samples=sample_int
            )
            
            # 4. Send
            if self.mode == 'com':
                self.connection.write(packet)
            else:
                self.connection.sendall(packet)
                
            self.sequence = (self.sequence + 1) % 256
            return True
            
        except Exception as e:
            logger.error(f"Send failed: {e}")
            self.is_connected = False
            self.close()
            return False

    def stream(self, duration: Optional[float] = None):
        """Main streaming loop."""
        logger.info("Starting stream...")
        start_time = time.time()
        packets_sent = 0
        
        while True:
            # Duration check
            if duration and (time.time() - start_time) > duration:
                break
                
            # Reconnection logic
            if not self.is_connected:
                logger.warning("Connection lost. Retrying in 2s...")
                time.sleep(2)
                self.connect()
                continue
                
            # Send
            if self.send_packet():
                packets_sent += 1
                if packets_sent % self.sampling_rate == 0:
                    logger.debug(f"Sent {packets_sent} packets...")
                    
            # Rate limiting
            # Simple sleep is inaccurate, but sufficient for this demo.
            #Ideally use a precise timer loop.
            time.sleep(1.0 / self.sampling_rate)

def main():
    parser = argparse.ArgumentParser(description="EEG Transmitter")
    parser.add_argument('--mode', choices=['com', 'wifi'], default=config.TRANSMISSION_MODE, help="Transmission mode")
    parser.add_argument('--port', default=config.COM_PORT, help="COM port (for com mode)")
    parser.add_argument('--host', default=config.WIFI_HOST, help="Target Host (for wifi mode)")
    parser.add_argument('--channels', type=int, default=config.NUM_CHANNELS, help="Number of channels")
    parser.add_argument('--file', type=str, default=None, help="Path to CSV file for playback")
    parser.add_argument('--baud', type=int, default=config.COM_BAUDRATE, help="Baudrate for COM mode")
    parser.add_argument('--wifi-port', type=int, default=config.WIFI_PORT, help="Port for WiFi mode")
    parser.add_argument('--verbose', action='store_true')
    parser.add_argument('--duration', type=float, default=None)
    
    args = parser.parse_args()
    
    setup_logging(args.verbose)
    
    conn_kwargs = {}
    if args.mode == 'com':
        conn_kwargs['port'] = args.port
        conn_kwargs['baudrate'] = args.baud
    else: # wifi
        conn_kwargs['host'] = args.host
        conn_kwargs['port'] = args.wifi_port
        
    transmitter = EEGTransmitter(
        num_channels=args.channels,
        sampling_rate=config.SAMPLING_RATE,
        mode=args.mode,
        file_path=args.file,
        **conn_kwargs
    )
    
    try:
        with transmitter:
            transmitter.stream(args.duration)
    except KeyboardInterrupt:
        logger.info("Stopped by user.")
    except Exception as e:
        logger.critical(f"Fatal error: {e}")
        traceback.print_exc()

if __name__ == "__main__":
    main()
