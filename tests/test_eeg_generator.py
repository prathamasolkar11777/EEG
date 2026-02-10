import unittest
import numpy as np
import sys
import os

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.eeg_generator import MockEEGGenerator

class TestMockEEGGenerator(unittest.TestCase):
    def setUp(self):
        self.generator = MockEEGGenerator(num_channels=8, sampling_rate=250)

    def test_initialization(self):
        self.assertEqual(self.generator.num_channels, 8)
        self.assertEqual(self.generator.sampling_rate, 250)
        self.assertEqual(len(self.generator.channel_names), 8)
        self.assertEqual(self.generator.simulation_mode, "baseline")

    def test_generate_sample_shape(self):
        sample = self.generator.generate_sample()
        self.assertIsInstance(sample, np.ndarray)
        self.assertEqual(sample.shape, (8,))
        self.assertEqual(sample.dtype, np.float64)

    def test_generate_sample_values(self):
        # Basic sanity check that values are not all zeros
        sample = self.generator.generate_sample()
        self.assertFalse(np.all(sample == 0))
        
        # Check range roughly (uV scale)
        # Should be within reasonable bounds, e.g., -500 to 500 uV (considering artifacts)
        self.assertTrue(np.all(sample > -1000) and np.all(sample < 1000))

    def test_simulation_modes(self):
        # Test mode switching
        self.generator.set_simulation_mode("deep_sleep")
        self.assertEqual(self.generator.simulation_mode, "deep_sleep")
        
        # Determine if Delta is dominant (rough check)
        # We can't easily check frequency content without FFT, 
        # but we can check if amplitude is significantly higher than baseline due to delta waves
        # Baseline noise ~5uV, signals ~10-50uV. Deep sleep delta is ~75uV.
        
        # Reset and measure baseline power
        base_gen = MockEEGGenerator(num_channels=1, sampling_rate=250)
        base_samples = [base_gen.generate_sample()[0] for _ in range(250)]
        base_power = np.std(base_samples)
        
        # Measure deep sleep power
        sleep_gen = MockEEGGenerator(num_channels=1, sampling_rate=250)
        sleep_gen.set_simulation_mode("deep_sleep")
        sleep_samples = [sleep_gen.generate_sample()[0] for _ in range(250)]
        sleep_power = np.std(sleep_samples)
        
        # Deep sleep should have higher variance due to high amplitude delta waves
        self.assertGreater(sleep_power, base_power)

    def test_artifact_injection(self):
        # Test adding an artifact
        self.generator.add_artifact("EMG", duration=1.0, channels=[0], params={"amplitude": 500})
        self.assertEqual(len(self.generator.active_artifacts), 1)
        
        # Generate samples and check if artifact is applied
        # EMG is high frequency noise, should increase variance on ch0
        samples = [self.generator.generate_sample() for _ in range(10)]
        ch0_vals = [s[0] for s in samples]
        ch1_vals = [s[1] for s in samples]
        
        self.assertGreater(np.std(ch0_vals), np.std(ch1_vals))

if __name__ == '__main__':
    unittest.main()
