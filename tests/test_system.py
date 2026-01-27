"""
Integration test for EEG System.

Verifies that EEGTransmitter and EEGReceiver (headlessly) can talk to each other.
"""

import time
import threading
import sys
import logging
from queue import Empty

# Ensure root is in path
sys.path.append('.')

from common import config
from transmitter import EEGTransmitter
from receiver import EEGReceiver

# Configure logging to capture output
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("Test")

def test_integration():
    logger.info("Starting System Integration Test...")
    
    # 1. Start Receiver (WiFi Server)
    receiver = EEGReceiver(mode='wifi', host='localhost', port=5006)
    receiver.start()
    
    # 2. Start Transmitter (WiFi Client)
    # Give receiver a moment to bind
    time.sleep(0.5)
    
    transmitter = EEGTransmitter(
        num_channels=4,
        sampling_rate=250,
        mode='wifi',
        host='localhost',
        port=5006
    )
    
    logger.info("Transmitter connecting...")
    transmitter.connect()
    
    if not transmitter.is_connected:
        logger.error("Transmitter failed to connect!")
        receiver.stop()
        sys.exit(1)
        
    logger.info("Transmission started...")
    
    # 3. Stream Data for 2 seconds
    start_time = time.time()
    packet_count = 0
    
    try:
        while time.time() - start_time < 2.0:
            if transmitter.send_packet():
                packet_count += 1
            time.sleep(1/250)
            
    except Exception as e:
        logger.error(f"Error during streaming: {e}")
        
    logger.info(f"Transmitter sent ~{packet_count} packets.")
    
    # 4. Check Receiver Queue
    received_count = 0
    try:
        while True:
            pkt = receiver.data_queue.get_nowait()
            received_count += 1
            
            # Verify packet content
            if received_count == 1:
                logger.info(f"First packet received: {pkt}")
                assert len(pkt['data']) == 4, f"Expected 4 channels, got {len(pkt['data'])}"
                
    except Empty:
        pass
        
    logger.info(f"Receiver got {received_count} packets.")
    
    # Cleanup
    transmitter.close()
    receiver.stop()
    
    # Assertions
    # We allow some loss or buffering delay, but should receive most
    if received_count > 0:
        logger.info("SUCCESS: Data transmission verified.")
    else:
        logger.error("FAILURE: No data received.")
        sys.exit(1)

if __name__ == "__main__":
    test_integration()
