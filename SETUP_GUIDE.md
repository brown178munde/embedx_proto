# Water Leak Detection System - Complete Setup Guide

## System Overview

This is a real-time smart water monitoring system that:
- Detects water leaks using dual flow sensors
- Identifies water theft through consumption pattern analysis
- Controls solenoid valves automatically based on leak detection
- Displays live data on an interactive web dashboard
- Stores historical data in Supabase for analytics

---

## Hardware Components Required

### Main Controller
- **ESP32 Development Board** (with WiFi and Bluetooth)

### Water Monitoring Sensors
- **YF-S201 Flow Sensor** (×2) - Digital pulse output
  - Mounting: One near tank outlet (GPIO19), one near final tap (GPIO22)
  - Calibration: 7.5 Hz per L/minute (direct: pulses_per_sec / 7.5 = L/min)
  - Both pins support hardware interrupts for accurate pulse counting

- **Water Level Sensor** - Analog output
  - Type: Ultrasonic or capacitive depth sensor
  - Range: 0-100cm recommended

### Control Hardware
- **DS3231 RTC Module** - For timestamping and baseline learning
- **2-Channel Relay Module** 5V - For controlling solenoid valve and pump

### Actuators
- **Solenoid Valve** - Normally-OFF (10-12V DC, controlled via GPIO32 relay)
- **Power Supply** - 12V for solenoid valve, 5V for ESP32 & sensors

### Connections & Tubing
- Water tank (20L+ recommended)
- PVC/Silicone tubing (6-8mm internal diameter)
- Connectors and quick-disconnect fittings

---

## Hardware Wiring Diagram

```
FLOW SENSOR 1 (Tank Outlet)
  +5V ──────────┐
  GND ──────────┼─────────┐
  Pulse ────────┼─────────→ ESP32 GPIO 19 (Interrupt-capable)

FLOW SENSOR 2 (Output Tap)
  +5V ──────────┐
  GND ──────────┼─────────┐
  Pulse ────────┼─────────→ ESP32 GPIO 22 (Interrupt-capable)

WATER LEVEL SENSOR
  +5V ──────────────────────→ 3.3V (through voltage divider)
  GND ──────────────────────→ GND
  Analog Out ───────────────→ ESP32 GPIO 33 (ADC)

RTC MODULE (DS3231)
  SCL ───────────────────────→ ESP32 GPIO 13 (I2C SCL)
  SDA ───────────────────────→ ESP32 GPIO 21 (I2C SDA)
  +5V ──────────────────────→ 5V
  GND ──────────────────────→ GND

RELAY MODULE (Single Channel)
  IN (Solenoid) ─────────────→ ESP32 GPIO 32
  GND ─────────────────────→ GND
  VCC ─────────────────────→ 5V

SOLENOID VALVE
  Relay COM ─────────────────→ +12V
  Relay Normally Open ───────→ Solenoid +
  ────────────────────────────→ Solenoid -
  ────────────────────────────→ GND
```

---

## Software Setup

### 1. Arduino IDE Configuration

1. Install Arduino IDE from [arduino.cc](https://www.arduino.cc)
2. Add ESP32 board to Arduino IDE:
   - Go to File → Preferences
   - Add URL: `https://dl.espressif.com/dl/package_esp32_index.json`
   - Go to Tools → Board Manager
   - Search "esp32" and install the latest version

3. Select Board & Port:
   - Tools → Board → ESP32 Dev Module
   - Tools → Port → COM{X} (select the correct port)

### 2. Install Required Libraries

Open Arduino IDE → Sketch → Include Library → Manage Libraries. Search and install:

- **ArduinoJson** by Benoit Bleuze (Latest)
- **RTClib** by Adafruit (Latest)
- **ESP32 Core** by Espressif (should be installed with board)

### 3. ESP32 Code Upload

1. Open `ESP32_Code/water_monitoring.ino` in Arduino IDE
2. Configure your WiFi credentials (lines 15-16):
   ```cpp
   const char* SSID = "YOUR_SSID";
   const char* PASSWORD = "YOUR_PASSWORD";
   ```

3. Configure Supabase credentials (lines 18-21):
   ```cpp
   const char* SUPABASE_URL = "https://YOUR_PROJECT.supabase.co";
   const char* SUPABASE_KEY = "YOUR_ANON_KEY";
   const char* SUPABASE_TABLE = "water_readings";
   const char* ALERT_TABLE = "alerts";
   ```

4. Review sensor calibration (lines 25-29):
   ```cpp
   const float FLOW_SENSOR_CALIBRATION = 7.5;  // Hz per L/min (FIXED)
   const int WATER_LEVEL_IN_AIR = 4095;        // ADC max (3.3V)
   const int WATER_LEVEL_IN_WATER = 1000;      // ADC when submerged
   const float TANK_HEIGHT_CM = 100.0;         // Your tank height
   ```

5. Verify and upload:
   - Click Verify (✓) to compile
   - Click Upload (→) to upload to ESP32
   - Monitor Serial port at 115200 baud
   - Verify "WiFi connected" and "Supabase client initialized"

---

## Supabase Setup (Backend Database)

### Step 1: Create Supabase Account
1. Visit [supabase.com](https://supabase.com)
2. Sign up and create a new project
3. Note your Project URL and Anon Key

### Step 2: Create Required Tables

#### Table 1: `water_readings`
```sql
CREATE TABLE water_readings (
  id BIGSERIAL PRIMARY KEY,
  timestamp TIMESTAMP NOT NULL DEFAULT NOW(),
  flow_rate_1 FLOAT,
  flow_rate_2 FLOAT,
  percentage_loss FLOAT,
  water_level FLOAT,
  valve_state INT,
  leak_status VARCHAR(50),
  anomaly_status VARCHAR(50),
  system_online INT,
  daily_total_liters FLOAT
);

CREATE INDEX idx_timestamp ON water_readings(timestamp DESC);
```

#### Table 2: `alerts`
```sql
CREATE TABLE alerts (
  id BIGSERIAL PRIMARY KEY,
  timestamp TIMESTAMP NOT NULL DEFAULT NOW(),
  alert_type VARCHAR(100),
  message TEXT,
  severity VARCHAR(20)
);

CREATE INDEX idx_alert_timestamp ON alerts(timestamp DESC);
```

### Step 3: Configure RLS Policies

In Supabase Dashboard:
1. Go to Editor → water_readings
2. Click "RLS" and "Enable RLS"
3. Add policy to allow inserts:
   ```sql
   CREATE POLICY "Allow inserts" ON water_readings
   FOR INSERT WITH CHECK (true);
   ```
4. Add policy for selects:
   ```sql
   CREATE POLICY "Allow reads" ON water_readings
   FOR SELECT USING (true);
   ```
5. Repeat for `alerts` table

---

## Web Dashboard Deployment (Netlify)

### Step 1: Prepare Files
- The dashboard is in `Web_Dashboard/` folder
- All files ready for deployment

### Step 2: Deploy on Netlify
1. Visit [netlify.com](https://netlify.com)
2. Sign up with GitHub/Email
3. Click "New site from Git" or drag-and-drop the `Web_Dashboard` folder
4. Deploy

### Step 3: Configure Dashboard
1. Open your deployed dashboard
2. Go to Configuration section (scroll to bottom)
3. Enter:
   - **Supabase URL**: Your project URL
   - **Supabase API Key**: Your anon key
   - Click "Save Configuration"
4. Dashboard will start fetching live data

---

## System Calibration

### Flow Sensor Calibration

The YF-S201 sensors default to **7.5 pulses per liter**. To verify:

1. Collect water in a known volume container
2. Note the pulse count from Serial Monitor
3. Formula: `Pulses per Liter = Total Pulses / Volume (L)`
4. Update in code:
   ```cpp
   const float FLOW_SENSOR_CALIBRATION = 7.5; // Update this value
   ```

### Water Level Calibration

1. Fill the tank completely (sensor in water):
   - Check Serial output for ADC value
   - Set `WATER_LEVEL_IN_WATER` to this value

2. Remove sensor from water (sensor in air):
   - Check Serial output for ADC value
   - Set `WATER_LEVEL_IN_AIR` to this value

3. Measure actual tank height:
   - Update `TANK_HEIGHT_CM` to actual height

---

## Detection Logic Explained

### 1. Leak Detection (Volume-Based)

Every 60 seconds, the system:
1. Sums all pulses from both flow sensors
2. Converts to volume using calibration
3. Calculates percentage loss:
   ```
   Loss % = ((Volume1 - Volume2) / Volume1) × 100
   ```

**Classification:**
- **< 5%** → Normal (acceptable pipeline loss)
- **5-15%** → Warning (minor leak/theft suspected)
- **> 15%** → Critical (major leak/theft)

### 2. Anomaly Detection (Pattern-Based)

The system learns baseline usage patterns over 3 days:
1. Collects hourly usage data
2. Calculates average per hour
3. Flags usage > 1.5× baseline as anomaly

### 3. Automatic Valve Control

- **Critical Leak Detected** → Solenoid valve closes automatically
- **Manual Override** → Can be enabled via dashboard
- **Alert Triggered** → Notification sent to dashboard

---

## Dashboard Features

### Real-Time Monitoring
- **Tank Level**: Animated water tank graphic
- **Flow Rates**: Dual sensor readings in L/min
- **Loss Indicator**: Circular gauge showing percentage loss
- **System Status**: Online/Offline indicator

### Controls
- **Valve Control**: Open/Close buttons for manual override
- **Pump Control**: Optional toggle for pump motor
- **Manual Override**: Enable/disable automatic controls

### Analytics
- **Flow Rate Trend**: 1-hour historical graph
- **Volume Accumulation**: Stacked bar chart
- **Hourly Usage**: 24-hour pattern analysis
- **Loss Trend**: Percentage loss over time

### Daily Statistics
- **Total Consumption**: Daily water usage in liters
- **Estimated Loss**: Loss in liters
- **Monetary Loss**: Cost at $0.05 per liter (adjustable)

### Alerts & Logging
- **Alert History**: Last 10 alerts with timestamps
- **Severity Levels**: Normal, Warning, Critical
- **Full Log**: Accessible in browser DevTools

---

## Operation & Monitoring

### Serial Monitor Commands (Via Arduino IDE)

Open Serial Monitor (Ctrl+Shift+M) at 115200 baud:

```
STATUS              → Print current system status
VALVE_OPEN          → Open solenoid valve
VALVE_CLOSE         → Close solenoid valve
VALVE_TOGGLE        → Toggle valve state
OVERRIDE_ON         → Enable manual override
OVERRIDE_OFF        → Disable manual override
```

### Typical Operating Sequence

1. **Power On**: System initializes, connects to WiFi
2. **Baseline Learning**: First 3 days collect usage patterns
3. **Active Monitoring**: After 3 days, anomaly detection activates
4. **Real-Time Response**: Critical leaks trigger automatic valve closure
5. **Data Upload**: Every 10 seconds sends data to Supabase
6. **Dashboard Display**: Updates every 5 seconds

---

## Troubleshooting

### Problem: ESP32 Not Connecting to WiFi
**Solution:**
- Verify SSID and password are correct (case-sensitive)
- Check if 2.4GHz band is available (ESP32 doesn't support 5GHz)
- Restart ESP32

### Problem: Flow Sensors Not Reading
**Solution:**
- Check pulse wire connections (should go to GPIO 34/35)
- Verify sensor has power and ground
- Check if water is flowing through sensors
- Verify pullup resistors (typically 10kΩ needed)

### Problem: Water Level Sensor Reading Wrong
**Solution:**
- Recalibrate using calibration section above
- Check voltage divider if using 5V sensor on 3.3V input
- Verify ADC pin is not damaged

### Problem: Dashboard Not Updating
**Solution:**
- Check Supabase credentials in configuration
- Verify RLS policies allow read/write
- Check browser console for errors (F12)
- Ensure ESP32 is sending data (check Serial Monitor)

### Problem: Valve Not Responding
**Solution:**
- Check relay module connections
- Verify relay JD-VCC is not connected (for separate power)
- Test relay manually with known 12V source
- Check solenoid valve voltage requirements

---

## Advanced Configuration

### Adjust Detection Thresholds
Edit in ESP32 code:
```cpp
const float NORMAL_LOSS_THRESHOLD = 5.0;       // Normal loss %
const float WARNING_LOSS_THRESHOLD = 15.0;     // Warning loss %
const float ANOMALY_THRESHOLD = 1.5;           // Ratio to baseline
const unsigned long TIME_WINDOW_MS = 60000;    // 60 second window
```

### Change Data Upload Interval
Edit in ESP32 code:
```cpp
// Currently uploads every 10 seconds
if (current_time - system_state.last_upload_time >= 10000) {
    send_data_to_supabase();
    system_state.last_upload_time = current_time;
}
```

### Customize Cost Calculation
Edit in Dashboard (`script.js`):
```javascript
CONFIG.costPerLiter = 0.05;  // Change to your per-liter cost
```

---

## Security Considerations

1. **Supabase API Key**: Keep private, use environment variables in production
2. **WiFi Password**: Change default, use WPA3 if available
3. **RTC Battery**: Replace DS3231 battery every 5+ years
4. **Data Privacy**: Supabase stores sensitive usage data; consider on-premise solution

---

## Maintenance

### Monthly
- Check all water connections for leaks
- Inspect sensor windows for debris/algae
- Verify all readings are accurate

### Quarterly
- Clean flow sensor internals (if removable)
- Backup Supabase data
- Review bills against system readings

### Yearly
- Replace filter in water line (if present)
- Recalibrate sensors if drift detected
- Update firmware and libraries

---

## Project Structure

```
Water_Leak_Detection/
├── ESP32_Code/
│   └── water_monitoring.ino        # Main ESP32 firmware
├── Web_Dashboard/
│   ├── index.html                  # Dashboard UI
│   └── assets/
│       ├── style.css               # Dashboard styling
│       └── script.js               # Dashboard logic
├── docs/
│   ├── SETUP_GUIDE.md              # This file
│   ├── API_REFERENCE.md            # API endpoints
│   └── HARDWARE_SPECS.md           # Component details
└── README.md                        # Quick start guide
```

---

## Support & Documentation

- **API Reference**: See `API_REFERENCE.md`
- **Hardware Specs**: See `HARDWARE_SPECS.md`
- **Code Comments**: Check inline comments in `.ino` and `.js` files
- **Supabase Docs**: [docs.supabase.com](https://docs.supabase.com)
- **ESP32 Reference**: [esp32.com](https://www.esp32.com)

---

## License & Attribution

This project is provided as-is for educational and commercial use. Attribution appreciated but not required.

---

**Last Updated**: February 2026
**Version**: 1.0.0
**Status**: Production Ready
