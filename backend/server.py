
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
import re

# Import existing modules
from .eeg_generator import MockEEGGenerator
from .common.eeg_loader import EEGFileLoader
from .common.config import setup_logging
from .common.simulation_manager import simulation_manager
import serial
import paho.mqtt.client as mqtt

setup_logging(verbose=True)
logger = logging.getLogger("Server")

app = FastAPI()

# Allow CORS for local development
# In production, this should be restricted to the specific frontend domain
origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def secure_filename(filename: str) -> str:
    """Sanitize filename to prevent path traversal."""
    filename = os.path.basename(filename)
    # Replace anything that isn't alphanumeric, dash, underscore, or dot
    filename = re.sub(r'[^a-zA-Z0-9_.-]', '_', filename)
    return filename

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
file_loader = None
file_stream = None

class TransmissionManager:
    def __init__(self):
        self.mqtt_client = None
        self.serial_conn = None
        self.protocol = "mqtt"
        self.last_config = {}
        
    async def update_config(self):
        state = await simulation_manager.get_state()
        config = state["transmission"]
        self.protocol = config.get("protocol", "mqtt")
        self.last_config = config
        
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

    async def send_data(self, data: list):
        state = await simulation_manager.get_state() # Check if active
        if not state["transmission"]["active"]:
            return

        # Use latest config
        config = state["transmission"]
            
        if self.protocol == "mqtt":
            self._send_mqtt(data, config["mqtt"], state)
        elif self.protocol == "uart":
            self._send_uart(data, config["uart"], state)

    def _send_mqtt(self, data, params, state):
        if not self.mqtt_client or not self.mqtt_client.is_connected():
            try:
                self.mqtt_client = mqtt.Client()
                self.mqtt_client.connect(params["host"], params["port"])
                self.mqtt_client.loop_start()
            except:
                return

        try:
            # Use Unified JSON Format or simple
            # Since this is "server", let's standardise on the spec
            # But wait, data here is a "chunk" of samples, not a single packet per sample
            # The spec says "samples" is [ ... ], so we can send a chunk in one packet
            
            payload_dict = {
                "type": "eeg",
                "version": 1,
                "sequence": int(time.time() * 1000) % 255, # Mock sequence based on time
                "timestamp": time.time(),
                "rate_code": state.get("rate", 250), # Use actual rate from state
                "channels": state.get("channels", 8),
                "samples": data
            }
            
            payload = json.dumps(payload_dict)
            self.mqtt_client.publish(params["topic"], payload)
        except Exception as e:
            logger.error(f"MQTT Publish Error: {e}")

    def _send_uart(self, data, params, state):
        if not self.serial_conn or not self.serial_conn.is_open:
            try:
                self.serial_conn = serial.Serial(
                    port=params["port"],
                    baudrate=params["baudrate"]
                )
            except:
                return
        
        try:
            # Check Config for Format
            # Ideally we get this from simulation_manager state, but for now defaults to CSV or JSON
            # Let's check the global config from common
            from .common import config
            
            if config.DATA_FORMAT == 'json':
                # Unified JSON for UART
                payload_dict = {
                    "type": "eeg",
                    "version": 1,
                    "sequence": int(time.time() * 1000) % 255,
                    "timestamp": time.time(),
                    "rate_code": state.get("rate", 250),
                    "channels": state.get("channels", 8),
                    "samples": data
                }
                payload = json.dumps(payload_dict) + "\n"
                self.serial_conn.write(payload.encode())
            else:
                # Simple CSV-like format for UART strings (Legacy/Binary mode placeholder)
                # Note: The original code just sent comma separated values of THE FIRST SAMPLE
                # This seems lossy if data chunk has > 1 sample. 
                # Keeping compatibility with original logic for non-JSON mode
                if len(data) > 0:
                     payload = ",".join(map(str, data[0])) + "\n" 
                     self.serial_conn.write(payload.encode())
                     
        except Exception as e:
            logger.error(f"UART Write Error: {e}")

tx_manager = TransmissionManager()

@app.get("/status")
async def get_status():
    return await simulation_manager.get_state()

@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    os.makedirs("uploads", exist_ok=True)
    
    # Sanitize filename
    safe_filename = secure_filename(file.filename)
    file_location = f"uploads/{safe_filename}"
    
    with open(file_location, "wb+") as file_object:
        shutil.copyfileobj(file.file, file_object)
    
    # Auto-update simulation state to use this file
    global file_loader, file_stream
    await simulation_manager.set_file_path(file_location)
    
    # Try to load it immediately to fail fast
    try:
        state = await simulation_manager.get_state()
        file_loader = EEGFileLoader(file_path=file_location, sampling_rate=state["rate"])
        file_stream = file_loader.stream(loop=True)
        logger.info(f"Uploaded and loaded: {file_location}")
    except Exception as e:
         logger.error(f"Failed to load uploaded file: {e}")
         return {"status": "error", "message": str(e)}

    return {"status": "ok", "file_path": file_location, "state": await simulation_manager.get_state()}

# --- ARTIFACT ENDPOINTS ---

class ArtifactRequest(BaseModel):
    type: str
    duration: float
    channels: List[int]
    params: dict = {}
    start_offset: float = 0.0

@app.post("/artifact")
async def trigger_artifact(request: ArtifactRequest):
    gen = await simulation_manager.get_generator()
    gen.add_artifact(request.type, request.duration, request.channels, request.params, request.start_offset)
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
    state = await simulation_manager.get_state()
    
    # Setup temporary generator
    temp_gen = MockEEGGenerator(num_channels=state["channels"], sampling_rate=state["rate"])
    
    # Copy current params
    temp_gen.alpha_amp = state["alpha_amp"]
    temp_gen.beta_amp = state["beta_amp"]
    temp_gen.theta_amp = state["theta_amp"]
    temp_gen.delta_amp = state["delta_amp"]
    temp_gen.gamma_amp = state["gamma_amp"]
    temp_gen.noise_amp = state["noise_amp"]
    
    # Schedule artifacts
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
    await simulation_manager.set_mode(request.mode, request.params)
    await simulation_manager.update_state({"running": True})
    logger.info(f"Starting Simulation: {request.mode}")
    return {"status": "ok", "mode": request.mode, "state": await simulation_manager.get_state()}

@app.post("/transmission/update")
async def update_transmission(config: dict):
    await simulation_manager.update_transmission_config(config)
    await tx_manager.update_config()
    state = await simulation_manager.get_state()
    return {"status": "ok", "state": state["transmission"]}

@app.post("/transmission/test")
async def test_transmission(config: dict):
    success, message = tx_manager.test_connection(config)
    return {"status": "success" if success else "error", "message": message}

@app.post("/simulation/stop")
async def stop_simulation():
    await simulation_manager.set_mode("baseline")
    await simulation_manager.update_state({"running": False})
    
    logger.info("Simulation Stopped (Reset to Baseline)")
    return {"status": "ok", "mode": "baseline", "state": await simulation_manager.get_state()}


@app.post("/control")
async def control_simulation(command: dict):
    """
    Control simulation parameters.
    Expected dict: {"action": "start"|"stop"|"update", "params": {...}}
    """
    action = command.get("action")
    state = await simulation_manager.get_state()
    
    if action == "start":
        await simulation_manager.update_state({"running": True})
        logger.info("Simulation Started via Web Control")
    elif action == "stop":
        await simulation_manager.update_state({"running": False})
        logger.info("Simulation Stopped via Web Control")
    elif action == "update":
        params = command.get("params", {})
        
        # Update state directly
        await simulation_manager.update_state(params)
        
        # Check for side effects (File Load)
        if state["mode"] == "file":
             global file_loader, file_stream
             
             # If file path was updated or we need to reload
             current_path = state["file_path"]
             if "file_path" in params:
                 current_path = params["file_path"]

             if "file_path" in params or file_loader is None:
                 try:
                     logger.info(f"Loading CSV: {current_path}")
                     file_loader = EEGFileLoader(file_path=current_path, 
                                               sampling_rate=state["rate"])
                     file_stream = file_loader.stream(loop=True)
                 except Exception as e:
                     logger.error(f"Failed to load CSV: {e}")
                     await simulation_manager.update_state({"running": False})

    return {"status": "ok", "state": await simulation_manager.get_state()}

@app.websocket("/ws/data")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Optimize: Get shallow copy of state or just check running flag
            state = await simulation_manager.get_state()
            
            if state["running"]:
                chunk_size = 10 # 10 samples ~ 40ms at 250Hz
                data_chunk = []
                
                # Get generator instance active now
                gen = await simulation_manager.get_generator()
                
                for _ in range(chunk_size):
                    sample = None
                    if state["mode"] == "file":
                        if file_stream:
                            try:
                                sample = next(file_stream)
                                sample = np.array(sample)
                            except StopIteration:
                                pass
                    else:
                        sample = gen.generate_sample() 
                    
                    if sample is not None:
                        data_chunk.append(sample.tolist())
                
                if data_chunk:
                    payload = {
                        "type": "data",
                        "timestamp": time.time(),
                        "rate": state["rate"],
                        "samples": data_chunk
                    }
                
                    await websocket.send_json(payload)
                
                    # Push to external transmission
                    await tx_manager.send_data(data_chunk)
                
                # Sleep to match rate
                await asyncio.sleep(chunk_size / state["rate"]) 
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
