"""
MQTT Communication Layer
Handles bidirectional communication between simulator and detection system
"""

import paho.mqtt.client as mqtt
import json
import threading
import time
from datetime import datetime
from typing import Callable, Dict, Optional
from queue import Queue
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MQTTBrokerConfig:
    """MQTT Broker configuration"""
    
    def __init__(self, 
                 host: str = "localhost",
                 port: int = 1883,
                 username: Optional[str] = None,
                 password: Optional[str] = None):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.keep_alive = 60


class MQTTTopics:
    """MQTT Topic definitions for Water Leak Detection System"""
    
    # Publisher topics (Simulator sends)
    SENSOR_DATA = "esp32/sensors"           # Sensor readings
    SYSTEM_STATUS = "esp32/status"          # System heartbeat
    
    # Subscriber topics (Simulator receives)
    VALVE_COMMAND = "esp32/commands"        # Valve control commands
    OVERRIDE_COMMAND = "esp32/override"     # Override commands
    
    # Detection system publishes
    DETECTION_RESULT = "detection/result"   # Detection analysis result
    ALERT = "detection/alert"               # Critical alerts
    
    @staticmethod
    def get_all_topics() -> list:
        """Get all topic names"""
        return [
            MQTTTopics.SENSOR_DATA,
            MQTTTopics.SYSTEM_STATUS,
            MQTTTopics.VALVE_COMMAND,
            MQTTTopics.OVERRIDE_COMMAND,
            MQTTTopics.DETECTION_RESULT,
            MQTTTopics.ALERT
        ]


class SimulatedESP32Client:
    """
    Simulates ESP32 MQTT client publishing sensor data and receiving commands
    """
    
    def __init__(self, broker_config: MQTTBrokerConfig, client_id: str = "esp32_sim"):
        self.config = broker_config
        self.client_id = client_id
        self.client = mqtt.Client(client_id=client_id)
        self.connected = False
        self.message_queue = Queue()
        
        # Callbacks
        self.on_command_callback: Optional[Callable] = None
        self.on_override_callback: Optional[Callable] = None
        
        # Setup MQTT callbacks
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self.client.on_publish = self._on_publish
    
    def _on_connect(self, client, userdata, flags, rc):
        """On connection callback"""
        if rc == 0:
            self.connected = True
            logger.info(f"[{self.client_id}] Connected to MQTT broker")
            
            # Subscribe to command topics
            self.client.subscribe(MQTTTopics.VALVE_COMMAND)
            self.client.subscribe(MQTTTopics.OVERRIDE_COMMAND)
            logger.info(f"[{self.client_id}] Subscribed to command topics")
        else:
            logger.error(f"[{self.client_id}] Connection failed with code {rc}")
    
    def _on_disconnect(self, client, userdata, rc):
        """On disconnection callback"""
        self.connected = False
        if rc != 0:
            logger.warning(f"[{self.client_id}] Unexpected disconnection. RC: {rc}")
        else:
            logger.info(f"[{self.client_id}] Disconnected from MQTT broker")
    
    def _on_message(self, client, userdata, msg):
        """On message received callback"""
        try:
            payload = json.loads(msg.payload.decode())
            
            if msg.topic == MQTTTopics.VALVE_COMMAND:
                logger.info(f"[{self.client_id}] Received VALVE_COMMAND: {payload}")
                if self.on_command_callback:
                    self.on_command_callback(payload)
            
            elif msg.topic == MQTTTopics.OVERRIDE_COMMAND:
                logger.info(f"[{self.client_id}] Received OVERRIDE_COMMAND: {payload}")
                if self.on_override_callback:
                    self.on_override_callback(payload)
            
            self.message_queue.put({
                "topic": msg.topic,
                "payload": payload,
                "timestamp": datetime.now().isoformat()
            })
        except json.JSONDecodeError:
            logger.error(f"[{self.client_id}] Failed to decode JSON: {msg.payload}")
        except Exception as e:
            logger.error(f"[{self.client_id}] Error processing message: {e}")
    
    def _on_publish(self, client, userdata, mid):
        """On publish callback"""
        logger.debug(f"[{self.client_id}] Message {mid} published")
    
    def connect(self):
        """Connect to MQTT broker"""
        try:
            if self.config.username and self.config.password:
                self.client.username_pw_set(self.config.username, self.config.password)
            
            self.client.connect(self.config.host, self.config.port, self.config.keep_alive)
            self.client.loop_start()
            
            # Wait for connection
            timeout = 5
            while not self.connected and timeout > 0:
                time.sleep(0.1)
                timeout -= 0.1
            
            if not self.connected:
                raise ConnectionError("Failed to connect to MQTT broker")
            
            logger.info(f"[{self.client_id}] Successfully connected")
        except Exception as e:
            logger.error(f"[{self.client_id}] Connection error: {e}")
            raise
    
    def disconnect(self):
        """Disconnect from MQTT broker"""
        self.client.loop_stop()
        self.client.disconnect()
        self.connected = False
        logger.info(f"[{self.client_id}] Disconnected")
    
    def publish_sensor_data(self, sensor_data: Dict) -> bool:
        """
        Publish sensor data (simulated ESP32 reading)
        
        Args:
            sensor_data: Dictionary with sensor values
            
        Returns:
            True if published successfully
        """
        try:
            payload = json.dumps(sensor_data)
            result = self.client.publish(MQTTTopics.SENSOR_DATA, payload, qos=1)
            
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                logger.debug(f"[{self.client_id}] Published sensor data: {sensor_data}")
                return True
            else:
                logger.error(f"[{self.client_id}] Publish failed with RC: {result.rc}")
                return False
        except Exception as e:
            logger.error(f"[{self.client_id}] Error publishing sensor data: {e}")
            return False
    
    def publish_status(self, status: Dict) -> bool:
        """Publish system status"""
        try:
            payload = json.dumps(status)
            result = self.client.publish(MQTTTopics.SYSTEM_STATUS, payload, qos=1)
            return result.rc == mqtt.MQTT_ERR_SUCCESS
        except Exception as e:
            logger.error(f"[{self.client_id}] Error publishing status: {e}")
            return False
    
    def set_command_callback(self, callback: Callable):
        """Set callback for valve commands"""
        self.on_command_callback = callback
    
    def set_override_callback(self, callback: Callable):
        """Set callback for override commands"""
        self.on_override_callback = callback


class DetectionSystemClient:
    """
    Detection system MQTT client that subscribes to sensor data
    and publishes detection results and alerts
    """
    
    def __init__(self, broker_config: MQTTBrokerConfig, client_id: str = "detection_sys"):
        self.config = broker_config
        self.client_id = client_id
        self.client = mqtt.Client(client_id=client_id)
        self.connected = False
        self.message_queue = Queue()
        
        # Callbacks
        self.on_sensor_data_callback: Optional[Callable] = None
        
        # Setup MQTT callbacks
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self.client.on_publish = self._on_publish
    
    def _on_connect(self, client, userdata, flags, rc):
        """On connection callback"""
        if rc == 0:
            self.connected = True
            logger.info(f"[{self.client_id}] Connected to MQTT broker")
            
            # Subscribe to sensor data
            self.client.subscribe(MQTTTopics.SENSOR_DATA)
            logger.info(f"[{self.client_id}] Subscribed to sensor data")
        else:
            logger.error(f"[{self.client_id}] Connection failed with code {rc}")
    
    def _on_disconnect(self, client, userdata, rc):
        """On disconnection callback"""
        self.connected = False
        if rc != 0:
            logger.warning(f"[{self.client_id}] Unexpected disconnection. RC: {rc}")
    
    def _on_message(self, client, userdata, msg):
        """On message received callback"""
        try:
            payload = json.loads(msg.payload.decode())
            
            if msg.topic == MQTTTopics.SENSOR_DATA:
                logger.debug(f"[{self.client_id}] Received sensor data")
                if self.on_sensor_data_callback:
                    self.on_sensor_data_callback(payload)
            
            self.message_queue.put({
                "topic": msg.topic,
                "payload": payload,
                "timestamp": datetime.now().isoformat()
            })
        except json.JSONDecodeError:
            logger.error(f"[{self.client_id}] Failed to decode JSON")
        except Exception as e:
            logger.error(f"[{self.client_id}] Error processing message: {e}")
    
    def _on_publish(self, client, userdata, mid):
        """On publish callback"""
        logger.debug(f"[{self.client_id}] Message {mid} published")
    
    def connect(self):
        """Connect to MQTT broker"""
        try:
            if self.config.username and self.config.password:
                self.client.username_pw_set(self.config.username, self.config.password)
            
            self.client.connect(self.config.host, self.config.port, self.config.keep_alive)
            self.client.loop_start()
            
            # Wait for connection
            timeout = 5
            while not self.connected and timeout > 0:
                time.sleep(0.1)
                timeout -= 0.1
            
            if not self.connected:
                raise ConnectionError("Failed to connect to MQTT broker")
            
            logger.info(f"[{self.client_id}] Successfully connected")
        except Exception as e:
            logger.error(f"[{self.client_id}] Connection error: {e}")
            raise
    
    def disconnect(self):
        """Disconnect from MQTT broker"""
        self.client.loop_stop()
        self.client.disconnect()
        self.connected = False
        logger.info(f"[{self.client_id}] Disconnected")
    
    def publish_detection_result(self, result: Dict) -> bool:
        """Publish detection analysis result"""
        try:
            payload = json.dumps(result)
            resp = self.client.publish(MQTTTopics.DETECTION_RESULT, payload, qos=1)
            
            if resp.rc == mqtt.MQTT_ERR_SUCCESS:
                logger.info(f"[{self.client_id}] Published detection result")
                return True
            return False
        except Exception as e:
            logger.error(f"[{self.client_id}] Error publishing result: {e}")
            return False
    
    def publish_alert(self, alert: Dict) -> bool:
        """Publish critical alert"""
        try:
            payload = json.dumps(alert)
            resp = self.client.publish(MQTTTopics.ALERT, payload, qos=1)
            
            if resp.rc == mqtt.MQTT_ERR_SUCCESS:
                logger.warning(f"[{self.client_id}] Published alert: {alert['severity']}")
                return True
            return False
        except Exception as e:
            logger.error(f"[{self.client_id}] Error publishing alert: {e}")
            return False
    
    def publish_valve_command(self, command: Dict) -> bool:
        """Publish valve control command to ESP32"""
        try:
            payload = json.dumps(command)
            resp = self.client.publish(MQTTTopics.VALVE_COMMAND, payload, qos=1)
            
            if resp.rc == mqtt.MQTT_ERR_SUCCESS:
                logger.info(f"[{self.client_id}] Published valve command: {command['action']}")
                return True
            return False
        except Exception as e:
            logger.error(f"[{self.client_id}] Error publishing command: {e}")
            return False
    
    def set_sensor_data_callback(self, callback: Callable):
        """Set callback for sensor data"""
        self.on_sensor_data_callback = callback


class MQTTConnectionPool:
    """
    Manages multiple MQTT client connections for the simulation
    """
    
    def __init__(self, broker_config: MQTTBrokerConfig):
        self.config = broker_config
        self.esp32_client = None
        self.detection_client = None
        self.connected = False
    
    def setup(self) -> bool:
        """Setup all MQTT clients"""
        try:
            logger.info("Setting up MQTT connection pool...")
            
            # Create ESP32 simulator client
            self.esp32_client = SimulatedESP32Client(self.config)
            self.esp32_client.connect()
            
            # Create Detection system client
            self.detection_client = DetectionSystemClient(self.config)
            self.detection_client.connect()
            
            self.connected = True
            logger.info("MQTT connection pool ready")
            return True
        except Exception as e:
            logger.error(f"Failed to setup MQTT connection pool: {e}")
            return False
    
    def teardown(self):
        """Teardown all MQTT connections"""
        if self.esp32_client:
            self.esp32_client.disconnect()
        if self.detection_client:
            self.detection_client.disconnect()
        self.connected = False
        logger.info("MQTT connection pool closed")


if __name__ == "__main__":
    # Test MQTT connectivity
    config = MQTTBrokerConfig(host="localhost", port=1883)
    
    # Try to create client (requires working MQTT broker)
    try:
        esp32 = SimulatedESP32Client(config)
        print("MQTT client created successfully")
        print("Note: Requires MQTT broker running on localhost:1883")
    except Exception as e:
        print(f"Error: {e}")
