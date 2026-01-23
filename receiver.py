"""
EEG Data Receiver and GUI Visualizer
Receives EEG data from transmitter and displays real-time plots
"""

import json
import serial
import socket
import struct
import threading
import numpy as np
import argparse
from collections import deque
from typing import Deque, Optional, Callable

import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import tkinter as tk
from tkinter import ttk, messagebox


class EEGReceiver:
    """Receive EEG data from transmitter"""
    
    # Data format version for compatibility
    DATA_FORMAT_VERSION = 1
    
    def __init__(self, num_channels: int, reception_mode: str = 'wifi', **kwargs):
        """
        Initialize receiver.
        
        Args:
            num_channels: Number of EEG channels to expect
            reception_mode: 'com' or 'wifi'
            **kwargs: Additional arguments for the specific mode
        """
        self.num_channels = num_channels
        self.reception_mode = reception_mode
        self.connection = None
        self.is_connected = False
        self.data_queue: Deque = deque(maxlen=1000)  # Store last 1000 samples
        self.on_data_received: Optional[Callable] = None
        self.receiving_thread = None
        self.stop_receiving = False
        
        if reception_mode == 'com':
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
            print(f"✓ Listening on {port} at {baudrate} baud")
        except serial.SerialException as e:
            print(f"✗ Failed to connect to COM port: {e}")
            self.is_connected = False
    
    def _init_wifi_connection(self, kwargs):
        """Initialize WiFi socket server"""
        host = kwargs.get('host', 'localhost')
        port = kwargs.get('port', 5005)
        
        try:
            server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server_socket.bind((host, port))
            server_socket.listen(1)
            print(f"✓ Server listening on {host}:{port}")
            
            print("Waiting for transmitter connection...")
            self.connection, client_addr = server_socket.accept()
            print(f"✓ Connected to transmitter at {client_addr}")
            self.is_connected = True
        except socket.error as e:
            print(f"✗ Failed to establish WiFi connection: {e}")
            self.is_connected = False
    
    def _parse_json_packet(self, packet_str: str) -> Optional[dict]:
        """Parse JSON packet"""
        try:
            data = json.loads(packet_str.strip())
            return data
        except json.JSONDecodeError as e:
            print(f"✗ JSON parse error: {e}")
            return None
    
    def _parse_binary_packet(self, packet: bytes) -> Optional[dict]:
        """Parse binary packet"""
        try:
            if len(packet) < 8:
                return None
            
            format_version = packet[0]
            num_channels = packet[1]
            sampling_rate = struct.unpack('>H', packet[2:4])[0]
            timestamp = struct.unpack('>f', packet[4:8])[0]
            
            # Parse channel data
            data = []
            offset = 8
            for i in range(num_channels):
                value = struct.unpack('>f', packet[offset:offset+4])[0]
                data.append(value)
                offset += 4
            
            return {
                'format_version': format_version,
                'num_channels': num_channels,
                'sampling_rate': sampling_rate,
                'timestamp': timestamp,
                'data': data
            }
        except struct.error as e:
            print(f"✗ Binary parse error: {e}")
            return None
    
    def _receive_loop_wifi(self):
        """Receive data loop for WiFi"""
        buffer = b''
        
        while not self.stop_receiving and self.is_connected:
            try:
                chunk = self.connection.recv(1024)
                if not chunk:
                    break
                
                buffer += chunk
                
                # Try to parse JSON packets (delimited by newline)
                while b'\n' in buffer:
                    packet_str, buffer = buffer.split(b'\n', 1)
                    data = self._parse_json_packet(packet_str.decode('utf-8'))
                    
                    if data:
                        self.data_queue.append(data)
                        if self.on_data_received:
                            self.on_data_received(data)
            
            except Exception as e:
                print(f"✗ WiFi receive error: {e}")
                self.is_connected = False
                break
    
    def _receive_loop_com(self):
        """Receive data loop for COM port"""
        buffer = b''
        
        while not self.stop_receiving and self.is_connected:
            try:
                chunk = self.connection.read(1024)
                if not chunk:
                    continue
                
                buffer += chunk
                
                # Try to parse JSON packets (delimited by newline)
                while b'\n' in buffer:
                    packet_str, buffer = buffer.split(b'\n', 1)
                    data = self._parse_json_packet(packet_str.decode('utf-8'))
                    
                    if data:
                        self.data_queue.append(data)
                        if self.on_data_received:
                            self.on_data_received(data)
            
            except Exception as e:
                print(f"✗ COM receive error: {e}")
                self.is_connected = False
                break
    
    def start_receiving(self, callback: Optional[Callable] = None):
        """
        Start receiving data in background thread.
        
        Args:
            callback: Function to call when data is received
        """
        if not self.is_connected:
            print("✗ Not connected")
            return
        
        self.on_data_received = callback
        self.stop_receiving = False
        
        if self.reception_mode == 'com':
            self.receiving_thread = threading.Thread(target=self._receive_loop_com, daemon=True)
        else:
            self.receiving_thread = threading.Thread(target=self._receive_loop_wifi, daemon=True)
        
        self.receiving_thread.start()
        print("✓ Receiving data...")
    
    def stop_receiving_data(self):
        """Stop receiving data"""
        self.stop_receiving = True
        if self.receiving_thread:
            self.receiving_thread.join(timeout=2)
        print("✓ Stopped receiving")
    
    def get_data(self) -> deque:
        """Get received data queue"""
        return self.data_queue
    
    def close(self):
        """Close the connection"""
        self.stop_receiving_data()
        if self.connection:
            try:
                if self.reception_mode == 'com':
                    self.connection.close()
                else:
                    self.connection.close()
                self.is_connected = False
                print("✓ Connection closed")
            except Exception as e:
                print(f"✗ Error closing connection: {e}")


class EEGVisualizerGUI:
    """GUI for real-time EEG visualization"""
    
    def __init__(self, num_channels: int = 1, sampling_rate: int = 256,
                 reception_mode: str = 'wifi', **kwargs):
        """
        Initialize GUI.
        
        Args:
            num_channels: Number of channels
            sampling_rate: Sampling rate in Hz
            reception_mode: 'com' or 'wifi'
            **kwargs: Additional connection parameters
        """
        self.num_channels = num_channels
        self.sampling_rate = sampling_rate
        self.reception_mode = reception_mode
        
        # Create receiver
        self.receiver = EEGReceiver(num_channels, reception_mode, **kwargs)
        
        if not self.receiver.is_connected:
            raise RuntimeError("Failed to establish connection")
        
        # GUI setup
        self.root = tk.Tk()
        self.root.title(f"EEG Visualizer - {num_channels} channels")
        self.root.geometry("1200x700")
        
        # Setup figure
        self.fig, self.axes = plt.subplots(num_channels, 1, figsize=(10, 7), 
                                          sharex=True, squeeze=False)
        self.fig.tight_layout(pad=3)
        
        # Store data for plotting (keep last 5 seconds)
        self.max_points = sampling_rate * 5
        self.plot_data = [deque(maxlen=self.max_points) for _ in range(num_channels)]
        self.timestamps = deque(maxlen=self.max_points)
        
        # Canvas
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.root)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        
        # Control panel
        self.setup_control_panel()
        
        # Start receiving
        self.receiver.start_receiving(callback=self._on_data_received)
        
        # Animation
        self.ani = FuncAnimation(self.fig, self._update_plot, interval=100, 
                               blit=False, cache_frame_data=False)
        
        # Stats
        self.sample_count = 0
        self.last_update_time = 0
        
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)
    
    def setup_control_panel(self):
        """Setup control panel"""
        control_frame = ttk.Frame(self.root)
        control_frame.pack(side=tk.BOTTOM, fill=tk.X, padx=5, pady=5)
        
        # Status label
        self.status_label = ttk.Label(control_frame, text="Status: Connecting...", 
                                      foreground="blue")
        self.status_label.pack(side=tk.LEFT, padx=5)
        
        # Sample counter
        self.counter_label = ttk.Label(control_frame, text="Samples: 0")
        self.counter_label.pack(side=tk.LEFT, padx=5)
        
        # Data rate
        self.rate_label = ttk.Label(control_frame, text="Rate: 0 Hz")
        self.rate_label.pack(side=tk.LEFT, padx=5)
        
        # Stop button
        self.stop_button = ttk.Button(control_frame, text="Stop", 
                                     command=self.root.quit)
        self.stop_button.pack(side=tk.RIGHT, padx=5)
    
    def _on_data_received(self, data: dict):
        """Callback when data is received"""
        pass  # Data is stored in receiver.data_queue
    
    def _update_plot(self, frame):
        """Update plot with new data"""
        # Get all new data from queue
        data_received = False
        while len(self.receiver.get_data()) > 0:
            data = self.receiver.get_data().popleft()
            
            # Store channel data
            for ch in range(min(self.num_channels, len(data['data']))):
                self.plot_data[ch].append(data['data'][ch])
            
            self.timestamps.append(data['timestamp'])
            self.sample_count += 1
            data_received = True
        
        if data_received:
            # Update status
            self.status_label.config(text="Status: Receiving ✓", foreground="green")
            self.counter_label.config(text=f"Samples: {self.sample_count}")
            
            # Calculate data rate
            if len(self.timestamps) > 1:
                time_span = self.timestamps[-1] - self.timestamps[0]
                if time_span > 0:
                    rate = len(self.timestamps) / time_span
                    self.rate_label.config(text=f"Rate: {rate:.1f} Hz")
        else:
            self.status_label.config(text="Status: Waiting for data...", foreground="orange")
        
        # Update plots
        for ch in range(self.num_channels):
            ax = self.axes[ch, 0]
            ax.clear()
            
            if len(self.plot_data[ch]) > 0:
                y_data = list(self.plot_data[ch])
                x_data = np.arange(len(y_data))
                ax.plot(x_data, y_data, linewidth=0.8, color='blue')
                ax.set_ylabel(f'Channel {ch+1}', fontsize=8)
                ax.grid(True, alpha=0.3)
                ax.set_ylim(-300, 300)  # Typical EEG range in µV
            else:
                ax.text(0.5, 0.5, 'Waiting for data...', 
                       horizontalalignment='center', verticalalignment='center',
                       transform=ax.transAxes)
        
        self.axes[-1, 0].set_xlabel('Samples', fontsize=8)
        return self.axes.flatten()
    
    def _on_closing(self):
        """Handle window closing"""
        print("\nClosing application...")
        self.receiver.close()
        self.root.destroy()
    
    def run(self):
        """Run the GUI"""
        self.root.mainloop()


# Command-line interface
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='EEG Data Receiver and Visualizer')
    parser.add_argument('--channels', type=int, default=1, choices=[1, 16, 32],
                       help='Number of channels (default: 1)')
    parser.add_argument('--rate', type=int, default=256,
                       help='Sampling rate in Hz (default: 256)')
    parser.add_argument('--mode', type=str, default='wifi', choices=['com', 'wifi'],
                       help='Reception mode: com or wifi (default: wifi)')
    parser.add_argument('--port', type=str, default='COM3',
                       help='COM port (if using COM mode) or port number (default: COM3/5005)')
    parser.add_argument('--host', type=str, default='localhost',
                       help='Host address for WiFi mode (default: localhost)')
    parser.add_argument('--baudrate', type=int, default=115200,
                       help='Baud rate for COM mode (default: 115200)')
    
    args = parser.parse_args()
    
    try:
        # Create and run GUI
        if args.mode == 'com':
            gui = EEGVisualizerGUI(
                num_channels=args.channels,
                sampling_rate=args.rate,
                reception_mode='com',
                port=args.port,
                baudrate=args.baudrate
            )
        else:
            # For WiFi, port argument is used as the server port
            try:
                port_num = int(args.port)
            except ValueError:
                port_num = 5005
            
            gui = EEGVisualizerGUI(
                num_channels=args.channels,
                sampling_rate=args.rate,
                reception_mode='wifi',
                host=args.host,
                port=port_num
            )
        
        gui.run()
    
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
