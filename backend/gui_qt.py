"""
PyQt6 GUI for EEG Visualization (Dock Layout).

Uses PyQtGraph for high-performance real-time plotting.
Features:
- Dockable layout (Time Series, Spectrum, Controls).
- Scrollable Control for high channel counts.
- Real-time FFT.
"""

import sys
import numpy as np
import pyqtgraph as pg
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QPushButton, QDockWidget, 
                             QScrollArea, QFrame, QSizePolicy, QCheckBox)
from PyQt6.QtCore import QTimer, Qt
from collections import deque
from typing import List, Deque, TYPE_CHECKING
try:
    from .common import config
    from .common.config import get_logger
except ImportError:
    from common import config
    from common.config import get_logger

if TYPE_CHECKING:
    from .receiver import EEGReceiver

logger = get_logger(__name__)

# Frequency Bands
BANDS = {
    'Delta': (0.5, 4, (255, 0, 0, 30)),      # Red
    'Theta': (4, 8, (255, 165, 0, 30)),      # Orange
    'Alpha': (8, 13, (0, 255, 0, 30)),       # Green
    'Beta': (13, 30, (0, 0, 255, 30)),       # Blue
    'Gamma': (30, 100, (128, 0, 128, 30))    # Purple
}

class EEGVisualizer(QMainWindow):
    """Main Window for EEG Visualization with Docking Layout."""
    
    def __init__(self, receiver: 'EEGReceiver'):
        super().__init__()
        self.receiver = receiver
        self.setWindowTitle("EEG Monitor Pro")
        self.resize(1600, 900)
        
        # Data storage
        self.num_channels = 1
        self.plot_len = 1250 # 5s @ 250Hz
        self.buffers: List[Deque] = []
        self.timestamps: Deque = deque(maxlen=self.plot_len)
        self.sample_count = 0
        self.last_ts = 0
        
        self._init_ui()
        
        # Timer (30 FPS)
        self.timer = QTimer()
        self.timer.timeout.connect(self._update_loop)
        self.timer.start(33) 
        
        # Start Receiver
        self.receiver.start()

    def _init_ui(self):
        """Setup Docks and Layouts."""
        # 1. Controls Dock (Top)
        self.dock_ctrl = QDockWidget("Controls", self)
        self.dock_ctrl.setAllowedAreas(Qt.DockWidgetArea.TopDockWidgetArea | Qt.DockWidgetArea.BottomDockWidgetArea)
        self.dock_ctrl.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures) # Fixed
        ctrl_widget = QWidget()
        self.dock_ctrl.setWidget(ctrl_widget)
        self.addDockWidget(Qt.DockWidgetArea.TopDockWidgetArea, self.dock_ctrl)
        
        ctrl_layout = QHBoxLayout(ctrl_widget)
        ctrl_layout.setContentsMargins(10, 5, 10, 5)
        
        self.lbl_status = QLabel("Status: Waiting...")
        self.lbl_status.setStyleSheet("font-weight: bold; color: orange; font-size: 14px;")
        ctrl_layout.addWidget(self.lbl_status)
        
        ctrl_layout.addStretch()
        
        self.lbl_msg = QLabel("Ready")
        self.lbl_msg.setStyleSheet("color: #888;")
        ctrl_layout.addWidget(self.lbl_msg)
        
        ctrl_layout.addSpacing(20)
        
        self.lbl_pkts = QLabel("Pkts: 0")
        ctrl_layout.addWidget(self.lbl_pkts)
        
        ctrl_layout.addSpacing(20)
        
        # Toggle Spectrum
        self.chk_fft = QCheckBox("Show Spectrum")
        self.chk_fft.setChecked(True)
        self.chk_fft.toggled.connect(self._toggle_spectrum)
        self.chk_fft.setStyleSheet("color: white; font-weight: bold;")
        ctrl_layout.addWidget(self.chk_fft)
        
        ctrl_layout.addSpacing(20)
        
        btn_exit = QPushButton("Exit System")
        btn_exit.setStyleSheet("background-color: #440000; color: white; padding: 5px;")
        btn_exit.clicked.connect(self.close)
        ctrl_layout.addWidget(btn_exit)

        # 2. Time Series (Central)
        # Use a ScrollArea to hold the GLW so we can have tall plots
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.setCentralWidget(self.scroll_area)
        
        # Container for GLW
        self.glw_container = QWidget()
        self.scroll_area.setWidget(self.glw_container)
        
        self.vbox_time = QVBoxLayout(self.glw_container)
        self.vbox_time.setContentsMargins(0,0,0,0)
        
        self.glw_time = pg.GraphicsLayoutWidget()
        self.glw_time.setBackground('k')
        self.vbox_time.addWidget(self.glw_time)
        
        # 3. Spectrum Dock (Right)
        self.dock_fft = QDockWidget("Spectral Analysis", self)
        self.dock_fft.setAllowedAreas(Qt.DockWidgetArea.RightDockWidgetArea | Qt.DockWidgetArea.LeftDockWidgetArea)
        self.glw_freq = pg.GraphicsLayoutWidget()
        self.glw_freq.setBackground('k')
        self.dock_fft.setWidget(self.glw_freq)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.dock_fft)
        
        # Init FFT Plot (Single view for Ch1 for now)
        self.p_fft = self.glw_freq.addPlot(title="PSD (Channel 1)")
        self.p_fft.setLabel('bottom', "Frequency", units='Hz')
        self.p_fft.setLogMode(x=False, y=True)
        self.p_fft.setXRange(0, 60)
        self.p_fft.showGrid(x=True, y=True, alpha=0.3)
        
        for name, (low, high, color) in BANDS.items():
            region = pg.LinearRegionItem([low, high], brush=color, movable=False)
            region.setMovable(False)
            self.p_fft.addItem(region)
            
        self.curve_fft = self.p_fft.plot(pen='w')
        
        # Store plot references
        self.time_plots = []
        self.time_curves = []

    def _init_time_plots(self, num_channels: int):
        """Initialize scrollable time series."""
        self.glw_time.clear()
        self.time_plots = []
        self.time_curves = []
        self.buffers = [deque(maxlen=self.plot_len) for _ in range(num_channels)]
        self.timestamps = deque(maxlen=self.plot_len)
        self.num_channels = num_channels
        
        # Calculate Height: at least 100px per channel
        # If 32 channels -> 3200px height
        total_height = max(800, num_channels * 120)
        self.glw_time.setMinimumHeight(total_height)
        
        for i in range(num_channels):
            p = self.glw_time.addPlot(row=i, col=0)
            p.showAxis('bottom', False)
            p.showAxis('left', True)
            p.setLabel('left', f"Ch{i+1}")
            p.setMenuEnabled(False)
            p.setMouseEnabled(x=False, y=False)
            
            # Colors: Green/Cyan alternate
            color = "#00FF00" if i % 2 == 0 else "#00FFFF"
            curve = p.plot(pen=pg.mkPen(color, width=1))
            
            self.time_plots.append(p)
            self.time_curves.append(curve)
            
            if i > 0:
                p.setXLink(self.time_plots[0])
                
        if self.time_plots:
            self.time_plots[-1].showAxis('bottom', True)
            
        self.lbl_msg.setText(f"Layout initialized for {num_channels} channels.")

    def _toggle_spectrum(self, checked: bool):
        """Show/Hide Spectrum Dock."""
        if checked:
            self.dock_fft.show()
        else:
            self.dock_fft.hide()

    def _update_loop(self):
        """Core update loop."""
        pkts = []
        try:
            for _ in range(100): 
                if self.receiver.data_queue.empty(): break
                pkts.append(self.receiver.data_queue.get_nowait())
        except Exception: pass
        
        if not pkts: return
        
        self.sample_count += len(pkts)
        self.lbl_pkts.setText(f"Pkts: {self.sample_count}")
        self.lbl_status.setText("Status: Receiving")
        self.lbl_status.setStyleSheet("font-weight: bold; color: #00FF00; font-size: 14px;")
        
        # Check Config
        first_chn = len(pkts[0]['data'])
        if first_chn != self.num_channels or not self.time_plots:
            self._init_time_plots(first_chn)
            
        # Add Data
        for pkt in pkts:
            # pkt['data'] is now List[List[float]] (Chunk of samples)
            for sample in pkt['data']:
                for i, val in enumerate(sample):
                    if i < len(self.buffers):
                        self.buffers[i].append(val)
                    
        # Update Time Plots
        for i, curve in enumerate(self.time_curves):
            if i < len(self.buffers):
                curve.setData(list(self.buffers[i]))
                
        # Update FFT (Ch1)
        if self.chk_fft.isChecked() and len(self.buffers) > 0 and len(self.buffers[0]) > 250:
            data = np.array(self.buffers[0])
            win = np.hanning(len(data))
            fft_data = np.fft.rfft(data * win)
            power = np.abs(fft_data)**2
            freqs = np.fft.rfftfreq(len(data), 1/250)
            self.curve_fft.setData(freqs[1:], power[1:]) # Skip DC

    def closeEvent(self, event):
        self.receiver.stop()
        event.accept()

def run_gui(receiver: 'EEGReceiver'):
    # Increase buffer size for remote desktop/performance
    pg.setConfigOptions(antialias=False) 
    app = QApplication(sys.argv)
    window = EEGVisualizer(receiver)
    window.show()
    sys.exit(app.exec())
