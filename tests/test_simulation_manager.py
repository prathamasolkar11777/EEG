import unittest
import asyncio
import sys
import os

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.common.simulation_manager import SimulationManager
from backend.eeg_generator import MockEEGGenerator

class TestSimulationManager(unittest.TestCase):
    def setUp(self):
        # We need an async setup for SimulationManager if it does async init? 
        # No, it's sync init.
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.manager = SimulationManager()

    def tearDown(self):
        self.loop.close()

    def test_initial_state(self):
        # We need to run async methods
        state = self.loop.run_until_complete(self.manager.get_state())
        self.assertEqual(state["channels"], 8)
        self.assertEqual(state["rate"], 250)
        self.assertFalse(state["running"])
        self.assertEqual(state["mode"], "synthetic")

    def test_update_state(self):
        # Update running state
        self.loop.run_until_complete(self.manager.update_state({"running": True}))
        state = self.loop.run_until_complete(self.manager.get_state())
        self.assertTrue(state["running"])
        
        # Update channels (should recreate generator)
        old_gen = self.manager.generator
        self.loop.run_until_complete(self.manager.update_state({"channels": 16}))
        state = self.loop.run_until_complete(self.manager.get_state())
        self.assertEqual(state["channels"], 16)
        
        new_gen = self.loop.run_until_complete(self.manager.get_generator())
        self.assertNotEqual(old_gen, new_gen)
        self.assertEqual(new_gen.num_channels, 16)

    def test_set_mode(self):
        self.loop.run_until_complete(self.manager.set_mode("deep_sleep"))
        state = self.loop.run_until_complete(self.manager.get_state())
        self.assertEqual(state["simulation_mode"], "deep_sleep")

    def test_concurrency(self):
        # Simulated concurrent updates
        async def update_rapidly():
            await self.manager.update_state({"running": True})
            await asyncio.sleep(0.01)
            await self.manager.update_state({"running": False})

        tasks = [update_rapidly() for _ in range(5)]
        self.loop.run_until_complete(asyncio.gather(*tasks))
        
        # Final state check (should be consistent, last update wins but structure intact)
        state = self.loop.run_until_complete(self.manager.get_state())
        self.assertIn("running", state)


if __name__ == '__main__':
    unittest.main()
