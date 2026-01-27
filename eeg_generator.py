"""
Synthetic EEG Data Generator.

Generates realistic EEG data for adjustable number of channels.
"""

import numpy as np
import time
from typing import Generator, List, Tuple
from common.config import get_logger

logger = get_logger(__name__)

class MockEEGGenerator:
    """Generate synthetic EEG data with multiple channel support."""
    
    def __init__(self, num_channels: int = 1, sampling_rate: int = 256):
        """
        Initialize EEG generator.
        
        Args:
            num_channels: Number of channels (1 to 32 supported)
            sampling_rate: Sampling rate in Hz
        """
        self.num_channels = num_channels
        self.sampling_rate = sampling_rate
        self.duration_per_sample = 1.0 / sampling_rate
        self.time_counter = 0
        
        logger.info(f"Initialized EEG Generator: {num_channels} channels @ {sampling_rate}Hz")
        
        # Channel names for reference
        self.channel_names = self._get_channel_names()
    
    def _get_channel_names(self) -> List[str]:
        """Get standard channel names based on 10-20 system."""
        # Standard 32 channel list
        std_channels = [
            'Fp1', 'Fp2', 'F3', 'F4', 'C3', 'C4', 'P3', 'P4',
            'O1', 'O2', 'F7', 'F8', 'T3', 'T4', 'T5', 'T6',
            'Fz', 'Cz', 'Pz', 'Oz', 'AF3', 'AF4', 'FC1', 'FC2',
            'CP1', 'CP2', 'PO3', 'PO4', 'A1', 'A2', 'ECG', 'EMG'
        ]
        
        if self.num_channels <= len(std_channels):
            return std_channels[:self.num_channels]
        else:
            return std_channels + [f"Ch{i+1}" for i in range(len(std_channels), self.num_channels)]

    def _generate_frequency_component(self, freq: float, amplitude: float, 
                                      t: float, phase: float = 0) -> float:
        """Generate a sinusoidal component at specific frequency."""
        return amplitude * np.sin(2 * np.pi * freq * t + phase)
    
    def generate_sample(self) -> np.ndarray:
        """
        Generate a single sample across all channels.
        
        Returns:
            numpy array of shape (num_channels,) with EEG values in uV
        """
        sample = np.zeros(self.num_channels)
        t = self.time_counter / self.sampling_rate
        
        for ch in range(self.num_channels):
            # Alpha band (8-13 Hz)
            alpha = self._generate_frequency_component(
                freq=10 + (ch % 5) * 0.5,
                amplitude=50 + np.random.normal(0, 5),
                t=t,
                phase=ch * 0.5
            )
            
            # Theta band (4-8 Hz)
            theta = self._generate_frequency_component(
                freq=6,
                amplitude=30 + np.random.normal(0, 3),
                t=t,
                phase=ch * 0.1
            )
            
            # Beta band (13-30 Hz)
            beta = self._generate_frequency_component(
                freq=20,
                amplitude=20 + np.random.normal(0, 2),
                t=t,
                phase=ch * 0.3
            )
            
            # 50Hz Powerline noise
            powerline = self._generate_frequency_component(
                freq=50,
                amplitude=1,
                t=t
            )
            
            eeg_value = alpha + theta + beta + powerline
            
            # White noise
            eeg_value += np.random.normal(0, 5)
            
            sample[ch] = eeg_value
        
        self.time_counter += 1
        return sample
    
    def stream_data(self, duration: float = None) -> Generator[np.ndarray, None, None]:
        """Yield samples continuously."""
        start_time = time.time()
        while True:
            if duration and (time.time() - start_time) > duration:
                break
            yield self.generate_sample()
            time.sleep(self.duration_per_sample)
