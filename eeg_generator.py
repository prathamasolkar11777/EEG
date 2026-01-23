"""
Synthetic EEG Data Generator
Generates realistic EEG data for 1, 16, or 32 channels
"""

import numpy as np
import time
from typing import Generator, Tuple

class EEGDataGenerator:
    """Generate synthetic EEG data with multiple channel support"""
    
    # Standard EEG frequency bands (in Hz)
    FREQ_BANDS = {
        'delta': (0.5, 4),
        'theta': (4, 8),
        'alpha': (8, 13),
        'beta': (13, 30),
        'gamma': (30, 100)
    }
    
    def __init__(self, num_channels: int = 1, sampling_rate: int = 256):
        """
        Initialize EEG generator.
        
        Args:
            num_channels: Number of channels (1, 16, or 32)
            sampling_rate: Sampling rate in Hz (default: 256 Hz)
        """
        if num_channels not in [1, 16, 32]:
            raise ValueError("num_channels must be 1, 16, or 32")
        
        self.num_channels = num_channels
        self.sampling_rate = sampling_rate
        self.duration_per_sample = 1 / sampling_rate
        self.time_counter = 0
        
        # Channel names for reference
        self.channel_names = self._get_channel_names()
    
    def _get_channel_names(self) -> list:
        """Get standard channel names based on 10-20 system"""
        if self.num_channels == 1:
            return ['Cz']
        elif self.num_channels == 16:
            return ['Fp1', 'Fp2', 'F3', 'F4', 'C3', 'C4', 'P3', 'P4',
                    'O1', 'O2', 'F7', 'F8', 'T3', 'T4', 'T5', 'T6']
        else:  # 32 channels
            return ['Fp1', 'Fp2', 'F3', 'F4', 'C3', 'C4', 'P3', 'P4',
                    'O1', 'O2', 'F7', 'F8', 'T3', 'T4', 'T5', 'T6',
                    'Fz', 'Cz', 'Pz', 'Oz', 'AF3', 'AF4', 'FC1', 'FC2',
                    'CP1', 'CP2', 'PO3', 'PO4', 'A1', 'A2', 'ECG', 'EMG']
    
    def _generate_frequency_component(self, freq: float, amplitude: float, 
                                      time: float, phase: float = 0) -> float:
        """Generate a sinusoidal component at specific frequency"""
        return amplitude * np.sin(2 * np.pi * freq * time + phase)
    
    def _add_artifacts(self, data: np.ndarray, channel_idx: int) -> np.ndarray:
        """Add realistic EEG artifacts (optional noise/spikes)"""
        # Add small random artifacts every 50 samples (rare spikes)
        if np.random.random() < 0.02:  # 2% chance per sample
            data += np.random.normal(0, 10)  # 10µV artifact
        
        # Add 50 Hz powerline interference (very small)
        powerline = 1 * np.sin(2 * np.pi * 50 * self.time_counter / self.sampling_rate)
        data += powerline
        
        return data
    
    def generate_sample(self) -> np.ndarray:
        """
        Generate a single sample across all channels.
        
        Returns:
            numpy array of shape (num_channels,) with EEG values in microvolts
        """
        sample = np.zeros(self.num_channels)
        
        for ch in range(self.num_channels):
            # Base EEG signal composed of multiple frequency components
            # Different mix for each channel to simulate realistic variations
            
            # Alpha band (8-13 Hz) - dominant in rest
            alpha = self._generate_frequency_component(
                freq=10 + ch * 0.5,  # Slight variation per channel
                amplitude=50 + np.random.normal(0, 5),
                time=self.time_counter / self.sampling_rate,
                phase=ch * 0.5
            )
            
            # Theta band (4-8 Hz)
            theta = self._generate_frequency_component(
                freq=6,
                amplitude=30 + np.random.normal(0, 3),
                time=self.time_counter / self.sampling_rate,
                phase=ch * np.pi / self.num_channels
            )
            
            # Beta band (13-30 Hz)
            beta = self._generate_frequency_component(
                freq=20,
                amplitude=20 + np.random.normal(0, 2),
                time=self.time_counter / self.sampling_rate,
                phase=ch * 0.3
            )
            
            # Combine components
            eeg_value = alpha + theta + beta
            
            # Add realistic artifacts and noise
            eeg_value = self._add_artifacts(eeg_value, ch)
            
            # Add background noise
            eeg_value += np.random.normal(0, 5)  # 5µV white noise
            
            sample[ch] = eeg_value
        
        self.time_counter += 1
        return sample
    
    def generate_batch(self, batch_size: int = 10) -> np.ndarray:
        """
        Generate a batch of samples.
        
        Args:
            batch_size: Number of samples to generate
            
        Returns:
            numpy array of shape (batch_size, num_channels)
        """
        batch = np.zeros((batch_size, self.num_channels))
        for i in range(batch_size):
            batch[i] = self.generate_sample()
        return batch
    
    def stream_data(self, duration: float = None) -> Generator[np.ndarray, None, None]:
        """
        Stream EEG data continuously.
        
        Args:
            duration: Duration to stream in seconds (None for infinite)
            
        Yields:
            Single sample per iteration
        """
        start_time = time.time()
        
        while True:
            if duration and (time.time() - start_time) > duration:
                break
            
            yield self.generate_sample()
            time.sleep(self.duration_per_sample)


# Example usage and testing
if __name__ == "__main__":
    print("EEG Data Generator Test\n")
    
    # Test with 1 channel
    print("Testing 1-channel EEG:")
    gen1 = EEGDataGenerator(num_channels=1, sampling_rate=256)
    sample = gen1.generate_sample()
    print(f"Sample shape: {sample.shape}")
    print(f"Sample value: {sample[0]:.2f} µV\n")
    
    # Test with 16 channels
    print("Testing 16-channel EEG:")
    gen16 = EEGDataGenerator(num_channels=16, sampling_rate=256)
    batch = gen16.generate_batch(batch_size=5)
    print(f"Batch shape: {batch.shape}")
    print(f"Channel names: {gen16.channel_names}\n")
    
    # Test with 32 channels
    print("Testing 32-channel EEG:")
    gen32 = EEGDataGenerator(num_channels=32, sampling_rate=256)
    sample = gen32.generate_sample()
    print(f"Sample shape: {sample.shape}")
    print(f"First 5 channels: {sample[:5]}")
