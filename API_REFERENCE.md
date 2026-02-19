# Water Leak Detection System - API Reference

## Database Schema

### Table: `water_readings`

Stores real-time water monitoring data from ESP32.

#### Structure

```sql
CREATE TABLE water_readings (
  id BIGSERIAL PRIMARY KEY,
  created_at TIMESTAMP DEFAULT NOW(),
  timestamp VARCHAR(50) NOT NULL,
  flow_rate_1 FLOAT NOT NULL,
  flow_rate_2 FLOAT NOT NULL,
  percentage_loss FLOAT NOT NULL,
  water_level FLOAT NOT NULL,
  valve_state INT DEFAULT 0,
  leak_status VARCHAR(50),
  anomaly_status VARCHAR(50),
  system_online INT DEFAULT 0,
  daily_total_liters FLOAT DEFAULT 0
);

CREATE INDEX idx_timestamp ON water_readings(timestamp DESC);
CREATE INDEX idx_leak_status ON water_readings(leak_status);
```

#### Field Descriptions

| Field | Type | Unit | Range | Description |
|-------|------|------|-------|-------------|
| `id` | BIGSERIAL | - | Auto | Primary key, auto-increment |
| `timestamp` | VARCHAR | - | - | ISO 8601 format: "YYYY-MM-DD HH:MM:SS" |
| `flow_rate_1` | FLOAT | L/min | 0-100 | Flow at tank outlet (Sensor 1) |
| `flow_rate_2` | FLOAT | L/min | 0-100 | Flow at output tap (Sensor 2) |
| `percentage_loss` | FLOAT | % | 0-100 | Calculated loss: ((V1-V2)/V1)×100 |
| `water_level` | FLOAT | cm | 0-100 | Tank depth from bottom |
| `valve_state` | INT | - | 0-1 | 0=CLOSED, 1=OPEN |
| `leak_status` | VARCHAR | - | - | "Normal", "Warning", or "Critical" |
| `anomaly_status` | VARCHAR | - | - | "Learning", "Normal", or "Anomaly Detected" |
| `system_online` | INT | - | 0-1 | 0=Offline, 1=Online |
| `daily_total_liters` | FLOAT | L | 0-999 | Cumulative daily consumption |

#### Example Record

```json
{
  "id": 42,
  "timestamp": "2026-02-18 14:30:45",
  "flow_rate_1": 2.5,
  "flow_rate_2": 2.3,
  "percentage_loss": 8.0,
  "water_level": 75.3,
  "valve_state": 1,
  "leak_status": "Warning",
  "anomaly_status": "Normal",
  "system_online": 1,
  "daily_total_liters": 125.4
}
```

#### Sample Queries

**Get latest reading:**
```sql
SELECT * FROM water_readings 
ORDER BY timestamp DESC 
LIMIT 1;
```

**Get last 60 readings (1 hour at 1-second intervals):**
```sql
SELECT * FROM water_readings 
ORDER BY timestamp DESC 
LIMIT 60;
```

**Get critical leaks:**
```sql
SELECT * FROM water_readings 
WHERE leak_status = 'Critical' 
ORDER BY timestamp DESC;
```

**Get today's total consumption:**
```sql
SELECT SUM(flow_rate_1 * 0.0167) as total_liters
FROM water_readings
WHERE DATE(timestamp) = CURRENT_DATE;
```

**Get hourly averages:**
```sql
SELECT 
  DATE_TRUNC('hour', timestamp) as hour,
  AVG(flow_rate_1) as avg_flow_1,
  AVG(percentage_loss) as avg_loss
FROM water_readings
WHERE timestamp > NOW() - INTERVAL '24 hours'
GROUP BY DATE_TRUNC('hour', timestamp)
ORDER BY hour DESC;
```

---

### Table: `alerts`

Stores system alerts and anomalies.

#### Structure

```sql
CREATE TABLE alerts (
  id BIGSERIAL PRIMARY KEY,
  created_at TIMESTAMP DEFAULT NOW(),
  timestamp VARCHAR(50) NOT NULL,
  alert_type VARCHAR(100) NOT NULL,
  message TEXT,
  severity VARCHAR(20),
  acknowledged INT DEFAULT 0
);

CREATE INDEX idx_alert_timestamp ON alerts(timestamp DESC);
CREATE INDEX idx_alert_type ON alerts(alert_type);
CREATE INDEX idx_severity ON alerts(severity);
```

#### Field Descriptions

| Field | Type | Description |
|-------|------|-------------|
| `id` | BIGSERIAL | Primary key |
| `timestamp` | VARCHAR | ISO 8601 format |
| `alert_type` | VARCHAR | Type of alert (see types below) |
| `message` | TEXT | Descriptive message |
| `severity` | VARCHAR | "low", "medium", or "high" |
| `acknowledged` | INT | 0=unread, 1=acknowledged |

#### Alert Types

| Type | Severity | Description | Action |
|------|----------|-------------|--------|
| `CRITICAL_LEAK` | high | Loss > 15% | Automatic valve closure |
| `WARNING_LEAK` | medium | Loss 5-15% | User notification |
| `USAGE_ANOMALY` | medium | Usage > 1.5× baseline | User notification |
| `VALVE_OPENED` | low | Valve state changed | Informational |
| `VALVE_CLOSED` | low | Valve state changed | Informational |
| `SYSTEM_OFFLINE` | high | ESP32 disconnected | Recovery attempt |
| `SENSOR_ERROR` | high | Sensor malfunction | Diagnostic needed |
| `BASELINE_COMPLETE` | low | Learning finished | Detection enabled |

#### Example Alert

```json
{
  "id": 12,
  "timestamp": "2026-02-17 14:thirty:00",
  "alert_type": "CRITICAL_LEAK",
  "message": "Critical leak detected! Valve closed automatically.",
  "severity": "high",
  "acknowledged": 0
}
```

#### Sample Queries

**Get unacknowledged alerts:**
```sql
SELECT * FROM alerts 
WHERE acknowledged = 0 
ORDER BY timestamp DESC;
```

**Get alerts from last 24 hours:**
```sql
SELECT * FROM alerts 
WHERE timestamp > NOW() - INTERVAL '24 hours'
ORDER BY timestamp DESC;
```

**Count alerts by type:**
```sql
SELECT 
  alert_type, 
  COUNT(*) as count
FROM alerts
WHERE timestamp > NOW() - INTERVAL '7 days'
GROUP BY alert_type
ORDER BY count DESC;
```

**Get high-severity alerts:**
```sql
SELECT * FROM alerts 
WHERE severity = 'high' 
ORDER BY timestamp DESC 
LIMIT 20;
```

---

## REST API Endpoints

### Authentication

All requests require Supabase API key in header:
```
Authorization: Bearer YOUR_ANON_KEY
apikey: YOUR_ANON_KEY
Content-Type: application/json
```

### Endpoints

#### 1. Get Latest Reading
```
GET /rest/v1/water_readings?order=timestamp.desc&limit=1
```

**Response:**
```json
[
  {
    "id": 42,
    "timestamp": "2026-02-17 14:thirty:45",
    "flow_rate_1": 2.5,
    "flow_rate_2": 2.3,
    ...
  }
]
```

#### 2. Get Last N Readings
```
GET /rest/v1/water_readings?order=timestamp.desc&limit=60
```

#### 3. Insert New Reading
```
POST /rest/v1/water_readings
Content-Type: application/json

{
  "timestamp": "2026-02-17 14:thirty:45",
  "flow_rate_1": 2.5,
  "flow_rate_2": 2.3,
  "percentage_loss": 8.0,
  "water_level": 75.3,
  "valve_state": 1,
  "leak_status": "Warning",
  "anomaly_status": "Normal",
  "system_online": 1,
  "daily_total_liters": 125.4
}
```

**Response:**
```json
[
  {
    "id": 43,
    "timestamp": "2026-02-17 14:thirty:45",
    ...
  }
]
```

#### 4. Get Alerts
```
GET /rest/v1/alerts?order=timestamp.desc&limit=10
```

#### 5. Insert Alert
```
POST /rest/v1/alerts
Content-Type: application/json

{
  "timestamp": "2026-02-17 14:thirty:00",
  "alert_type": "CRITICAL_LEAK",
  "message": "Critical leak detected!",
  "severity": "high"
}
```

#### 6. Filter by Time Range
```
GET /rest/v1/water_readings?timestamp=gte.2026-02-17T10:00:00&timestamp=lte.2026-02-17T14:00:00
```

#### 7. Get Today's Total
```
GET /rest/v1/water_readings?select=flow_rate_1&timestamp=gte.2026-02-17T00:00:00
```

---

## WebSocket Real-Time Subscriptions

Supabase provides real-time updates via WebSocket.

### JavaScript Example

```javascript
const subscription = supabaseClient
  .from('water_readings')
  .on('*', payload => {
    console.log('New reading:', payload.new);
  })
  .subscribe();

// Unsubscribe
subscription.unsubscribe();
```

### Real-Time Events

```javascript
// INSERT event
.on('INSERT', payload => {
  console.log('New record:', payload.new);
})

// UPDATE event
.on('UPDATE', payload => {
  console.log('Record updated:', payload.new);
})

// DELETE event
.on('DELETE', payload => {
  console.log('Record deleted:', payload.old);
})

// All events
.on('*', payload => {
  console.log('Change received!', payload);
})
```

---

## ESP32 to Supabase Integration

### ESP32 Data Format

The ESP32 sends JSON in this format:

```json
{
  "timestamp": "2026-02-17 14:thirty:45",
  "flow_rate_1": 2.5,
  "flow_rate_2": 2.3,
  "percentage_loss": 8.0,
  "water_level": 75.3,
  "valve_state": 1,
  "leak_status": "Warning",
  "anomaly_status": "Normal",
  "system_online": 1,
  "daily_total_liters": 125.4
}
```

### Upload Frequency

- **Data Points**: Every 10 seconds
- **Bytes per Request**: ~300 bytes
- **Monthly Data**: ~2.8 MB
- **Storage Cost**: Negligible on Supabase free tier

### Code Reference (ESP32)

```cpp
void send_data_to_supabase() {
  HTTPClient http;
  StaticJsonDocument<512> doc;
  
  DateTime now = rtc.now();
  char timestamp[25];
  sprintf(timestamp, "%04d-%02d-%02d %02d:%02d:%02d",
          now.year(), now.month(), now.day(),
          now.hour(), now.minute(), now.second());
  
  doc["timestamp"] = timestamp;
  doc["flow_rate_1"] = system_state.current_flow_rate_1;
  doc["flow_rate_2"] = system_state.current_flow_rate_2;
  // ... more fields
  
  String json_payload;
  serializeJson(doc, json_payload);
  
  String url = String(SUPABASE_URL) + "/rest/v1/water_readings";
  http.begin(url);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("apikey", SUPABASE_KEY);
  http.POST(json_payload);
  http.end();
}
```

---

## Dashboard API Calls

### JavaScript API Integration

```javascript
// Initialize Supabase
const supabaseClient = window.supabase.createClient(url, key);

// Fetch readings
const { data, error } = await supabaseClient
  .from('water_readings')
  .select('*')
  .order('timestamp', { ascending: false })
  .limit(60);

// Fetch alerts
const { data: alerts, error: alertError } = await supabaseClient
  .from('alerts')
  .select('*')
  .order('timestamp', { ascending: false })
  .limit(10);

// Insert alert
const { data: newAlert, error: insertError } = await supabaseClient
  .from('alerts')
  .insert([{
    timestamp: new Date().toISOString(),
    alert_type: 'CRITICAL_LEAK',
    message: 'Critical leak detected!',
    severity: 'high'
  }]);
```

---

## Performance & Limits

### Supabase Free Tier

- **Reads**: Unlimited
- **Writes**: Unlimited
- **Storage**: 500 MB
- **Bandwidth**: 2 GB/month
- **Database Size**: 500 MB

### Data Retention

- **Readings**: 30 days recommended (older can be archived)
- **Alerts**: 90 days recommended
- **Baseline**: Stored in ESP32 EEPROM (persistent)

### Query Performance

| Query | Time | Records |
|-------|------|---------|
| Latest reading | <50ms | 1 |
| Last hour data | <100ms | 360 |
| Last 24h data | <200ms | 8640 |
| Month data | <500ms | 259200 |

---

## Row Level Security (RLS)

### Policies for Development

```sql
-- Allow all reads
CREATE POLICY "Allow reads" ON water_readings
FOR SELECT USING (true);

-- Allow all inserts (ESP32)
CREATE POLICY "Allow inserts" ON water_readings
FOR INSERT WITH CHECK (true);

-- Allow updates only from app
CREATE POLICY "Allow updates" ON water_readings
FOR UPDATE USING (true) WITH CHECK (true);
```

### Production Policies

```sql
-- Restrict to authenticated users
CREATE POLICY "User reads own data" ON water_readings
FOR SELECT USING (auth.uid() = user_id);

-- Admin only writes
CREATE POLICY "Admin inserts" ON water_readings
FOR INSERT WITH CHECK (auth.role() = 'admin');
```

---

## Error Codes

### HTTP Errors

| Code | Meaning | Solution |
|------|---------|----------|
| 400 | Bad Request | Check JSON format |
| 401 | Unauthorized | Verify API key |
| 403 | Forbidden | Check RLS policies |
| 404 | Not Found | Table doesn't exist |
| 409 | Conflict | Duplicate record |
| 500 | Server Error | Supabase is down |

### Common Issues

**"Unauthorized" error:**
- Check API key is correct
- Verify key is "anon" key, not "service_role"
- Check RLS policies

**"No rows returned":**
- Table might be empty
- Check query filters
- Verify timestamp format

**"Connection timeout":**
- Check internet connection
- Verify Supabase URL is correct
- Check ESP32 WiFi connectivity

---

## Data Export & Backup

### Export via REST API

```bash
# Get all readings as JSON
curl -H "apikey: YOUR_ANON_KEY" \
  "https://YOUR_PROJECT.supabase.co/rest/v1/water_readings" \
  > readings_backup.json

# Export to CSV
curl -H "apikey: YOUR_ANON_KEY" \
  -H "Accept: text/csv" \
  "https://YOUR_PROJECT.supabase.co/rest/v1/water_readings" \
  > readings_backup.csv
```

### Backup Script (PostgreSQL)

```bash
pg_dump -h api.supabase.co \
  -U postgres \
  -d postgres \
  -t water_readings \
  -t alerts \
  > water_monitoring_backup.sql
```

---

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | Feb 2026 | Initial release |

---

## Support

For API issues:
- Check [Supabase Docs](https://docs.supabase.com)
- Review RLS policies
- Check browser DevTools -> Network tab
- Verify API key format

---

**API Reference v1.0**  
**Last Updated:** February 2026
