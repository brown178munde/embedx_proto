"""
Water Leak Detection Logic - Python Implementation
Mirrors ESP32 firmware logic for simulation and validation
"""

import json
from datetime import datetime, timedelta
from typing import Dict, List, Tuple
import math

class WaterLeakDetectionSystem:
    """
    Detection system with baseline learning and anomaly detection
    Thresholds:
    - Normal: 0-5% loss
    - Warning: 5-15% loss
    - Critical: >15% loss
    """
    
    def __init__(self, calibration_constant: float = 7.5):
        """
        Initialize detection system
        
        Args:
            calibration_constant: YF-S201 Hz per L/min (default 7.5)
        """
        self.calibration = calibration_constant
        self.baseline_data = {}  # hourly baseline for anomaly detection
        self.learning_phase = True
        self.learning_period_hours = 72  # 3 days
        self.learning_data_collected = 0
        
        # Thresholds
        self.NORMAL_THRESHOLD = 5.0      # 0-5%
        self.WARNING_THRESHOLD = 15.0    # 5-15%
        self.CRITICAL_THRESHOLD = 15.0   # >15%
        self.ANOMALY_MULTIPLIER = 1.5    # 1.5x baseline
        
    def calculate_flow_rate(self, pulse_count: int, time_interval_sec: int = 10) -> float:
        """
        Calculate flow rate in L/min from pulse count
        
        Args:
            pulse_count: Number of pulses counted
            time_interval_sec: Time interval in seconds
            
        Returns:
            Flow rate in L/min
        """
        if time_interval_sec == 0:
            return 0.0
        
        # Convert to Hz (pulses per second)
        frequency = pulse_count / time_interval_sec
        
        # Convert Hz to L/min using calibration
        flow_rate_lpm = frequency / self.calibration
        
        return max(0.0, flow_rate_lpm)
    
    def calculate_percentage_loss(self, flow_rate_1: float, flow_rate_2: float) -> float:
        """
        Calculate percentage loss between two flow rates
        
        Formula: ((V1 - V2) / V1) * 100
        
        Args:
            flow_rate_1: First flow rate (L/min)
            flow_rate_2: Second flow rate (L/min)
            
        Returns:
            Percentage loss (0-100)
        """
        if flow_rate_1 == 0:
            return 0.0
        
        loss_percentage = ((flow_rate_1 - flow_rate_2) / flow_rate_1) * 100
        
        # Clamp between 0-100
        return max(0.0, min(100.0, loss_percentage))
    
    def classify_leak_status(self, percentage_loss: float) -> Tuple[str, int]:
        """
        Classify leak status based on percentage loss
        
        Args:
            percentage_loss: Percentage loss value
            
        Returns:
            Tuple of (status_string, valve_state)
            valve_state: 1 = OPEN, 0 = CLOSED
        """
        if percentage_loss >= self.CRITICAL_THRESHOLD:
            return "Critical", 0  # Close valve
        elif percentage_loss >= 5.0:
            return "Warning", 1   # Keep valve open but alert
        else:
            return "Normal", 1    # Normal operation
    
    def update_baseline(self, hour_of_day: int, flow_rate: float):
        """
        Update hourly baseline for anomaly detection (during learning phase)
        
        Args:
            hour_of_day: Hour of day (0-23)
            flow_rate: Flow rate reading
        """
        if hour_of_day not in self.baseline_data:
            self.baseline_data[hour_of_day] = []
        
        self.baseline_data[hour_of_day].append(flow_rate)
    
    def get_baseline_average(self, hour_of_day: int) -> float:
        """
        Get average baseline for specific hour
        
        Args:
            hour_of_day: Hour of day (0-23)
            
        Returns:
            Average flow rate or 0.0 if no baseline exists
        """
        if hour_of_day not in self.baseline_data or len(self.baseline_data[hour_of_day]) == 0:
            return 0.0
        
        return sum(self.baseline_data[hour_of_day]) / len(self.baseline_data[hour_of_day])
    
    def detect_anomaly(self, current_flow: float, hour_of_day: int) -> bool:
        """
        Detect flow anomaly based on baseline
        Anomaly = current_flow > baseline_average * 1.5
        
        Args:
            current_flow: Current flow rate
            hour_of_day: Hour of day for baseline lookup
            
        Returns:
            True if anomaly detected, False otherwise
        """
        if not self.learning_phase:
            baseline = self.get_baseline_average(hour_of_day)
            threshold = baseline * self.ANOMALY_MULTIPLIER
            return current_flow > threshold
        
        return False
    
    def process_reading(self, 
                       timestamp: datetime,
                       flow_rate_1: float,
                       flow_rate_2: float,
                       water_level: float) -> Dict:
        """
        Process a complete sensor reading and detect leaks
        
        Args:
            timestamp: Reading timestamp
            flow_rate_1: First flow sensor (L/min)
            flow_rate_2: Second flow sensor (L/min)
            water_level: Water level (0-100%)
            
        Returns:
            Dictionary with detection results
        """
        hour = timestamp.hour
        
        # Calculate loss
        percentage_loss = self.calculate_percentage_loss(flow_rate_1, flow_rate_2)
        
        # Classify leak
        leak_status, valve_state = self.classify_leak_status(percentage_loss)
        
        # Check for anomaly
        anomaly_detected = self.detect_anomaly(flow_rate_1, hour)
        anomaly_status = "Anomaly" if anomaly_detected else "Normal"
        
        # Update baseline during learning phase
        if self.learning_phase and flow_rate_1 > 0:
            self.update_baseline(hour, flow_rate_1)
            self.learning_data_collected += 1
            # Learning phase complete after 72 hours of data
            if self.learning_data_collected >= 72:
                self.learning_phase = False
        
        return {
            "timestamp": timestamp.isoformat(),
            "flow_rate_1": round(flow_rate_1, 2),
            "flow_rate_2": round(flow_rate_2, 2),
            "percentage_loss": round(percentage_loss, 2),
            "water_level": round(water_level, 1),
            "valve_state": valve_state,
            "leak_status": leak_status,
            "anomaly_status": anomaly_status,
            "system_online": 1,
            "decision": {
                "action": "CLOSE_VALVE" if valve_state == 0 else "KEEP_OPEN",
                "reason": leak_status if leak_status != "Normal" else "Normal operation",
                "confidence": 100 if percentage_loss >= 5 else (50 if anomaly_detected else 100)
            }
        }
    
    def validate_threshold_crossing(self, previous_status: str, current_status: str) -> Dict:
        """
        Detect when thresholds are crossed for decision making
        
        Args:
            previous_status: Previous leak status
            current_status: Current leak status
            
        Returns:
            Dictionary with transition information
        """
        transition = f"{previous_status} → {current_status}"
        
        crossing_events = {
            "Normal → Warning": {"action": "ALERT_USER", "severity": 2},
            "Normal → Critical": {"action": "CLOSE_VALVE_ALERT", "severity": 3},
            "Warning → Critical": {"action": "CLOSE_VALVE_IMMEDIATE", "severity": 3},
            "Warning → Normal": {"action": "CLEAR_ALERT", "severity": 1},
            "Critical → Warning": {"action": "KEEP_VALVE_CLOSED", "severity": 2},
            "Critical → Normal": {"action": "REOPEN_VALVE_MANUAL", "severity": 1},
        }
        
        return crossing_events.get(transition, {"action": "NONE", "severity": 0})
    
    def generate_alert_json(self, detection_result: Dict, severity: str) -> str:
        """
        Generate alert JSON for MQTT publishing
        
        Args:
            detection_result: Result from process_reading
            severity: "Warning" or "Critical"
            
        Returns:
            JSON string for alert
        """
        alert = {
            "timestamp": detection_result["timestamp"],
            "alert_type": "Leak Detected",
            "severity": severity,
            "percentage_loss": detection_result["percentage_loss"],
            "flow_rate_1": detection_result["flow_rate_1"],
            "flow_rate_2": detection_result["flow_rate_2"],
            "action_taken": detection_result["decision"]["action"],
            "valve_command": "CLOSE" if detection_result["valve_state"] == 0 else "OPEN"
        }
        return json.dumps(alert)


class SimulationOrchestrator:
    """
    Orchestrates simulation workflow:
    1. Read CSV data
    2. Process through detection logic
    3. Publish to MQTT
    4. Subscribe to responses
    5. Log progression
    """
    
    def __init__(self):
        self.detection_system = WaterLeakDetectionSystem()
        self.previous_status = "Normal"
        self.event_log = []
    
    def log_event(self, event_type: str, details: Dict):
        """Log simulation event"""
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "event_type": event_type,
            "details": details
        }
        self.event_log.append(log_entry)
        return log_entry
    
    def process_csv_row(self, row: Dict) -> Dict:
        """
        Process single CSV row through detection system
        
        Args:
            row: Dictionary with CSV columns
            
        Returns:
            Enriched result with detection data
        """
        timestamp = datetime.fromisoformat(row["timestamp"])
        
        result = self.detection_system.process_reading(
            timestamp=timestamp,
            flow_rate_1=float(row["flow_rate_1"]),
            flow_rate_2=float(row["flow_rate_2"]),
            water_level=float(row["water_level"])
        )
        
        # Check for status transitions
        current_status = result["leak_status"]
        if current_status != self.previous_status:
            transition = self.detection_system.validate_threshold_crossing(
                self.previous_status, 
                current_status
            )
            self.log_event("STATUS_TRANSITION", {
                "from": self.previous_status,
                "to": current_status,
                "action": transition["action"],
                "severity": transition["severity"]
            })
            self.previous_status = current_status
            result["transition"] = transition
        
        return result


# Example usage
if __name__ == "__main__":
    system = WaterLeakDetectionSystem()
    
    # Test normal operation
    result = system.process_reading(
        datetime.now(),
        flow_rate_1=2.5,
        flow_rate_2=2.45,
        water_level=75.0
    )
    print("Normal Operation:", json.dumps(result, indent=2))
    
    # Test critical leak
    result = system.process_reading(
        datetime.now(),
        flow_rate_1=1.5,
        flow_rate_2=0.5,
        water_level=76.0
    )
    print("\nCritical Leak:", json.dumps(result, indent=2))
    print("Decision:", result["decision"])
