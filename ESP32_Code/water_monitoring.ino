#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <Wire.h>
#include <RTClib.h>
#include <time.h>

// ============== PIN CONFIGURATION ==============
#define FLOW_SENSOR_1_PIN 19  // Flow sensor near tank (GPIO 19 - supports interrupts)
#define FLOW_SENSOR_2_PIN 22  // Flow sensor near tap (GPIO 22 - supports interrupts)
#define WATER_LEVEL_PIN 33    // Water level sensor (GPIO 33, ADC)
#define SOLENOID_RELAY_PIN 32 // Relay to control solenoid valve

// ============== WiFi & SUPABASE CONFIGURATION ==============
const char* SSID = "YOUR_SSID";
const char* PASSWORD = "YOUR_PASSWORD";

// Supabase configuration
const char* SUPABASE_URL = "https://YOUR_PROJECT.supabase.co";
const char* SUPABASE_KEY = "YOUR_ANON_KEY";
const char* SUPABASE_TABLE = "water_readings";
const char* ALERT_TABLE = "alerts";

// ============== SENSOR CALIBRATION ==============
const float FLOW_SENSOR_CALIBRATION = 7.5; // YF-S201: 7.5 Hz per L/min (frequency/calibration = flow rate)
const int WATER_LEVEL_IN_AIR = 4095;       // ADC value when sensor is in air
const int WATER_LEVEL_IN_WATER = 1000;     // ADC value when sensor is fully submerged
const float TANK_HEIGHT_CM = 100.0;        // Tank height in cm

// ============== DETECTION THRESHOLDS ==============
const float NORMAL_LOSS_THRESHOLD = 5.0;         // <5% normal loss
const float WARNING_LOSS_THRESHOLD = 15.0;       // 5-15% warning
const float CRITICAL_LOSS_THRESHOLD = 15.0;      // >15% critical

const float ANOMALY_THRESHOLD = 1.5;             // Ratio to baseline
const unsigned long TIME_WINDOW_MS = 60000;      // 60 second window for volume calculation

// ============== VARIABLES ==============
WiFiClientSecure wifiClient;
volatile unsigned long pulse1_count = 0;
volatile unsigned long pulse2_count = 0;

unsigned long last_window_time = 0;
unsigned long accumulated_volume_1 = 0;  // In ml
unsigned long accumulated_volume_2 = 0;  // In ml

// Baseline usage tracking
struct BaselineData {
  uint8_t hour;
  float hourly_usage_ml;
} baseline[24]; // One entry per hour

bool baseline_initialized = false;
int baseline_days_collected = 0;
const int BASELINE_DAYS_REQUIRED = 3; // Collect 3 days of baseline before activation

// Global variables for monitoring
struct SystemState {
  float current_flow_rate_1;
  float current_flow_rate_2;
  float percentage_loss;
  float water_level_cm;
  uint8_t valve_state;  // 0 = CLOSED, 1 = OPEN
  String leak_status;   // "Normal", "Warning", "Critical"
  String anomaly_status;
  uint8_t system_online;
  unsigned long last_reading_time;
  float daily_total_ml;
  unsigned long last_upload_time;
} system_state;

// RTC
RTC_DS3231 rtc;

// Manual control flag
bool manual_valve_override = false;

// ============== INTERRUPT HANDLERS ==============
void IRAM_ATTR flow_sensor_1_interrupt() {
  pulse1_count++;
}

void IRAM_ATTR flow_sensor_2_interrupt() {
  pulse2_count++;
}

// ============== SETUP ==============
void setup() {
  Serial.begin(115200);
  delay(1000);
  
  Serial.println("\n\n=== Water Monitoring System Starting ===");
  
  // Initialize pins
  pinMode(FLOW_SENSOR_1_PIN, INPUT);
  pinMode(FLOW_SENSOR_2_PIN, INPUT);
  pinMode(WATER_LEVEL_PIN, INPUT);
  pinMode(SOLENOID_RELAY_PIN, OUTPUT);
  
  // Initial valve state: CLOSED
  digitalWrite(SOLENOID_RELAY_PIN, LOW);
  
  system_state.valve_state = 0;
  system_state.daily_total_ml = 0;
  
  // Initialize RTC
  if (!rtc.begin()) {
    Serial.println("ERROR: RTC not found!");
  } else {
    Serial.println("RTC initialized");
    // Uncomment to set RTC time (set once, then comment out)
    // rtc.adjust(DateTime(F(__DATE__), F(__TIME__)));
  }
  
  // Initialize baseline (will be populated over time)
  initialize_baseline();
  
  // Attach interrupts
  attachInterrupt(digitalPinToInterrupt(FLOW_SENSOR_1_PIN), flow_sensor_1_interrupt, RISING);
  attachInterrupt(digitalPinToInterrupt(FLOW_SENSOR_2_PIN), flow_sensor_2_interrupt, RISING);
  
  // Connect to WiFi
  connect_wifi();
  
  // Disable SSL certificate verification for Supabase
  // WARNING: Not secure for production! Use proper certificates instead.
  wifiClient.setInsecure();
  
  // Initialize last window time
  last_window_time = millis();
  system_state.last_reading_time = millis();
  system_state.last_upload_time = millis();
}

// ============== MAIN LOOP ==============
void loop() {
  // Maintain WiFi connection
  if (WiFi.status() != WL_CONNECTED) {
    connect_wifi();
  }
  
  // Read sensors every second
  unsigned long current_time = millis();
  
  if (current_time - system_state.last_reading_time >= 1000) {
    system_state.last_reading_time = current_time;
    
    // Read all sensors
    read_sensors();
    
    // Check for leaks/theft every TIME_WINDOW
    if (current_time - last_window_time >= TIME_WINDOW_MS) {
      process_detection_logic();
      last_window_time = current_time;
    }
    
    // Upload data every 10 seconds
    if (current_time - system_state.last_upload_time >= 10000) {
      send_data_to_supabase();
      system_state.last_upload_time = current_time;
    }
  }
  
  // Handle serial commands for manual valve control
  handleSerialCommand();
  
  delay(10);
}

// ============== SENSOR READING FUNCTIONS ==============
void read_sensors() {
  // Calculate flow rates from pulses (pulses in 1 second)
  system_state.current_flow_rate_1 = calculate_flow_rate(pulse1_count);
  system_state.current_flow_rate_2 = calculate_flow_rate(pulse2_count);
  
  // Update accumulated volumes (for 60-second window)
  accumulated_volume_1 += (pulse1_count / FLOW_SENSOR_CALIBRATION) * 1000; // Convert to ml
  accumulated_volume_2 += (pulse2_count / FLOW_SENSOR_CALIBRATION) * 1000; // Convert to ml
  
  // Update daily total
  system_state.daily_total_ml += (pulse1_count / FLOW_SENSOR_CALIBRATION) * 1000;
  
  // Reset pulse counts
  pulse1_count = 0;
  pulse2_count = 0;
  
  // Read water level
  int adc_value = analogRead(WATER_LEVEL_PIN);
  system_state.water_level_cm = map(adc_value, WATER_LEVEL_IN_AIR, WATER_LEVEL_IN_WATER, 0, (int)TANK_HEIGHT_CM);
  
  // Clamp water level between 0 and tank height
  if (system_state.water_level_cm < 0) system_state.water_level_cm = 0;
  if (system_state.water_level_cm > TANK_HEIGHT_CM) system_state.water_level_cm = TANK_HEIGHT_CM;
  
  system_state.system_online = 1;
  
  Serial.print("Flow1: ");
  Serial.print(system_state.current_flow_rate_1, 2);
  Serial.print(" L/min | Flow2: ");
  Serial.print(system_state.current_flow_rate_2, 2);
  Serial.print(" L/min | Level: ");
  Serial.print(system_state.water_level_cm, 1);
  Serial.println(" cm");
}

float calculate_flow_rate(unsigned long pulses) {
  // Flow rate in L/min
  // YF-S201: 7.5 Hz per L/min (pulses in 1 second = Hz)
  // Q (L/min) = frequency (Hz) / calibration factor
  float flow_rate_lpm = pulses / FLOW_SENSOR_CALIBRATION;
  return flow_rate_lpm;
}

// ============== DETECTION LOGIC ==============
void process_detection_logic() {
  // Calculate percentage loss
  if (accumulated_volume_1 > 0) {
    system_state.percentage_loss = ((accumulated_volume_1 - accumulated_volume_2) / (float)accumulated_volume_1) * 100.0;
  } else {
    system_state.percentage_loss = 0;
  }
  
  // Classify leak status based on percentage loss
  if (system_state.percentage_loss < NORMAL_LOSS_THRESHOLD) {
    system_state.leak_status = "Normal";
  } else if (system_state.percentage_loss < WARNING_LOSS_THRESHOLD) {
    system_state.leak_status = "Warning";
  } else {
    system_state.leak_status = "Critical";
  }
  
  // Check for anomalies based on time-based pattern
  DateTime now = rtc.now();
  uint8_t current_hour = now.hour();
  
  check_anomaly_detection(current_hour, accumulated_volume_1);
  
  // Auto-control solenoid valve based on leak status
  if (!manual_valve_override) {
    if (system_state.leak_status == "Critical") {
      close_solenoid_valve();
      log_alert("CRITICAL_LEAK", "Critical leak detected! Valve closed automatically.");
    }
  }
  
  // Update baseline if not yet initialized
  if (!baseline_initialized) {
    update_baseline(current_hour, accumulated_volume_1);
    check_baseline_ready();
  }
  
  // Reset accumulated volumes for next window
  accumulated_volume_1 = 0;
  accumulated_volume_2 = 0;
  
  Serial.print("Loss %: ");
  Serial.print(system_state.percentage_loss, 1);
  Serial.print(" | Status: ");
  Serial.print(system_state.leak_status);
  Serial.print(" | Anomaly: ");
  Serial.println(system_state.anomaly_status);
}

void check_anomaly_detection(uint8_t current_hour, unsigned long volume_ml) {
  if (!baseline_initialized) {
    system_state.anomaly_status = "Learning";
    return;
  }
  
  float expected_usage = baseline[current_hour].hourly_usage_ml;
  float threshold = expected_usage * ANOMALY_THRESHOLD;
  
  if (volume_ml > threshold && expected_usage > 100) {  // Avoid false positives during low usage
    system_state.anomaly_status = "Anomaly Detected";
    log_alert("USAGE_ANOMALY", "Abnormal water usage detected for hour " + String(current_hour));
  } else {
    system_state.anomaly_status = "Normal";
  }
}

void initialize_baseline() {
  for (int i = 0; i < 24; i++) {
    baseline[i].hour = i;
    baseline[i].hourly_usage_ml = 500; // Default 500ml per hour for each hour
  }
}

void update_baseline(uint8_t hour, unsigned long current_volume) {
  // Simple moving average update
  float alpha = 0.1; // Learning rate
  baseline[hour].hourly_usage_ml = (alpha * current_volume) + ((1.0 - alpha) * baseline[hour].hourly_usage_ml);
}

void check_baseline_ready() {
  // After collecting data from ~3 different days, mark as initialized
  // This is a simplified check - in production, store to EEPROM
  static unsigned long last_check = 0;
  static int unique_days = 0;
  static uint8_t last_day = 0;
  
  DateTime now = rtc.now();
  if (now.day() != last_day) {
    last_day = now.day();
    unique_days++;
  }
  
  if (unique_days >= BASELINE_DAYS_REQUIRED) {
    baseline_initialized = true;
    Serial.println("BASELINE INITIALIZED - Anomaly detection active!");
  }
}

// ============== VALVE CONTROL ==============
void open_solenoid_valve() {
  digitalWrite(SOLENOID_RELAY_PIN, HIGH);
  system_state.valve_state = 1;
  Serial.println("Solenoid valve OPENED");
  log_alert("VALVE_OPENED", "Solenoid valve opened");
}

void close_solenoid_valve() {
  digitalWrite(SOLENOID_RELAY_PIN, LOW);
  system_state.valve_state = 0;
  Serial.println("Solenoid valve CLOSED");
  log_alert("VALVE_CLOSED", "Solenoid valve closed");
}

void toggle_valve() {
  if (system_state.valve_state == 0) {
    open_solenoid_valve();
  } else {
    close_solenoid_valve();
  }
}

void set_manual_override(bool override) {
  manual_valve_override = override;
  if (override) {
    Serial.println("Manual override ENABLED");
  } else {
    Serial.println("Manual override DISABLED");
  }
}

// ============== WiFi CONNECTION ==============
void connect_wifi() {
  if (WiFi.status() == WL_CONNECTED) return;
  
  Serial.println("Connecting to WiFi...");
  WiFi.mode(WIFI_STA);
  WiFi.begin(SSID, PASSWORD);
  
  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 30) {
    delay(200);
    Serial.print(".");
    attempts++;
  }
  
  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\nWiFi connected!");
    Serial.print("IP address: ");
    Serial.println(WiFi.localIP());
    system_state.system_online = 1;
  } else {
    Serial.println("\nFailed to connect to WiFi");
    system_state.system_online = 0;
  }
}

// ============== SUPABASE DATA SENDING ==============
void send_data_to_supabase() {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi not connected, skipping data send");
    return;
  }
  
  HTTPClient http;
  wifiClient.setInsecure();
  
  // Create JSON payload
  StaticJsonDocument<512> doc;
  
  DateTime now = rtc.now();
  
  char timestamp[25];
  sprintf(timestamp, "%04d-%02d-%02d %02d:%02d:%02d",
          now.year(), now.month(), now.day(),
          now.hour(), now.minute(), now.second());
  
  doc["timestamp"] = timestamp;
  doc["flow_rate_1"] = round(system_state.current_flow_rate_1 * 100.0) / 100.0;
  doc["flow_rate_2"] = round(system_state.current_flow_rate_2 * 100.0) / 100.0;
  doc["percentage_loss"] = round(system_state.percentage_loss * 100.0) / 100.0;
  doc["water_level"] = round(system_state.water_level_cm * 100.0) / 100.0;
  doc["valve_state"] = system_state.valve_state;
  doc["leak_status"] = system_state.leak_status;
  doc["anomaly_status"] = system_state.anomaly_status;
  doc["system_online"] = system_state.system_online;
  doc["daily_total_liters"] = system_state.daily_total_ml / 1000.0;
  
  String json_payload;
  serializeJson(doc, json_payload);
  
  // Create Supabase URL with authentication
  String url = String(SUPABASE_URL) + "/rest/v1/" + SUPABASE_TABLE;
  
  http.begin(wifiClient, url);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("apikey", SUPABASE_KEY);
  http.addHeader("Authorization", "Bearer " + String(SUPABASE_KEY));
  
  int httpCode = http.POST(json_payload);
  
  if (httpCode > 0) {
    Serial.print("Data sent. HTTP Code: ");
    Serial.println(httpCode);
  } else {
    Serial.print("HTTP POST failed: ");
    Serial.println(http.errorToString(httpCode));
  }
  
  http.end();
}

void log_alert(String alert_type, String message) {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi not connected, alert not logged to server");
    return;
  }
  
  HTTPClient http;
  wifiClient.setInsecure();
  
  StaticJsonDocument<256> doc;
  
  DateTime now = rtc.now();
  
  char timestamp[25];
  sprintf(timestamp, "%04d-%02d-%02d %02d:%02d:%02d",
          now.year(), now.month(), now.day(),
          now.hour(), now.minute(), now.second());
  
  doc["timestamp"] = timestamp;
  doc["alert_type"] = alert_type;
  doc["message"] = message;
  doc["severity"] = (alert_type == "CRITICAL_LEAK") ? "high" : "medium";
  
  String json_payload;
  serializeJson(doc, json_payload);
  
  String url = String(SUPABASE_URL) + "/rest/v1/" + ALERT_TABLE;
  
  http.begin(wifiClient, url);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("apikey", SUPABASE_KEY);
  http.addHeader("Authorization", "Bearer " + String(SUPABASE_KEY));
  
  int httpCode = http.POST(json_payload);
  
  if (httpCode > 0) {
    Serial.print("Alert logged. HTTP Code: ");
    Serial.println(httpCode);
  }
  
  http.end();
}

// ============== SERIAL COMMAND HANDLER ==============
void handleSerialCommand() {
  if (Serial.available()) {
    String command = Serial.readStringUntil('\n');
    command.trim();
    
    if (command == "VALVE_OPEN") {
      open_solenoid_valve();
    } else if (command == "VALVE_CLOSE") {
      close_solenoid_valve();
    } else if (command == "VALVE_TOGGLE") {
      toggle_valve();
    } else if (command == "STATUS") {
      print_status();
    } else if (command == "OVERRIDE_ON") {
      set_manual_override(true);
    } else if (command == "OVERRIDE_OFF") {
      set_manual_override(false);
    }
  }
}

void print_status() {
  Serial.println("\n========== SYSTEM STATUS ==========");
  Serial.print("Flow Rate 1: ");
  Serial.print(system_state.current_flow_rate_1, 2);
  Serial.println(" L/min");
  Serial.print("Flow Rate 2: ");
  Serial.print(system_state.current_flow_rate_2, 2);
  Serial.println(" L/min");
  Serial.print("Water Level: ");
  Serial.print(system_state.water_level_cm, 1);
  Serial.println(" cm");
  Serial.print("Loss %: ");
  Serial.print(system_state.percentage_loss, 1);
  Serial.println("%");
  Serial.print("Leak Status: ");
  Serial.println(system_state.leak_status);
  Serial.print("Anomaly: ");
  Serial.println(system_state.anomaly_status);
  Serial.print("Valve State: ");
  Serial.println(system_state.valve_state ? "OPEN" : "CLOSED");
  Serial.print("Daily Total: ");
  Serial.print(system_state.daily_total_ml / 1000.0, 2);
  Serial.println(" L");
  Serial.println("==================================\n");
}
