"""
Configuration file for EEG system.

This module consolidates all configuration parameters and sets up logging.
"""

import logging
import sys

# =============================================================================
# Logging Configuration
# =============================================================================
def setup_logging(verbose: bool = False):
    """
    Configure logging settings.
    
    Args:
        verbose: If True, set log level to DEBUG, else INFO.
    """
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(asctime)s | %(levelname)8s | %(name)s | %(message)s',
        datefmt='%H:%M:%S',
        stream=sys.stdout
    )

def get_logger(name: str) -> logging.Logger:
    """Get a logger instance with the specified name."""
    return logging.getLogger(name)

# =============================================================================
# Transmission Settings
# =============================================================================
# Default transmission mode ('com' or 'wifi')
TRANSMISSION_MODE = 'wifi' 

# =============================================================================
# WiFi Settings
# =============================================================================
# Host address for WiFi connection (localhost is safer default for dev/test)
WIFI_HOST = 'localhost'
WIFI_PORT = 5005

# =============================================================================
# COM / Serial Settings
# =============================================================================
COM_PORT = 'COM3'
COM_BAUDRATE = 115200
COM_TIMEOUT = 1.0

# =============================================================================
# EEG Data Settings
# =============================================================================
# Number of channels (1, 16, or 32 supported, but dynamic now)
NUM_CHANNELS = 1

# Sampling rate in Hz
SAMPLING_RATE = 256

# Data format ('json' or 'binary')
# Binary is preferred for performance and was the source of bugs when mismatched
DATA_FORMAT = 'binary'

# =============================================================================
# Display / Visualization Settings
# =============================================================================
# Window size in seconds for the real-time plot
DISPLAY_DURATION = 5

# GUI update interval in milliseconds
PLOT_UPDATE_INTERVAL = 100
