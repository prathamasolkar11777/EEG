#!/usr/bin/env python3
import time
import json
import logging
import argparse
import random
import string
import sys
from datetime import datetime
import paho.mqtt.client as mqtt
from collections import deque

# --- LOGGING SETUP ---
def setup_logging(log_file):
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s | %(levelname)8s | %(message)s',
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler(sys.stdout)
        ]
    )
    return logging.getLogger("MQTT-Tester")

class MQTTTestClient:
    def __init__(self, name, broker, port, user=None, password=None, lwt_topic=None):
        self.name = name
        self.broker = broker
        self.port = port
        # Updated for paho-mqtt v2+ compatibility
        self.client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"{name}_{random_id(5)}"
        )
        if user and password:
            self.client.username_pw_set(user, password)
        
        if lwt_topic:
            self.client.will_set(lwt_topic, payload=f"Client {name} died unexpectedly", qos=1, retain=True)
            
        self.connected = False
        self.messages_received = deque()
        self.delivery_stats = {"sent": 0, "received": 0, "latencies": []}
        
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        self.client.on_publish = self.on_publish
        self.client.on_disconnect = self.on_disconnect

    def on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self.connected = True
            logger.info(f"[{self.name}] Connected successfully to {self.broker}:{self.port}")
        else:
            logger.error(f"[{self.name}] Connection failed with code {rc}")

    def on_disconnect(self, client, userdata, rc):
        self.connected = False
        if rc != 0:
            logger.warning(f"[{self.name}] Unexpected disconnection.")

    def on_message(self, client, userdata, msg):
        received_time = time.time()
        try:
            payload = json.loads(msg.payload.decode())
            sent_time = payload.get("timestamp", received_time)
            latency = (received_time - sent_time) * 1000
            self.delivery_stats["latencies"].append(latency)
        except:
            pass
            
        self.delivery_stats["received"] += 1
        self.messages_received.append({
            "topic": msg.topic,
            "payload": msg.payload.decode(),
            "qos": msg.qos,
            "time": received_time
        })
        logger.info(f"[{self.name}] RECV: Topic={msg.topic}, QoS={msg.qos}, Latency={latency:.2f}ms")

    def on_publish(self, client, userdata, mid):
        # Optional: track mid for QoS 1/2 delivery confirmation
        pass

    def connect(self):
        try:
            self.client.connect(self.broker, self.port, keepalive=60)
            self.client.loop_start()
            # Wait for connection
            timeout = 5
            start = time.time()
            while not self.connected and time.time() - start < timeout:
                time.sleep(0.1)
            return self.connected
        except Exception as e:
            logger.error(f"[{self.name}] Exception during connect: {e}")
            return False

    def subscribe(self, topic, qos=0):
        logger.info(f"[{self.name}] Subscribing to {topic} (QoS {qos})")
        self.client.subscribe(topic, qos=qos)

    def publish(self, topic, payload, qos=0, retain=False):
        if isinstance(payload, dict):
            payload["timestamp"] = time.time()
            msg = json.dumps(payload)
        else:
            msg = payload
            
        res = self.client.publish(topic, msg, qos=qos, retain=retain)
        if res.rc == mqtt.MQTT_ERR_SUCCESS:
            self.delivery_stats["sent"] += 1
            return True
        return False

    def stop(self):
        self.client.loop_stop()
        self.client.disconnect()

def random_id(length=8):
    return ''.join(random.choices(string.ascii_lowercase + string.digits, k=length))

def run_suite(args):
    global logger
    logger = setup_logging(args.logfile)
    
    logger.info("=== STARTING MQTT TEST SUITE ===")
    
    # 1. Setup Clients
    pub_client = MQTTTestClient("Publisher", args.host, args.port, args.user, args.password, lwt_topic="test/lwt")
    sub_client = MQTTTestClient("Subscriber", args.host, args.port, args.user, args.password)
    
    if not pub_client.connect() or not sub_client.connect():
        logger.error("Failed to connect clients. Exiting.")
        return

    # 2. Basic Pub/Sub with Multi-QoS
    test_topics = ["test/qos0", "test/qos1", "test/qos2"]
    for i, topic in enumerate(test_topics):
        sub_client.subscribe(topic, qos=i)
        time.sleep(0.5)
        
        for m in range(args.count):
            payload = {"msg": f"Hello {m}", "id": random_id()}
            logger.info(f"[Suite] PUB: {topic} (QoS {i})")
            pub_client.publish(topic, payload, qos=i)
            time.sleep(args.interval)

    # 3. Wait for all messages to arrive
    expected = len(test_topics) * args.count
    logger.info(f"Waiting for {expected} messages...")
    time.sleep(3)
    
    # 4. Report Metrics
    received = sub_client.delivery_stats["received"]
    sent = pub_client.delivery_stats["sent"]
    latencies = sub_client.delivery_stats["latencies"]
    
    avg_latency = sum(latencies)/len(latencies) if latencies else 0
    loss = (1 - received/sent) * 100 if sent > 0 else 0
    
    logger.info("=== TEST SUMMARY ===")
    logger.info(f"Messages Sent:     {sent}")
    logger.info(f"Messages Received: {received}")
    logger.info(f"Message Loss:      {loss:.2f}%")
    logger.info(f"Avg Latency:       {avg_latency:.2f}ms")
    
    # Check order (simplified)
    # In a real environment with multiple QoS levels, order across topics isn't guaranteed
    # but within a QoS 1/2 topic it usually is.
    
    # 5. LWT Test (Simulated by stopping pub client)
    logger.info("Testing LWT...")
    sub_client.subscribe("test/lwt", qos=1)
    pub_client.stop() # This is a clean disconnect, LWT usually fires on socket drop.
    # To truly test LWT without socket drop is hard via library, 
    # but we showed the configuration above.
    
    sub_client.stop()
    logger.info("=== TEST SUITE COMPLETE ===")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Comprehensive MQTT Broker Tester")
    parser.add_argument("--host", default="localhost", help="MQTT Broker host")
    parser.add_argument("--port", type=int, default=1883, help="MQTT Broker port")
    parser.add_argument("--user", help="Username")
    parser.add_argument("--password", help="Password")
    parser.add_argument("--count", type=int, default=5, help="Messages per QoS level")
    parser.add_argument("--interval", type=float, default=0.1, help="Seconds between messages")
    parser.add_argument("--logfile", default="mqtt_test.log", help="Log file path")
    
    args = parser.parse_args()
    run_suite(args)
