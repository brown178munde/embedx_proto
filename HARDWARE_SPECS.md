# Hardware Specifications & Calibration Guide

## Sensor Specifications

### YF-S201 Flow Sensor

**Electrical Specifications:**
- Supply voltage: DC 4.5V~24V (typical 5V)
- Output signal: Digital pulse (TTL compatible)
- Pulse frequency: 7.5 pulses per liter (typical)
- Frequency range: 10-1000 Hz
- Output: 0-10kHz

**Physical Specifications:**
- Connection: 1/2" BSP or 3/4" NPT (check your variant)
- Operating temperature: -20°C to +60°C
- Fluid temperature: -30°C to +80°C (with seals)
- Maximum flow rate: 100 L/hour (1.67 L/min)

**Accuracy:**
- ±3% for flow rates 1-20 L/min
- ±5% for flow rates <1L/min

**Wiring (3-pin):**
```
Red (VCC)    → 5V
Black (GND)  → GND
Yellow (SIG) → GPIO 19 (Flow Sensor 1) or GPIO 22 (Flow Sensor 2)
              (Both support hardware interrupts for accurate pulse counting)
```

**Calibration Formula:**
```
Flow Rate (L/min) = Frequency (Hz) / 7.5
Example: 75 Hz = 10 L/min

Note: Frequency is measured in 1-second windows
      Each pulse = 1/7.5 liters per minute
      Direct calculation: pulses_per_second / 7.5 = L/min
```

**Testing:**
- No flow = 0 Hz
- Hold at faucet: ~75-150 Hz (10-20 L/min)
- Blocked outlet: <10 Hz (sensor protection)

---

### DS3231 RTC Module

**Specifications:**
- Accuracy: ±2 minutes per year
- I2C Address: 0x68 (default)
- Operating voltage: 2.3V~5.5V (typical 3.3V or 5V)
- Temperature sensor: Built-in (-40°C to +85°C)
- Battery: CR2032 (3.3V, ~5 years)

**Wiring:**
```
SDA → ESP32 GPIO 21 (I2C SDA)
SCL → ESP32 GPIO 13 (I2C SCL)
VCC → 5V
GND → GND
```

**I2C Communication:**
```cpp
#include <Wire.h>
#include <RTClib.h>

RTC_DS3231 rtc;
if (!rtc.begin()) {
  Serial.println("RTC not found");
}

DateTime now = rtc.now();
Serial.println(now.year());    // 2026
Serial.println(now.month());   // 1-12
Serial.println(now.day());     // 1-31
Serial.println(now.hour());    // 0-23
Serial.println(now.minute());  // 0-59
Serial.println(now.second());  // 0-59
```

**Setting Time (do once):**
```cpp
rtc.adjust(DateTime(F(__DATE__), F(__TIME__)));
// Or manually:
rtc.adjust(DateTime(2026, 2, 17, 14, 30, 45));
```

---

### Water Level Sensor (Capacitive Type)

**Typical Specifications:**
- Type: Capacitive height sensor
- Measuring range: 0-100 cm
- Output: Analog voltage (0-3.3V or 0-5V)
- Resolution: 0.1 cm
- Accuracy: ±1 cm
- Hysteresis: <0.5 cm
- Supply voltage: 5V

**Wiring:**
```
VCC (Red)    → 5V
GND (Black)  → GND
OUT (Green)  → ESP32 GPIO 33 (ADC)
```

**ADC Reading:**
```cpp
#define WATER_LEVEL_PIN 33

void setup() {
  analogSetAttenuation(ADC_11db);  // 0-3.3V range
  analogSetWidth(12);              // 12-bit resolution (0-4095)
}

void loop() {
  int adc_value = analogRead(WATER_LEVEL_PIN);
  // adc_value: 0-4095 (corresponding to 0-3.3V)
  
  float voltage = (adc_value / 4095.0) * 3.3;
  float distance = (voltage / 3.3) * 100; // 0-100cm
  
  Serial.print("Distance: ");
  Serial.print(distance);
  Serial.println(" cm");
}
```

**Calibration Steps:**

1. **Find ADC value when sensor is in air:**
   ```cpp
   Serial.println(analogRead(WATER_LEVEL_PIN));
   // Note this value as WATER_LEVEL_IN_AIR (typically 4095)
   ```

2. **Find ADC value when sensor is fully submerged:**
   ```cpp
   Serial.println(analogRead(WATER_LEVEL_PIN));
   // Note this value as WATER_LEVEL_IN_WATER (typically 1000)
   ```

3. **Update code:**
   ```cpp
   const int WATER_LEVEL_IN_AIR = 4095;    // Your measured value
   const int WATER_LEVEL_IN_WATER = 1000;  // Your measured value
   ```

4. **Verify mapping:**
   ```cpp
   int adc_val = analogRead(WATER_LEVEL_PIN);
   float level_cm = map(adc_val, WATER_LEVEL_IN_AIR, WATER_LEVEL_IN_WATER, 0, 100);
   ```

---

## Relay Module Specifications

**2-Channel Relay (5V):**

**Electrical Ratings:**
- Relay voltage: 5V DC
- Contact current: 10A @ 250V AC or 30V DC
- Contact resistance: <0.1Ω
- Response time: <5ms

**Wiring Configuration:**

```
Relay COM  →  +12V (solenoid power)
Relay NO   →  Solenoid positive lead
GND        →  Solenoid negative lead

ESP32 GPIO 32 → IN1 (Solenoid control)
ESP32 GPIO 31 → IN2 (Pump control)
ESP32 GND     → Relay GND
Relay VCC     → 5V
```

**Control Code:**
```cpp
#define SOLENOID_PIN 32
#define PUMP_PIN 31

void setup() {
  pinMode(SOLENOID_PIN, OUTPUT);
  pinMode(PUMP_PIN, OUTPUT);
  digitalWrite(SOLENOID_PIN, LOW);  // Initial: OFF
  digitalWrite(PUMP_PIN, LOW);      // Initial: OFF
}

void loop() {
  // Open solenoid
  digitalWrite(SOLENOID_PIN, HIGH);
  delay(1000);
  
  // Close solenoid
  digitalWrite(SOLENOID_PIN, LOW);
  delay(1000);
}
```

---

## Solenoid Valve Specifications

**Standard 2-Way Solenoid Valve:**

**Electrical:**
- Solenoid voltage: 12V DC (typical)
- Power consumption: ~3-5W (energized)
- Coil resistance: ~180-250Ω
- Response time: <100ms

**Hydraulic:**
- Nominal diameter: 1/2" or 3/4"
- Max inlet pressure: 10 bar (100 psi)
- Max flow rate: 40-60 L/min (depending on model)
- Fluid: Water, oils, compatible liquids
- Temperature range: -10°C to +60°C

**Wiring (2-wire solenoid):**
```
Red (positive)  → Relay COM or +12V
Black (negative) → Relay NO or GND
```

**Control States:**
- **Energized (12V applied)**: Valve OPENS, water flows
- **De-energized (0V)**: Valve CLOSES, water stops (spring-return)

**Testing:**
- Apply 12V DC: You should hear a "click"
- Valve should open and water flows
- Remove power: Click again, water stops

---

## ESP32 Pinout for This Project

```
                    ESP32 PINOUT
┌─────────────────────────────────────┐
│ GND    VIN    GND    23    22    21 │
│ 32(TX) 13     12     35    19    18 │  
│ 14     27     26     25    33    32 │ ← SOLENOID (GPIO 32)
│ 04     02     15     RXD   TXD  5V │
│
│ Top Row (from left):
│ GND - Ground
│ VIN - 5V input
│ GPIO 22 - RTC SCL (I2C)
│ GPIO 21 - RTC SDA (I2C)
│
│ GPIO 32 - Solenoid Relay (OUT1)
│ GPIO 31 - Pump Relay (OUT2)     [on underside]
│ GPIO 34 - Flow Sensor 1
│ GPIO 35 - Flow Sensor 2
│ GPIO 33 - Water Level ADC
│
└─────────────────────────────────────┘
```

**Pin Restrictions:**
- GPIO 34, 35, 39, 36 → ADC only (input)
- GPIO 6, 7, 8, 9, 10, 11 → SPI Flash (avoid)
- GPIO 6-11 → Not available on dev boards

---

## Voltage Divider (if using 5V sensor on 3.3V input)

For water level sensor that outputs 0-5V but ESP32 ADC accepts max 3.3V:

```
        10kΩ
5V ─────╱╱╱↓─────┬──────→ GND
           ↑     │
          GND   20kΩ
                 │
                 ├─────→ ESP32 ADC (GPIO 33)
                 │
              GND·
```

**Calculation:**
- Input voltage: 5V
- Output voltage: 5V × 20kΩ/(10kΩ+20kΩ) = 5V × (2/3) = 3.33V ≈ 3.3V ✓

---

## Power Budget

**Typical Power Consumption:**

| Component | Voltage | Current | Power |
|-----------|---------|---------|-------|
| ESP32 (idle) | 3.3V | 50mA | 0.17W |
| ESP32 (WiFi active) | 3.3V | 150-200mA | 0.5-0.7W |
| Flow Sensor ×2 | 5V | 20mA each | 0.2W |
| Water Level Sensor | 5V | 50mA | 0.25W |
| RTC Module | 3.3V | 2mA | 0.006W |
| Relay Module | 5V | 80mA | 0.4W |
| **Total (WiFi + relay)** | - | ~350mA | ~1.5W |

**Solenoid (Energized):**
- 12V at 250mA = 3W (adds during operation)

**Recommended Power Supply:**
- 5V @ 2A USB power adapter (for development)
- 12V + 5V dual output supply (for production)

---

## Testing & Verification

### Quick Sensor Test

```cpp
void test_sensors() {
  // Test flow sensors
  Serial.print("Flow1 ADC: ");
  Serial.println(digitalRead(FLOW_SENSOR_1_PIN));
  
  Serial.print("Flow2 ADC: ");
  Serial.println(digitalRead(FLOW_SENSOR_2_PIN));
  
  // Test water level
  Serial.print("Water Level ADC: ");
  Serial.println(analogRead(WATER_LEVEL_PIN));
  
  // Test RTC
  DateTime now = rtc.now();
  Serial.print("RTC Time: ");
  Serial.println(now.hour());
  Serial.println(now.minute());
  
  // Test relays
  digitalWrite(SOLENOID_RELAY_PIN, HIGH);
  delay(100);
  digitalWrite(SOLENOID_RELAY_PIN, LOW);
  Serial.println("Relay test complete");
}

void setup() {
  Serial.begin(115200);
  // Initialize sensors
  test_sensors();
}
```

### Expected Output:

```
Flow1 ADC: 0 (waiting for flow)
Flow2 ADC: 0
Water Level ADC: 3200
RTC Time: 14
Relay test complete
```

---

## Component Sourcing

**Where to Buy:**
- **Flow Sensors**: Amazon, AliExpress, Banggood
- **RTC Module**: Electronics component retailers
- **Sensors**: eBay, local electronics stores
- **Relay Module**: Widely available, ~$5-10
- **ESP32**: Arduino, Adafruit, or online retailers (~$10-15)

**Budget Breakdown:**
- ESP32: $12-15
- Flow Sensors ×2: $20-30
- Water Level Sensor: $15-25
- RTC Module: $2-5
- Relay Module: $5-10
- Solenoid Valve: $20-40
- Power Supply: $10-20
- Tank & Tubing: $30-50
- **Total: $110-195**

---

## Troubleshooting Hardware Issues

### Issue: Flow sensors not pulsing

**Check:**
1. Voltage at sensor: Should be ~5V between VCC and GND
2. Water flow: Sensor needs water movement
3. Pulse wire: Check if HIGH/LOW with water flow
4. Interrupt pin: Verify correct GPIO and interrupt setup

**Solution:**
```cpp
// Test interrupt count
volatile int pulse_count = 0;
void pulse_isr() { pulse_count++; }

void setup() {
  attachInterrupt(digitalPinToInterrupt(34), pulse_isr, RISING);
}

void loop() {
  Serial.println(pulse_count);
  delay(1000);
}
```

### Issue: Water level reading stuck

**Check:**
1. Sensor power: 5V present?
2. ADC reading: 0-4095 range?
3. Calibration: Valid AIR/WATER values?

**Solution:**
```cpp
for(int i = 0; i < 10; i++) {
  Serial.println(analogRead(WATER_LEVEL_PIN));
  delay(100);
}
```

### Issue: RTC showing wrong time

**Solution:**
```cpp
// Set correct time (do once)
rtc.adjust(DateTime(F(__DATE__), F(__TIME__)));
```

### Issue: Relay not clicking

**Check:**
1. GPIO voltage: 3.3V HIGH, 0V LOW?
2. Relay VCC: 5V present?
3. IN pin continuity: Check PCB traces
4. LED indicator: Should light when relay ON

### Issue: Solenoid not opening

**Check:**
1. 12V at COM: Present?
2. Relay contacts: Moving?
3. Solenoid resistance: 180-250Ω (use multimeter)
4. Water pressure: >0.1 bar needed

---

**Version:** 1.0  
**Last Updated:** February 2026
