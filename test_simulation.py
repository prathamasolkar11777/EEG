import requests
import sys

BASE_URL = "http://localhost:8000"

def test_endpoints():
    try:
        # 1. Start Deep Sleep
        print("1. Starting Deep Sleep Simulation...")
        resp = requests.post(f"{BASE_URL}/simulation/start", json={"mode": "deep_sleep"})
        if resp.status_code != 200:
            print(f"FAILED: {resp.text}")
            sys.exit(1)
        data = resp.json()
        if data['state']['simulation_mode'] != 'deep_sleep':
             print(f"FAILED: Mode mismatch. Got {data['state']['simulation_mode']}")
             sys.exit(1)
        print("SUCCESS: Deep Sleep Started")

        # 2. Check Status
        print("2. Checking Status Endpoint...")
        resp = requests.get(f"{BASE_URL}/status")
        data = resp.json()
        if data['simulation_mode'] != 'deep_sleep':
             print(f"FAILED: Status mismatch. Got {data['simulation_mode']}")
             sys.exit(1)
        print("SUCCESS: Status verified")

        # 3. Stop Simulation
        print("3. Stopping Simulation...")
        resp = requests.post(f"{BASE_URL}/simulation/stop")
        if resp.status_code != 200:
            print(f"FAILED: {resp.text}")
            sys.exit(1)
        data = resp.json()
        if data['state']['simulation_mode'] != 'baseline':
             print(f"FAILED: Mode not reset. Got {data['state']['simulation_mode']}")
             sys.exit(1)
        print("SUCCESS: Simulation Stopped (Reset to Baseline)")
        
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)

if __name__ == "__main__":
    test_endpoints()
