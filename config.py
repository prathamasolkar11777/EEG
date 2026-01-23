"""
Configuration file for EEG system
"""

# Transmission settings
TRANSMISSION_MODE = 'wifi'  # 'com' or 'wifi'

# WiFi settings
WIFI_HOST = 'localhost'
WIFI_PORT = 5005

# COM settings
COM_PORT = 'COM3'
COM_BAUDRATE = 115200
COM_TIMEOUT = 1.0

# EEG settings
NUM_CHANNELS = 1  # 1, 16, or 32
SAMPLING_RATE = 256  # Hz

# Data format
DATA_FORMAT = 'json'  # 'json' or 'binary'

# Display settings
DISPLAY_DURATION = 5  # seconds of data to display
PLOT_UPDATE_INTERVAL = 100  # milliseconds
