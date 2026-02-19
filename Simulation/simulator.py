"""
Complete Water Leak Detection Simulator
Orchestrates: CSV data → MQTT publish → Detection → Analysis → Valve control
"""

import csv
import json
import time
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
import logging

from detection_logic import WaterLeakDetectionSystem, SimulationOrchestrator
from mqtt_layer import MQTTBrokerConfig, MQTTConnectionPool, SimulatedESP32Client, DetectionSystemClient

# Setup logging with file output
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - [%(name)s] - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('simulation.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class WaterLeakSimulator:
    """
    Complete simulation orchestrator combining:
    1. CSV dataset playback
    2. Detection logic processing
    3. MQTT communication
    4. Real-time monitoring and logging
    """
    
    def __init__(self, 
                 csv_file: str,
                 broker_host: str = "localhost",
                 broker_port: int = 1883,
                 playback_speed: float = 1.0):
        """
        Initialize simulator
        
        Args:
            csv_file: Path to sensor data CSV
            broker_host: MQTT broker hostname
            broker_port: MQTT broker port
            playback_speed: Simulation speed (1.0 = real-time)
        """
        self.csv_file = csv_file
        self.playback_speed = playback_speed
        self.running = False
        self.paused = False
        
        # Configuration
        self.broker_config = MQTTBrokerConfig(
            host=broker_host,
            port=broker_port
        )
        
        # Components
        self.mqtt_pool: Optional[MQTTConnectionPool] = None
        self.detection_system = WaterLeakDetectionSystem()
        self.orchestrator = SimulationOrchestrator()
        
        # Statistics
        self.stats = {
            "total_readings": 0,
            "normal_count": 0,
            "warning_count": 0,
            "critical_count": 0,
            "anomaly_count": 0,
            "valve_commands": 0,
            "alerts_triggered": 0,
            "start_time": None,
            "end_time": None
        }
        
        # Valve state tracking
        self.valve_state = 1  # 1 = OPEN, 0 = CLOSED
        self.previous_valve_state = 1
        
        # Event log
        self.events = []
    
    def load_csv_data(self) -> List[Dict]:
        """
        Load sensor data from CSV file
        
        Returns:
            List of row dictionaries
        """
        try:
            data = []
            with open(self.csv_file, 'r') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    data.append(row)
            
            logger.info(f"Loaded {len(data)} rows from {self.csv_file}")
            return data
        except Exception as e:
            logger.error(f"Failed to load CSV: {e}")
            raise
    
    def setup_mqtt(self) -> bool:
        """Setup MQTT connections"""
        try:
            logger.info("Initializing MQTT connections...")
            self.mqtt_pool = MQTTConnectionPool(self.broker_config)
            
            if not self.mqtt_pool.setup():
                logger.error("MQTT setup failed")
                return False
            
            # Setup detection client sensor data callback
            self.mqtt_pool.detection_client.set_sensor_data_callback(
                self._on_sensor_data
            )
            
            # Setup ESP32 client command callbacks
            self.mqtt_pool.esp32_client.set_command_callback(
                self._on_valve_command
            )
            
            logger.info("MQTT connections established")
            return True
        except Exception as e:
            logger.error(f"MQTT setup error: {e}")
            return False
    
    def _on_sensor_data(self, sensor_data: Dict):
        """Callback when sensor data is received via MQTT"""
        logger.debug(f"Detection system received sensor data")
    
    def _on_valve_command(self, command: Dict):
        """Callback when valve command is received"""
        logger.info(f"ESP32 received command: {command.get('action', 'UNKNOWN')}")
        self.valve_state = command.get('valve_state', self.valve_state)
        self.stats["valve_commands"] += 1
    
    def process_reading(self, row: Dict) -> Dict:
        """
        Process single CSV row through entire pipeline
        
        Args:
            row: CSV row as dictionary
            
        Returns:
            Complete analysis result
        """
        try:
            # Parse data
            timestamp = datetime.fromisoformat(row["timestamp"])
            flow_rate_1 = float(row["flow_rate_1"])
            flow_rate_2 = float(row["flow_rate_2"])
            water_level = float(row["water_level"])
            
            # Run detection logic
            result = self.orchestrator.process_csv_row(row)
            
            # Update statistics
            self.stats["total_readings"] += 1
            leak_status = result["leak_status"]
            if leak_status == "Normal":
                self.stats["normal_count"] += 1
            elif leak_status == "Warning":
                self.stats["warning_count"] += 1
            elif leak_status == "Critical":
                self.stats["critical_count"] += 1
            
            if result["anomaly_status"] == "Anomaly":
                self.stats["anomaly_count"] += 1
            
            # Update valve state from decision
            self.previous_valve_state = self.valve_state
            self.valve_state = result["valve_state"]
            
            # Prepare MQTT payload
            mqtt_payload = {
                "timestamp": result["timestamp"],
                "flow_rate_1": result["flow_rate_1"],
                "flow_rate_2": result["flow_rate_2"],
                "percentage_loss": result["percentage_loss"],
                "water_level": result["water_level"],
                "valve_state": self.valve_state,
                "leak_status": leak_status,
                "anomaly_status": result["anomaly_status"],
                "system_online": 1
            }
            
            # Publish sensor data via MQTT
            if self.mqtt_pool and self.mqtt_pool.esp32_client.connected:
                self.mqtt_pool.esp32_client.publish_sensor_data(mqtt_payload)
            
            # Publish detection result
            if self.mqtt_pool and self.mqtt_pool.detection_client.connected:
                self.mqtt_pool.detection_client.publish_detection_result(result)
            
            # Publish alert if necessary
            if leak_status != "Normal":
                alert = {
                    "timestamp": result["timestamp"],
                    "leak_status": leak_status,
                    "percentage_loss": result["percentage_loss"],
                    "valve_command": "CLOSE" if self.valve_state == 0 else "OPEN"
                }
                
                if self.mqtt_pool and self.mqtt_pool.detection_client.connected:
                    self.mqtt_pool.detection_client.publish_alert(alert)
                    self.stats["alerts_triggered"] += 1
                    logger.warning(f"ALERT: {leak_status} leak detected - {result['percentage_loss']}% loss")
            
            # Handle valve state changes
            if self.valve_state != self.previous_valve_state:
                valve_cmd = {
                    "timestamp": result["timestamp"],
                    "action": "CLOSE_VALVE" if self.valve_state == 0 else "OPEN_VALVE",
                    "valve_state": self.valve_state,
                    "reason": leak_status
                }
                
                if self.mqtt_pool and self.mqtt_pool.detection_client.connected:
                    self.mqtt_pool.detection_client.publish_valve_command(valve_cmd)
                    logger.info(f"Valve command sent: {valve_cmd['action']}")
            
            return result
        except Exception as e:
            logger.error(f"Error processing reading: {e}")
            return None
    
    def run_simulation(self, use_mqtt: bool = True) -> bool:
        """
        Run complete simulation
        
        Args:
            use_mqtt: Whether to use MQTT for communication
            
        Returns:
            True if successful
        """
        try:
            logger.info("=" * 60)
            logger.info("WATER LEAK DETECTION SIMULATION STARTED")
            logger.info("=" * 60)
            
            self.stats["start_time"] = datetime.now()
            
            # Load data
            data = self.load_csv_data()
            if not data:
                logger.error("No data to simulate")
                return False
            
            # Setup MQTT if requested
            if use_mqtt:
                if not self.setup_mqtt():
                    logger.warning("MQTT setup failed - continuing without MQTT")
            
            # Display simulation info
            logger.info(f"Simulation Configuration:")
            logger.info(f"  - Readings: {len(data)}")
            logger.info(f"  - Playback Speed: {self.playback_speed}x")
            logger.info(f"  - MQTT Broker: {self.broker_config.host}:{self.broker_config.port}")
            logger.info(f"  - Using MQTT: {use_mqtt and self.mqtt_pool is not None}")
            logger.info("")
            
            self.running = True
            start_timestamp = None
            
            # Process each reading
            for idx, row in enumerate(data):
                while self.paused and self.running:
                    time.sleep(0.1)
                
                if not self.running:
                    break
                
                # Get timestamp for timing
                if start_timestamp is None:
                    start_timestamp = datetime.fromisoformat(row["timestamp"])
                
                current_timestamp = datetime.fromisoformat(row["timestamp"])
                
                # Calculate delay
                if idx > 0:
                    time_diff = (current_timestamp - start_timestamp).total_seconds()
                    real_delay = time_diff / self.playback_speed
                    actual_start = (data[0]["timestamp"])
                    logger.debug(f"Processing reading {idx+1}/{len(data)}: {current_timestamp}")
                else:
                    logger.info(f"Starting playback from {current_timestamp}")
                
                # Process reading
                result = self.process_reading(row)
                if result:
                    self.events.append({
                        "reading_index": idx,
                        "result": result,
                        "timestamp": datetime.now().isoformat()
                    })
                
                # Small delay between readings
                time.sleep(0.01 / self.playback_speed)
            
            self.stats["end_time"] = datetime.now()
            self.running = False
            
            # Print summary
            self.print_summary()
            
            # Cleanup
            if self.mqtt_pool:
                self.mqtt_pool.teardown()
            
            logger.info("=" * 60)
            logger.info("SIMULATION COMPLETED SUCCESSFULLY")
            logger.info("=" * 60)
            
            return True
        except Exception as e:
            logger.error(f"Simulation error: {e}")
            self.running = False
            return False
    
    def print_summary(self):
        """Print simulation summary"""
        duration = (self.stats["end_time"] - self.stats["start_time"]).total_seconds()
        
        logger.info("")
        logger.info("SIMULATION SUMMARY")
        logger.info("-" * 60)
        logger.info(f"Total Readings Processed: {self.stats['total_readings']}")
        logger.info(f"  - Normal Operations: {self.stats['normal_count']}")
        logger.info(f"  - Warning Leaks: {self.stats['warning_count']}")
        logger.info(f"  - Critical Leaks: {self.stats['critical_count']}")
        logger.info(f"  - Anomalies Detected: {self.stats['anomaly_count']}")
        logger.info(f"Valve Commands Issued: {self.stats['valve_commands']}")
        logger.info(f"Alerts Triggered: {self.stats['alerts_triggered']}")
        logger.info(f"Duration: {duration:.2f} seconds")
        logger.info("-" * 60)
    
    def pause(self):
        """Pause simulation"""
        self.paused = True
        logger.info("Simulation paused")
    
    def resume(self):
        """Resume simulation"""
        self.paused = False
        logger.info("Simulation resumed")
    
    def stop(self):
        """Stop simulation"""
        self.running = False
        logger.info("Simulation stopped")
    
    def export_events(self, output_file: str):
        """Export events to JSON file"""
        try:
            with open(output_file, 'w') as f:
                json.dump(self.events, f, indent=2)
            logger.info(f"Events exported to {output_file}")
        except Exception as e:
            logger.error(f"Failed to export events: {e}")


def main():
    """Main entry point for simulation"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Water Leak Detection Simulator")
    parser.add_argument("--csv", default="sample_data.csv", help="CSV data file")
    parser.add_argument("--broker", default="localhost", help="MQTT broker host")
    parser.add_argument("--port", type=int, default=1883, help="MQTT broker port")
    parser.add_argument("--speed", type=float, default=1.0, help="Playback speed (1.0 = real-time)")
    parser.add_argument("--no-mqtt", action="store_true", help="Disable MQTT")
    parser.add_argument("--output", default="simulation_events.json", help="Event output file")
    
    args = parser.parse_args()
    
    # Create simulator
    simulator = WaterLeakSimulator(
        csv_file=args.csv,
        broker_host=args.broker,
        broker_port=args.port,
        playback_speed=args.speed
    )
    
    try:
        # Run simulation
        success = simulator.run_simulation(use_mqtt=not args.no_mqtt)
        
        # Export events
        simulator.export_events(args.output)
        
        if success:
            logger.info("Simulation completed successfully")
        else:
            logger.error("Simulation failed")
            return 1
    except KeyboardInterrupt:
        logger.info("Simulation interrupted by user")
        simulator.stop()
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())
