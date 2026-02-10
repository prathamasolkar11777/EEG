"""
Synthetic EEG Data Generator.

Generates realistic EEG data for adjustable number of channels.
"""

import numpy as np
import time
from typing import Generator, List, Tuple
from .common.config import get_logger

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

        # Dynamic Parameters (Amplitudes in uV)
        self.alpha_amp = 50.0
        self.beta_amp = 20.0
        self.theta_amp = 30.0
        self.delta_amp = 20.0
        self.gamma_amp = 10.0
        self.noise_amp = 5.0
        
        logger.info(f"Initialized EEG Generator: {num_channels} channels @ {sampling_rate}Hz")
        
        # Channel names for reference
        self.channel_names = self._get_channel_names()

        # Artifact Management
        self.active_artifacts = []
        
        # Simulation Mode
        self.simulation_mode = "baseline"
        self.simulation_params = {}

    def add_artifact(self, artifact_type: str, duration: float, channels: List[int], params: dict = None, start_offset: float = 0.0):
        """
        Schedule an artifact.
        
        Args:
            artifact_type: "EMG", "PowerLine", "EyeBlink", "ElectrodePop", "HeadMovement"
            duration: Duration in seconds
            channels: List of channel indices to affect
            params: Dict of amplitude, etc.
            start_offset: Seconds from now to start the artifact
        """
        if params is None:
            params = {}
            
        current_time = self.time_counter / self.sampling_rate
        start_time = current_time + start_offset
        self.active_artifacts.append({
            "type": artifact_type,
            "start_time": start_time,
            "end_time": start_time + duration,
            "channels": channels,
            "params": params
        })
        logger.info(f"Added artifact {artifact_type} for {duration}s on channels {channels} starting at {start_time}")

    def set_simulation_mode(self, mode: str, params: dict = None):
        """Set the current simulation mode."""
        self.simulation_mode = mode
        self.simulation_params = params or {}
        logger.info(f"Switched simulation mode to: {mode}")

    def _apply_artifacts(self, sample: np.ndarray, t: float):
        """Apply active artifacts to the current sample."""
        # Remove expired artifacts
        self.active_artifacts = [a for a in self.active_artifacts if t < a["end_time"]]
        
        for artifact in self.active_artifacts:
            if t >= artifact["start_time"]:
                rel_t = t - artifact["start_time"]
                params = artifact["params"]
                amp = params.get("amplitude", 50.0)
                
                for ch in artifact["channels"]:
                    if not (0 <= ch < self.num_channels):
                        continue
                        
                    val = 0.0
                    
                    if artifact["type"] == "EMG":
                        # High frequency noise (burst)
                        val = np.random.normal(0, amp)
                        
                    elif artifact["type"] == "PowerLine":
                        # 50Hz or 60Hz interference
                        freq = params.get("freq", 60)
                        val = amp * np.sin(2 * np.pi * freq * t)
                        
                    elif artifact["type"] == "EyeBlink":
                        # Gaussian-like spike
                        # Usually 200-400ms duration
                        duration = artifact["end_time"] - artifact["start_time"]
                        mu = duration / 2
                        sigma = duration / 6  # 3 sigma covers most of duration
                        val = amp * np.exp(-((rel_t - mu)**2) / (2 * sigma**2))
                        
                    elif artifact["type"] == "ElectrodePop":
                        # Sudden jump then exponential decay
                        # Model: Jump at start, then decay
                        decay_rate = params.get("decay", 5.0)
                        val = amp * np.exp(-decay_rate * rel_t)
                        
                    elif artifact["type"] == "HeadMovement":
                        # Low frequency drift (< 1Hz)
                        freq = params.get("freq", 0.5)
                        val = amp * np.sin(2 * np.pi * freq * rel_t)
                    
                    sample[ch] += val
    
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


    
    def generate_sample(self) -> np.ndarray:
        """
        Generate a single sample across all channels.
        Vectorized implementation for performance.
        
        Returns:
            numpy array of shape (num_channels,) with EEG values in uV
        """
        t = self.time_counter / self.sampling_rate
        
        # Base arrays (vectorized)
        channels = np.arange(self.num_channels)
        
        # Generate all bands at once using broadcasting
        # Frequencies vary slightly per channel to create realistic diversity
        
        # Alpha (8-13 Hz)
        alpha_freqs = 10 + (channels % 5) * 0.5
        alpha_phases = channels * 0.5
        alpha = self.alpha_amp * np.sin(2 * np.pi * alpha_freqs * t + alpha_phases) + np.random.normal(0, 5, self.num_channels)
        
        # Theta (4-8 Hz)
        theta = self.theta_amp * np.sin(2 * np.pi * 6 * t + channels * 0.1) + np.random.normal(0, 3, self.num_channels)
        
        # Beta (13-30 Hz)
        beta = self.beta_amp * np.sin(2 * np.pi * 20 * t + channels * 0.3) + np.random.normal(0, 2, self.num_channels)
        
        # Delta (0.5-4 Hz)
        delta = self.delta_amp * np.sin(2 * np.pi * 2 * t + channels * 0.05) + np.random.normal(0, 5, self.num_channels)
        
        # Gamma (30-100 Hz)
        gamma = self.gamma_amp * np.sin(2 * np.pi * 40 * t + channels * 0.7) + np.random.normal(0, 2, self.num_channels)
        
        # Powerline (50Hz) - Synchronous
        powerline = np.sin(2 * np.pi * 50 * t)
        
        # Combine
        sample = alpha + theta + beta + delta + gamma + powerline
        
        # Add White Noise
        sample += np.random.normal(0, self.noise_amp, self.num_channels)
        
        # Apply Simulation Mode Logic overrides/additions
        if self.simulation_mode == "deep_sleep":
            # High amplitude Delta waves (0.5-2 Hz)
            delta_wave = 75.0 * np.sin(2 * np.pi * 1.0 * t)
            sample += delta_wave
            
        elif self.simulation_mode == "light_sleep":
            # Sleep Spindles
            if (t % 5.0) < 1.0:
                 spindle = 30.0 * np.sin(2 * np.pi * 13.0 * t) * np.sin(2 * np.pi * 2.0 * t)
                 sample += spindle
            # K-Complexes
            if (t % 10.0) > 9.0 and (t % 10.0) < 9.5:
                # Simple localized high amp wave
                k_complex = -100.0 * np.sin(2 * np.pi * 1.0 * t)
                sample += k_complex
                
        elif self.simulation_mode == "anesthesia":
            cycle_time = t % 10.0
            if cycle_time < 6.0:
                 sample *= 0.1
            else:
                 sample += np.random.normal(0, 50, self.num_channels)

        elif self.simulation_mode == "seizure":
            spike = 200.0 * np.power(np.sin(2 * np.pi * 3.0 * t), 3)
            wave = 100.0 * np.sin(2 * np.pi * 1.0 * t)
            sample += (spike + wave)

        # Apply Artifacts
        self._apply_artifacts(sample, t)
        
        self.time_counter += 1
        return sample
    
    def stream(self) -> Generator[np.ndarray, None, None]:
        """Yield samples continuously."""
        while True:
            yield self.generate_sample()
