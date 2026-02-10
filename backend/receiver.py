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
import json
import paho.mqtt.client as mqtt
from collections import deque
from typing import Deque, Optional, Callable, List, Dict

try:
    from gui_qt import run_gui
except ImportError:
    from .gui_qt import run_gui

try:
    from .common import config
    from .common.config import get_logger, setup_logging
    from .common.eeg_packet import eeg_parse_frame
except ImportError:
    from common import config
    from common.config import get_logger, setup_logging
    from common.eeg_packet import eeg_parse_frame

logger = get_logger(__name__)

class StreamBuffer:
    """Handles stream buffering and frame extraction (Binary 0x00 or JSON \\n)."""
    
    def __init__(self):
        self.buffer = bytearray()
        
    def add(self, data: bytes):
        """Add new raw data to buffer."""
        self.buffer.extend(data)
        
    def extract_frames(self) -> List[tuple]:
        """
        Extract all complete frames.
        Returns list of (format_type, payload_bytes).
        format_type: 'binary' or 'json'
        """
        frames = []
        while True:
            # Look for delimiters
            try:
                idx_bin = self.buffer.find(0x00)
            except ValueError:
                idx_bin = -1
                
            try:
                idx_json = self.buffer.find(b'\n')
            except ValueError:
                idx_json = -1
            
            # If no delimiters, wait for more data
            if idx_bin == -1 and idx_json == -1:
                break
            
            # Determine which comes first
            if idx_bin != -1 and (idx_json == -1 or idx_bin < idx_json):
                # Binary Frame found
                frame = self.buffer[:idx_bin+1]
                frames.append(('binary', bytes(frame)))
                self.buffer = self.buffer[idx_bin+1:]
                
            elif idx_json != -1:
                # JSON Frame found
                frame = self.buffer[:idx_json+1]
                frames.append(('json', bytes(frame)))
                self.buffer = self.buffer[idx_json+1:]
                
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
            if self.mode == 'mqtt':
                self._connect_mqtt()
                return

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
                
                logger.info(f"Starting WiFi Server on {host}:{port}...")
                server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                server_socket.bind((host, port))
                server_socket.listen(1)
                
                logger.info("Waiting for transmitter to connect...")
                server_socket.settimeout(2.0)
                
                while not self.stop_event.is_set():
                    try:
                        client, addr = server_socket.accept()
                        self.connection = client
                        self.is_connected = True
                        logger.info(f"Accepted connection from {addr}")
                        server_socket.close() # Close listener
                        break
                    except socket.timeout:
                        continue
                        
        except Exception as e:
            logger.error(f"Connection setup failed: {e}")
            self.is_connected = False

    def _on_mqtt_message(self, client, userdata, msg):
        """Callback for MQTT messages."""
        try:
            # Direct parse for MQTT
            packet = self._parse_json_frame(msg.payload)
            if packet and not self.data_queue.full():
                self.data_queue.put(packet)
        except Exception as e:
            logger.warning(f"MQTT Message Error: {e}")

    def _connect_mqtt(self):
        """Connect to MQTT Broker."""
        try:
            host = self.connection_args.get('host', 'localhost')
            port = self.connection_args.get('port', 1883)
            topic = self.connection_args.get('topic', 'brainvigil/eeg/data')
            
            self.mqtt_client = mqtt.Client()
            self.mqtt_client.on_message = self._on_mqtt_message
            self.mqtt_client.connect(host, port, 60)
            self.mqtt_client.subscribe(topic)
            self.mqtt_client.loop_start()
            
            self.connection = self.mqtt_client
            self.is_connected = True
            logger.info(f"Connected to MQTT Broker {host}:{port}, subscribed to {topic}")
        except Exception as e:
            logger.error(f"MQTT Connection Failed: {e}")
            self.is_connected = False



    def _parse_json_frame(self, frame: bytes) -> dict:
        """Parse JSON frame."""
        try:
            # Decode and parse
            text = frame.decode('utf-8').strip()
            if not text:
                return None
            data = json.loads(text)
            
            # Validate structure
            required = ['sequence', 'timestamp', 'samples']
            if not all(k in data for k in required):
                logger.warning("JSON packet missing fields")
                return None
                
            samples = data['samples']
            # Normalize to 2D list (List[Sample])
            if isinstance(samples, list) and len(samples) > 0:
                if isinstance(samples[0], (int, float)):
                    # 1D List (Single Sample) -> Wrap
                    samples = [samples]
                # Else 2D List (Chunk) -> Keep as is
            
            return {
                'sequence': data['sequence'],
                'timestamp': data['timestamp'] * 1000, # Convert to ms for compatibility
                'rate_code': data.get('rate_code', 0), # Optional if missing
                'data': samples
            }
        except json.JSONDecodeError as e:
            logger.warning(f"JSON Parse Error: {e}")
            return None
        except Exception as e:
            logger.warning(f"JSON Frame Error: {e}")
            return None

    def _run_loop(self):
        """Main receive loop."""
        import json # Ensure json is imported
        self._connect()
        
        while not self.stop_event.is_set():
            if not self.is_connected:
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
                        if not data: # Connection closed
                            logger.info("Connection closed by peer")
                            self.is_connected = False
                            continue
                    except socket.timeout:
                        pass
                    except ConnectionResetError:
                        self.is_connected = False
                        continue

                elif self.mode == 'mqtt':
                    # MQTT uses callbacks, main loop just keeps thread alive
                    time.sleep(1) 
                    if not self.connection.is_connected(): # Check if we need to reconnect?
                        # paho-mqtt loop_start handles reconnection usually.
                        pass
                    continue
                
                if not data:
                    time.sleep(0.01)
                    continue
                    
                # Process Data
                self.stream_buffer.add(data)
                frames = self.stream_buffer.extract_frames()
                
                for fmt, frame_bytes in frames:
                    try:
                        packet = None
                        
                        if fmt == 'binary':
                            seq, ts, rate, samples = eeg_parse_frame(frame_bytes)
                            packet = {
                                'sequence': seq,
                                'timestamp': ts,
                                'rate_code': rate,
                                'data': [samples] # Wrap single sample in list to mimic chunk
                            }
                        elif fmt == 'json':
                            packet = self._parse_json_frame(frame_bytes)
                        
                        if packet and not self.data_queue.full():
                            self.data_queue.put(packet)
                            
                    except ValueError as e:
                        logger.warning(f"Frame parse error ({fmt}): {e}")
                        
            except Exception as e:
                logger.error(f"Receive loop error: {e}")
                self.is_connected = False
                break

def main():
    parser = argparse.ArgumentParser(description='EEG Receiver')
    parser.add_argument('--mode', choices=['wifi', 'com', 'mqtt'], default='wifi')
    parser.add_argument('--host', default=config.WIFI_HOST)
    parser.add_argument('--port', type=int, default=config.WIFI_PORT)
    parser.add_argument('--com-port', default=config.COM_PORT)
    parser.add_argument('--baud', type=int, default=config.COM_BAUDRATE)
    parser.add_argument('--topic', default='brainvigil/eeg/data', help='MQTT topic to subscribe to')
    parser.add_argument('--verbose', action='store_true')
    
    args = parser.parse_args()
    setup_logging(args.verbose)
    
    # Map kwargs
    conn_args = {}
    if args.mode == 'wifi':
        conn_args['host'] = args.host
        conn_args['port'] = args.port
    elif args.mode == 'com':
        conn_args['port'] = args.com_port
        conn_args['baudrate'] = args.baud
    elif args.mode == 'mqtt':
        conn_args['host'] = args.host # broker host
        conn_args['port'] = 1883      # default mqtt port or add arg? 
        # Using wifi port arg for mqtt port if not standard, or assume 1883
        # Let's assume user passes broker port in --port if mqtt
        conn_args['port'] = args.port if args.port != 5005 else 1883 
        conn_args['topic'] = args.topic

    receiver = EEGReceiver(mode=args.mode, **conn_args)
    
    # Run Qt GUI
    run_gui(receiver)

if __name__ == "__main__":
    main()
