"""
EEG Data Receiver and GUI Visualizer.

Receives EEG data from transmitter and displays real-time plots.
Uses robust stream buffering to handle TCP/Serial fragmentation.
"""

import sys
import socket
import serial
import threading
import argparse
import time
import queue
import traceback
from collections import deque
from typing import Deque, Optional, Callable, List, Dict

from gui_qt import run_gui

from common import config
from common.config import get_logger, setup_logging
from common.eeg_packet import eeg_parse_frame

logger = get_logger(__name__)

class StreamBuffer:
    """Handles stream buffering and frame extraction (splitting by 0x00)."""
    
    def __init__(self):
        self.buffer = bytearray()
        
    def add(self, data: bytes):
        """Add new raw data to buffer."""
        self.buffer.extend(data)
        
    def extract_frames(self) -> List[bytes]:
        """Extract all complete frames ending with 0x00."""
        frames = []
        while True:
            try:
                # Find delimiter
                idx = self.buffer.index(0x00)
                
                # Extract frame (including delimiter)
                frame = self.buffer[:idx+1]
                frames.append(bytes(frame))
                
                # Remove from buffer
                self.buffer = self.buffer[idx+1:]
                
            except ValueError:
                # No delimiter found, wait for more data
                break
        return frames

class EEGReceiver:
    """Receive and parse EEG data in a background thread."""
    
    def __init__(self, mode: str, **kwargs):
        self.mode = mode
        self.connection_args = kwargs
        
        self.connection = None
        self.is_connected = False
        self.stop_event = threading.Event()
        self.data_queue = queue.Queue(maxsize=2000) # Thread-safe queue for frames
        self.thread = None
        self.stream_buffer = StreamBuffer()
        
    def start(self):
        """Start receiving thread."""
        self.stop_event.clear()
        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.thread.start()
        logger.info("Receiver thread started.")
        
    def stop(self):
        """Stop receiving."""
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=1.0)
        self.close()
        
    def close(self):
        """Close connection."""
        if self.connection:
            try:
                self.connection.close()
            except Exception as e:
                logger.error(f"Error closing connection: {e}")
        self.is_connected = False
        
    def _connect(self):
        """Establish connection."""
        try:
            if self.mode == 'com':
                port = self.connection_args.get('port', config.COM_PORT)
                baud = self.connection_args.get('baudrate', config.COM_BAUDRATE)
                logger.info(f"Connecting to Serial {port}...")
                
                self.connection = serial.Serial(
                    port=port,
                    baudrate=baud,
                    timeout=1.0
                )
                self.is_connected = True
                
            elif self.mode == 'wifi':
                host = self.connection_args.get('host', config.WIFI_HOST)
                port = self.connection_args.get('port', config.WIFI_PORT)
                
                # Receiver acts as Server? Or Client?
                # Original code: Receiver was Server (bind/listen).
                # Wait, usually Transmitter is the one 'sending', so it might be Client connecting to Server?
                # Setup: Transmitter (Client) -> Receiver (Server) is common for IoT.
                # Original receiver.py: server_socket.bind... listen... accept...
                # So Receiver IS the Server.
                
                logger.info(f"Starting WiFi Server on {host}:{port}...")
                server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                server_socket.bind((host, port))
                server_socket.listen(1)
                
                logger.info("Waiting for transmitter to connect...")
                # This blocks, so we might want a timeout.
                server_socket.settimeout(2.0)
                
                while not self.stop_event.is_set():
                    try:
                        client, addr = server_socket.accept()
                        self.connection = client
                        self.is_connected = True
                        logger.info(f"Accepted connection from {addr}")
                        server_socket.close() # Close listener, we only want one client
                        break
                    except socket.timeout:
                        continue
                        
        except Exception as e:
            logger.error(f"Connection setup failed: {e}")
            self.is_connected = False

    def _run_loop(self):
        """Main receive loop."""
        self._connect()
        
        while not self.stop_event.is_set():
            if not self.is_connected:
                # Try to reconnect? For now, just exit or wait
                time.sleep(1)
                continue
                
            try:
                # Read Data
                data = None
                if self.mode == 'com':
                    if self.connection.in_waiting:
                        data = self.connection.read(self.connection.in_waiting)
                elif self.mode == 'wifi':
                    try:
                        data = self.connection.recv(1024)
                    except socket.timeout:
                        pass
                
                if not data:
                    time.sleep(0.01)
                    continue
                    
                # Process Data
                self.stream_buffer.add(data)
                frames = self.stream_buffer.extract_frames()
                
                for frame in frames:
                    try:
                        seq, ts, rate, samples = eeg_parse_frame(frame)
                        
                        packet = {
                            'sequence': seq,
                            'timestamp': ts, # ms
                            'rate_code': rate,
                            'data': samples
                        }
                        
                        if not self.data_queue.full():
                            self.data_queue.put(packet)
                            
                    except ValueError as e:
                        logger.warning(f"Frame parse error: {e}")
                        
            except Exception as e:
                logger.error(f"Receive loop error: {e}")
                self.is_connected = False
                # If WiFi, we might need to re-bind... handled by restart?
                # For simplicity, if connection breaks, we might stop.
                break

def main():
    parser = argparse.ArgumentParser(description='EEG Receiver')
    parser.add_argument('--mode', choices=['wifi', 'com'], default=config.TRANSMISSION_MODE)
    parser.add_argument('--host', default=config.WIFI_HOST)
    parser.add_argument('--port', type=int, default=config.WIFI_PORT)
    parser.add_argument('--com-port', default=config.COM_PORT)
    parser.add_argument('--baud', type=int, default=config.COM_BAUDRATE)
    parser.add_argument('--verbose', action='store_true')
    
    args = parser.parse_args()
    setup_logging(args.verbose)
    
    # Map kwargs
    conn_args = {}
    if args.mode == 'wifi':
        conn_args['host'] = args.host
        conn_args['port'] = args.port
    else:
        conn_args['port'] = args.com_port
        conn_args['baudrate'] = args.baud

    receiver = EEGReceiver(mode=args.mode, **conn_args)
    
    # Run Qt GUI
    run_gui(receiver)

if __name__ == "__main__":
    main()
