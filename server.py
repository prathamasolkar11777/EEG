
import asyncio
import json
import logging
import time
from typing import List

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn
import numpy as np
import shutil
import os
import tempfile
import csv

# Import existing modules
# eeg_generator is in root
# eeg_generator is in root
from eeg_generator import MockEEGGenerator
from common.eeg_loader import EEGFileLoader
from common.config import setup_logging
import serial
import paho.mqtt.client as mqtt

setup_logging(verbose=True)
logger = logging.getLogger("Server")

app = FastAPI()

# Allow CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"Client connected. Total: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
        logger.info(f"Client disconnected. Total: {len(self.active_connections)}")

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except Exception as e:
                logger.error(f"Error broadcasting: {e}")

manager = ConnectionManager()

# State Presets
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

# Global Simulation State
SIMULATION_STATE = {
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

# Generator Instance
generator = MockEEGGenerator(num_channels=SIMULATION_STATE["channels"], sampling_rate=SIMULATION_STATE["rate"])
file_loader = None
file_stream = None

class TransmissionManager:
    def __init__(self):
        self.mqtt_client = None
        self.serial_conn = None
        self.protocol = "mqtt"
        
    def update_config(self, config: dict):
        self.protocol = config.get("protocol", self.protocol)
        logger.info(f"Transmission protocol set to: {self.protocol}")
        
    def test_connection(self, config: dict):
        protocol = config.get("protocol")
        if protocol == "mqtt":
            params = config.get("mqtt", {})
            try:
                temp_client = mqtt.Client()
                temp_client.connect(params.get("host"), params.get("port"), 5)
                temp_client.disconnect()
                return True, "MQTT Connection Successful"
            except Exception as e:
                return False, f"MQTT Test Failed: {str(e)}"
        elif protocol == "uart":
            params = config.get("uart", {})
            try:
                temp_ser = serial.Serial(
                    port=params.get("port"),
                    baudrate=params.get("baudrate"),
                    timeout=1
                )
                temp_ser.close()
                return True, "UART Port Access Successful"
            except Exception as e:
                return False, f"UART Test Failed: {str(e)}"
        return False, "Unknown protocol"

    def send_data(self, data: list):
        if not SIMULATION_STATE["transmission"]["active"]:
            return
            
        if self.protocol == "mqtt":
            self._send_mqtt(data)
        elif self.protocol == "uart":
            self._send_uart(data)

    def _send_mqtt(self, data):
        if not self.mqtt_client or not self.mqtt_client.is_connected():
            params = SIMULATION_STATE["transmission"]["mqtt"]
            try:
                self.mqtt_client = mqtt.Client()
                self.mqtt_client.connect(params["host"], params["port"])
                self.mqtt_client.loop_start()
                SIMULATION_STATE["transmission"]["status"] = "CONNECTED"
            except:
                SIMULATION_STATE["transmission"]["status"] = "ERROR"
                return

        try:
            payload = json.dumps({"timestamp": time.time(), "samples": data})
            self.mqtt_client.publish(SIMULATION_STATE["transmission"]["mqtt"]["topic"], payload)
        except Exception as e:
            logger.error(f"MQTT Publish Error: {e}")

    def _send_uart(self, data):
        if not self.serial_conn or not self.serial_conn.is_open:
            params = SIMULATION_STATE["transmission"]["uart"]
            try:
                self.serial_conn = serial.Serial(
                    port=params["port"],
                    baudrate=params["baudrate"]
                )
                SIMULATION_STATE["transmission"]["status"] = "CONNECTED"
            except:
                SIMULATION_STATE["transmission"]["status"] = "ERROR"
                return
        
        try:
            # Simple CSV-like format for UART strings, or we could use the binary format
            # For this UI requirement, we'll use a standardized string format
            payload = ",".join(map(str, data[0])) + "\n" # Sending first sample of chunk for simplicity in UART
            self.serial_conn.write(payload.encode())
        except Exception as e:
            logger.error(f"UART Write Error: {e}")

tx_manager = TransmissionManager()

@app.get("/status")
async def get_status():
    return SIMULATION_STATE

@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    os.makedirs("uploads", exist_ok=True)
    file_location = f"uploads/{file.filename}"
    with open(file_location, "wb+") as file_object:
        shutil.copyfileobj(file.file, file_object)
    
    # Auto-update simulation state to use this file
    global SIMULATION_STATE, file_loader, file_stream
    SIMULATION_STATE["file_path"] = file_location
    SIMULATION_STATE["mode"] = "file"
    
    # Try to load it immediately to fail fast
    try:
        file_loader = EEGFileLoader(file_path=file_location, sampling_rate=SIMULATION_STATE["rate"])
        file_stream = file_loader.stream(loop=True)
        logger.info(f"Uploaded and loaded: {file_location}")
    except Exception as e:
         logger.error(f"Failed to load uploaded file: {e}")
         return {"status": "error", "message": str(e)}

    return {"status": "ok", "file_path": file_location, "state": SIMULATION_STATE}

# --- ARTIFACT ENDPOINTS ---

class ArtifactRequest(BaseModel):
    type: str
    duration: float
    channels: List[int]
    params: dict = {}
    start_offset: float = 0.0

@app.post("/artifact")
async def trigger_artifact(request: ArtifactRequest):
    generator.add_artifact(request.type, request.duration, request.channels, request.params, request.start_offset)
    return {"status": "scheduled", "details": request.dict()}

class ExportArtifactConfig(BaseModel):
    type: str
    start_time: float
    duration: float
    channels: List[int]
    params: dict = {}

class ExportRequest(BaseModel):
    duration: float = 10.0
    artifacts: List[ExportArtifactConfig] = []

@app.post("/export")
async def export_data(request: ExportRequest):
    # Setup temporary generator
    temp_gen = MockEEGGenerator(num_channels=SIMULATION_STATE["channels"], sampling_rate=SIMULATION_STATE["rate"])
    
    # Copy current params
    temp_gen.alpha_amp = SIMULATION_STATE["alpha_amp"]
    temp_gen.beta_amp = SIMULATION_STATE["beta_amp"]
    temp_gen.theta_amp = SIMULATION_STATE["theta_amp"]
    temp_gen.delta_amp = SIMULATION_STATE["delta_amp"]
    temp_gen.gamma_amp = SIMULATION_STATE["gamma_amp"]
    temp_gen.noise_amp = SIMULATION_STATE["noise_amp"]
    
    # Schedule artifacts (start_offset relative to 0)
    for art in request.artifacts:
        temp_gen.add_artifact(art.type, art.duration, art.channels, art.params, start_offset=art.start_time)
        
    # Generate
    num_samples = int(request.duration * temp_gen.sampling_rate)
    
    # Create temp file
    fd, path = tempfile.mkstemp(suffix=".csv")
    with os.fdopen(fd, 'w', newline='') as f:
        writer = csv.writer(f)
        
        # Headers
        headers = ["Time"] + temp_gen.channel_names + ["Artifact_" + a for a in ["EMG", "PowerLine", "EyeBlink", "ElectrodePop", "HeadMovement"]]
        writer.writerow(headers)
        
        for _ in range(num_samples):
            t = temp_gen.time_counter / temp_gen.sampling_rate
            sample = temp_gen.generate_sample()
            
            # Check active artifacts
            active_types = set()
            for art in temp_gen.active_artifacts:
                if art["start_time"] <= t < art["end_time"]:
                    active_types.add(art["type"])
            
            row = [t] + sample.tolist() + [
                1 if "EMG" in active_types else 0,
                1 if "PowerLine" in active_types else 0,
                1 if "EyeBlink" in active_types else 0,
                1 if "ElectrodePop" in active_types else 0,
                1 if "HeadMovement" in active_types else 0
            ]
            writer.writerow(row)
            
    return FileResponse(path, filename="eeg_export.csv", media_type='text/csv')


# --- SIMULATION LAB ENDPOINTS ---

class SimulationRequest(BaseModel):
    mode: str
    duration: float = None # Optional auto-stop
    params: dict = {}

@app.post("/simulation/start")
async def start_simulation(request: SimulationRequest):
    global SIMULATION_STATE
    
    mode = request.mode
    SIMULATION_STATE["simulation_mode"] = mode
    SIMULATION_STATE["simulation_params"] = request.params
    
    # Apply Preset Amplitudes if available
    if mode in STATE_PRESETS:
        preset = STATE_PRESETS[mode]
        for k, v in preset.items():
            if k != "desc":
                SIMULATION_STATE[k] = v
                # Update generator directly
                if hasattr(generator, k):
                    setattr(generator, k, v)

    # Ensure generator is updated with mode
    generator.set_simulation_mode(mode, request.params)
    
    logger.info(f"Starting Simulation: {mode}")
    return {"status": "ok", "mode": mode, "state": SIMULATION_STATE}

@app.post("/transmission/update")
async def update_transmission(config: dict):
    global SIMULATION_STATE
    SIMULATION_STATE["transmission"].update(config)
    tx_manager.update_config(SIMULATION_STATE["transmission"])
    return {"status": "ok", "state": SIMULATION_STATE["transmission"]}

@app.post("/transmission/test")
async def test_transmission(config: dict):
    success, message = tx_manager.test_connection(config)
    return {"status": "success" if success else "error", "message": message}

@app.post("/simulation/stop")
async def stop_simulation():
    global SIMULATION_STATE
    
    SIMULATION_STATE["simulation_mode"] = "baseline"
    SIMULATION_STATE["simulation_params"] = {}
    
    # Reset to baseline presets
    preset = STATE_PRESETS["baseline"]
    for k, v in preset.items():
        if k != "desc":
            SIMULATION_STATE[k] = v
            if hasattr(generator, k):
                setattr(generator, k, v)
    
    # Reset generator mode
    generator.set_simulation_mode("baseline")
    
    logger.info("Simulation Stopped (Reset to Baseline)")
    return {"status": "ok", "mode": "baseline", "state": SIMULATION_STATE}


@app.post("/control")
async def control_simulation(command: dict):
    """
    Control simulation parameters.
    Expected dict: {"action": "start"|"stop"|"update", "params": {...}}
    """
    global SIMULATION_STATE, generator
    action = command.get("action")
    
    if action == "start":
        SIMULATION_STATE["running"] = True
        logger.info("Simulation Started via Web Control")
    elif action == "stop":
        SIMULATION_STATE["running"] = False
        logger.info("Simulation Stopped via Web Control")
    elif action == "update":
        params = command.get("params", {})
        
        # Update state with new params
        for k, v in params.items():
            if k in SIMULATION_STATE:
                SIMULATION_STATE[k] = v
        
        # Handle Mode Switch or File Path Change
        if SIMULATION_STATE["mode"] == "file":
             global file_loader, file_stream
             # Initialize loader if needed or path changed
             # For simplicity, re-init if requested or not ready
             try:
                 # Check if path is absolute or relative, maybe restrict? 
                 # For now, trust user input (local wrapper)
                 if "file_path" in params or file_loader is None:
                     logger.info(f"Loading CSV: {SIMULATION_STATE['file_path']}")
                     file_loader = EEGFileLoader(file_path=SIMULATION_STATE["file_path"], 
                                               sampling_rate=SIMULATION_STATE["rate"])
                     file_stream = file_loader.stream(loop=True)
             except Exception as e:
                 logger.error(f"Failed to load CSV: {e}")
                 SIMULATION_STATE["running"] = False # Stop if fails
        
        else:
            # Update Generator Params
            generator.alpha_amp = SIMULATION_STATE["alpha_amp"]
            generator.beta_amp = SIMULATION_STATE["beta_amp"]
            generator.theta_amp = SIMULATION_STATE["theta_amp"]
            generator.delta_amp = SIMULATION_STATE["delta_amp"]
            generator.gamma_amp = SIMULATION_STATE["gamma_amp"]
            generator.noise_amp = SIMULATION_STATE["noise_amp"]
            
            if "channels" in params and params["channels"] != generator.num_channels:
                 new_channels = int(params["channels"])
                 logger.info(f"Updating channel count to {new_channels}")
                 # Re-initialize generator with new channel count
                 # Preserve current amplitude settings
                 current_alpha = generator.alpha_amp
                 current_beta = generator.beta_amp
                 current_theta = generator.theta_amp
                 current_delta = generator.delta_amp
                 current_gamma = generator.gamma_amp
                 current_noise = generator.noise_amp
                 
                 generator = MockEEGGenerator(num_channels=new_channels, sampling_rate=SIMULATION_STATE["rate"])
                 
                 # Restore amplitudes
                 generator.alpha_amp = current_alpha
                 generator.beta_amp = current_beta
                 generator.theta_amp = current_theta
                 generator.noise_amp = current_noise
                 
                 SIMULATION_STATE["channels"] = new_channels

    return {"status": "ok", "state": SIMULATION_STATE}

@app.websocket("/ws/data")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            if SIMULATION_STATE["running"]:
                # Generate a sample
                # In a real app, this should be timed precisely (e.g. using a separate thread/task that pushes to a queue)
                # For simplicity here, we simulate the rate
                
                # We can generate a 'chunk' of data to be more efficient than 1 sample per msg
                chunk_size = 10 # 10 samples ~ 40ms at 250Hz
                
                data_chunk = []
                data_chunk = []
                for _ in range(chunk_size):
                    sample = None
                    
                    if SIMULATION_STATE["mode"] == "file":
                        if file_stream:
                            try:
                                sample = next(file_stream)
                                sample = np.array(sample) # Ensure numpy
                            except StopIteration:
                                pass
                    else:
                        sample = generator.generate_sample() 
                    
                    if sample is not None:
                        data_chunk.append(sample.tolist())
                
                payload = {
                    "type": "data",
                    "timestamp": time.time(),
                    "rate": SIMULATION_STATE["rate"],
                    "samples": data_chunk
                }
                
                await websocket.send_json(payload)
                
                # Push to external transmission
                tx_manager.send_data(data_chunk)
                
                # Sleep to match rate
                await asyncio.sleep(chunk_size / SIMULATION_STATE["rate"]) 
            else:
                # Keep connection alive
                await asyncio.sleep(0.1)
                
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except asyncio.CancelledError:
        logger.info("WebSocket task cancelled (Client disconnected)")
        manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket Error: {e}")
        manager.disconnect(websocket)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
