import asyncio
import logging
import copy
from typing import Dict, Any, Optional

from .config import get_logger
from ..eeg_generator import MockEEGGenerator

logger = get_logger("SimulationManager")

# State Presets linked to specific neurological conditions
STATE_PRESETS = {
    "baseline": {
        "alpha_amp": 10.0,
        "beta_amp": 10.0,
        "theta_amp": 10.0,
        "delta_amp": 10.0,
        "gamma_amp": 10.0,
        "noise_amp": 5.0,
        "desc": "Normal awake state with mixed frequencies."
    },
    "deep_sleep": {
        "alpha_amp": 5.0,
        "beta_amp": 2.0,
        "theta_amp": 20.0,
        "delta_amp": 80.0,
        "gamma_amp": 1.0,
        "noise_amp": 5.0,
        "desc": "Stage N3 sleep. Characterized by high-amplitude Delta waves (0.5-4Hz)."
    },
    "light_sleep": {
        "alpha_amp": 10.0,
        "beta_amp": 5.0,
        "theta_amp": 50.0,
        "delta_amp": 20.0,
        "gamma_amp": 2.0,
        "noise_amp": 5.0,
        "desc": "Stage N1/N2 sleep. Dominant Theta activity (4-8Hz) with spindles."
    },
    "anesthesia": {
        "alpha_amp": 2.0,
        "beta_amp": 1.0,
        "theta_amp": 5.0,
        "delta_amp": 10.0,
        "gamma_amp": 1.0,
        "noise_amp": 2.0,
        "desc": "Medical unconsciousness. Features Burst Suppression patterns."
    },
    "seizure": {
        "alpha_amp": 10.0,
        "beta_amp": 5.0,
        "theta_amp": 60.0,
        "delta_amp": 100.0,
        "gamma_amp": 5.0,
        "noise_amp": 10.0,
        "desc": "Generalized tonic-clonic activity. High-amplitude 3Hz hypersynchronous spikes."
    }
}

class SimulationManager:
    def __init__(self):
        # Initial State
        self.state = {
            "running": False,
            "channels": 8,
            "rate": 250,
            **{k: v for k, v in STATE_PRESETS["baseline"].items() if k != "desc"},
            "artifacts": False,
            "mode": "synthetic", # 'synthetic' or 'file'
            "file_path": "Session1/1.csv",
            "simulation_mode": "baseline",
            "simulation_params": {},
            "transmission": {
                "active": False,
                "protocol": "mqtt", # or 'uart'
                "status": "DISCONNECTED",
                "mqtt": {
                    "host": "localhost",
                    "port": 1883,
                    "topic": "brainvigil/eeg/data",
                    "connected": False
                },
                "uart": {
                    "port": "COM3",
                    "baudrate": 115200,
                    "databits": 8,
                    "parity": "N",
                    "stopbits": 1,
                    "connected": False
                }
            }
        }
        
        self._lock = asyncio.Lock()
        
        # Generator Instance
        # Use initial state for creation
        self.generator = MockEEGGenerator(
            num_channels=self.state["channels"], 
            sampling_rate=self.state["rate"]
        )
        
        # File Loader helpers
        self.file_loader = None
        self.file_stream = None

    async def get_state(self) -> Dict[str, Any]:
        """Thread-safe state retrieval."""
        async with self._lock:
            return copy.deepcopy(self.state)

    async def update_state(self, updates: Dict[str, Any]):
        """Thread-safe state update."""
        async with self._lock:
            for k, v in updates.items():
                if k in self.state:
                    self.state[k] = v
                    
            # Special logic for channels update which requires regneration
            if "channels" in updates:
                 new_channels = int(updates["channels"])
                 if new_channels != self.generator.num_channels:
                     self.state["channels"] = new_channels
                     # Re-create generator
                     new_gen = MockEEGGenerator(
                        num_channels=new_channels, 
                        sampling_rate=self.state["rate"]
                     )
                     # Copy current settings
                     self._copy_generator_settings(self.generator, new_gen)
                     self.generator = new_gen
            
            # Sync standard params
            self._sync_generator_params()
            
        logger.info(f"State updated: {list(updates.keys())}")

    async def set_mode(self, mode: str, params: Dict[str, Any] = None):
        """Set simulation mode (baseline, deep_sleep, etc)."""
        async with self._lock:
            self.state["simulation_mode"] = mode
            self.state["simulation_params"] = params or {}
            
            if mode in STATE_PRESETS:
                preset = STATE_PRESETS[mode]
                for k, v in preset.items():
                    if k != "desc":
                        self.state[k] = v
            
            # Update generator
            # First sync amps
            self._sync_generator_params()
            # Then set mode
            self.generator.set_simulation_mode(mode, self.state["simulation_params"])
            
        logger.info(f"Simulation mode set to: {mode}")

    def _sync_generator_params(self):
        """Sync amplitude state values to generator instance. Must be called under lock or internally."""
        self.generator.alpha_amp = self.state["alpha_amp"]
        self.generator.beta_amp = self.state["beta_amp"]
        self.generator.theta_amp = self.state["theta_amp"]
        self.generator.delta_amp = self.state["delta_amp"]
        self.generator.gamma_amp = self.state["gamma_amp"]
        self.generator.noise_amp = self.state["noise_amp"]

    def _copy_generator_settings(self, src, dst):
        """Copy settings from one generator to another."""
        dst.alpha_amp = src.alpha_amp
        dst.beta_amp = src.beta_amp
        dst.theta_amp = src.theta_amp
        dst.delta_amp = src.delta_amp
        dst.gamma_amp = src.gamma_amp
        dst.noise_amp = src.noise_amp
        dst.set_simulation_mode(src.simulation_mode, src.simulation_params)

    async def update_transmission_config(self, config: Dict[str, Any]):
        async with self._lock:
            self.state["transmission"].update(config)

    async def set_file_path(self, path: str):
        async with self._lock:
            self.state["file_path"] = path
            self.state["mode"] = "file"
            
    async def get_generator(self):
        """Get the current generator instance (warning: not thread-safe if modified externally)."""
        async with self._lock:
            return self.generator

# Global Instance
simulation_manager = SimulationManager()
