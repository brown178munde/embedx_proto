# Quick Start Checklist

Welcome to the Water Leak Detection System! Follow this checklist to get started.

## 📋 Pre-Installation (15 minutes)

- [ ] Read [README.md](README.md) for system overview
- [ ] Gather all [hardware components](HARDWARE_SPECS.md)
- [ ] Create [Supabase account](https://supabase.com)
- [ ] Download & install [Arduino IDE](https://www.arduino.cc)

## 🔧 Hardware Setup (30 minutes)

- [ ] Wire ESP32 to sensors per [HARDWARE_SPECS.md](HARDWARE_SPECS.md)
- [ ] Connect to PC via USB
- [ ] Test each sensor independently
- [ ] Calibrate flow sensors (see [HARDWARE_SPECS.md](HARDWARE_SPECS.md))
- [ ] Calibrate water level sensor

## 💻 ESP32 Firmware (15 minutes)

- [ ] Install Arduino libraries:
  - ArduinoJson (v6.18+)
  - RTClib (Adafruit)
  - ESP32 Board (v2.0+)
  
- [ ] Edit `water_monitoring.ino`:
  ```cpp
  const char* SSID = "YOUR_WIFI";
  const char* PASSWORD = "YOUR_PASSWORD";
  const char* SUPABASE_URL = "https://YOUR_PROJECT.supabase.co";
  const char* SUPABASE_KEY = "YOUR_ANON_KEY";
  ```

- [ ] Upload to ESP32
- [ ] Check Serial Monitor (115200 baud)
- [ ] Verify WiFi connection success message
- [ ] Verify data uploading to Supabase
- [ ] Open dashboard and see live data

## ☁️ Supabase Setup (10 minutes)

- [ ] Create Supabase project
- [ ] Copy Project URL & API Key
- [ ] Create `water_readings` table (SQL template in [API_REFERENCE.md](API_REFERENCE.md))
- [ ] Create `alerts` table (SQL template in [API_REFERENCE.md](API_REFERENCE.md))
- [ ] Enable RLS on both tables
- [ ] Create RLS policies (see [API_REFERENCE.md](API_REFERENCE.md))

## 🌐 Web Dashboard (10 minutes)

- [ ] Open `Web_Dashboard/index.html` in browser
- [ ] Go to Configuration section (bottom)
- [ ] Enter Supabase URL & API Key
- [ ] Click "Save Configuration"
- [ ] Watch data start updating on dashboard

## ✅ Verification (5 minutes)

- [ ] **ESP32 Status**: Check "Online" badge in dashboard
- [ ] **Flow Data**: Should show real-time values
- [ ] **Tank Level**: Should update smoothly
- [ ] **Alerts**: Dashboard shows any alerts
- [ ] **Charts**: Graphs populate with data points

## 🎯 First Run (Next 24 hours)

Day 1-3: **Baseline Learning Phase**
- System collects usage patterns
- No anomaly detection yet
- All readings sent to Supabase

Day 4+: **Active Monitoring**
- Anomaly detection enabled
- Pattern-based alerts activate
- Full functionality available

## 📊 Testing Tips

### Test Leak Detection:
1. Open valve (water flows)
2. Slowly reduce outlet flow (simulate leak)
3. Watch Flow 1 > Flow 2 in dashboard
4. Percentage loss should increase
5. When >15% detected, valve auto-closes in real-time
6. Check alert logged in Supabase

### Test Baseline Learning:
1. Let system run for 3+ days
2. Monitor daily at same time
3. Should see "Learning" → "Normal" in status

### Test Dashboard Updates:
1. Turn water on/off
2. Should see changes within 5 seconds
3. Flow rates should update in real-time

## 🔌 Daily Operation

### Turn On System:
1. Power on 12V/5V supply
2. ESP32 boots and connects to WiFi
3. Dashboard auto-refreshes with latest data
4. Solenoid valve ready to control

### Turn Off System:
1. Close solenoid valve first
2. Turn off water pump
3. Shut down 12V/5V supply
4. Dashboard shows "Offline" after 30s

## 📞 Common Issues

### Dashboard Not Updating?
→ Check Supabase credentials (Configuration section)

### ESP32 Won't Connect?
→ Check WiFi SSID/password, verify 2.4GHz

### Sensors Not Reading?
→ Check wiring, verify power at each sensor

### Valve Not Responding?
→ Test relay manually, check 12V supply

→ **Full troubleshooting guide in [SETUP_GUIDE.md](SETUP_GUIDE.md)**

## 📚 Documentation Map

| Document | Purpose | Time |
|----------|---------|------|
| [README.md](README.md) | Project overview & features | 5 min |
| [SETUP_GUIDE.md](SETUP_GUIDE.md) | Complete setup instructions | 20 min |
| [API_REFERENCE.md](API_REFERENCE.md) | Database & API details | 10 min |
| [HARDWARE_SPECS.md](HARDWARE_SPECS.md) | Component specs & calibration | 15 min |

## 🚀 Next Steps After Setup

1. **Monitor for 3 days** to let baseline initialize
2. **Review analytics** in dashboard charts
3. **Adjust thresholds** if needed (Configuration section)
4. **Test with actual leak** to verify response
5. **Export data** regularly for analysis

## 📝 Configuration File Locations

**ESP32 Code:**
```
Water_Leak_Detection/ESP32_Code/water_monitoring.ino
Lines 8-23: WiFi & Supabase config
Lines 25-29: Sensor calibration
Lines 31-35: Detection thresholds
```

**Dashboard Thresholds:**
```
Web_Dashboard/assets/script.js
Lines 1-6: CONFIG object with thresholds
Edit and save locally
```

## 💾 Backup Important Data

- [ ] Export Supabase data monthly (see API_REFERENCE.md)
- [ ] Keep hardware calibration notes
- [ ] Save WiFi & Supabase credentials securely

## ⚡ Performance Expectations

- **Data Update**: Every 10 seconds from ESP32
- **Dashboard Refresh**: Every 5 seconds
- **Alert Response**: <2 minutes for critical leaks
- **CPU Usage**: <5% on ESP32
- **Memory**: ~80KB on ESP32 SPIFFS

## 🔒 Security Reminders

- ⚠️ Change default WiFi password
- ⚠️ Keep Supabase API key private
- ⚠️ Don't share dashboard link without password protection
- ⚠️ Regularly check alert logs

## 🎓 Learning Resources

- [Supabase Docs](https://docs.supabase.com)
- [ESP32 Reference](https://www.esp32.com)
- [Arduino IDE Guide](https://www.arduino.cc/en/Guide)
- [YF-S201 Datasheet](search "YF-S201 flow sensor datasheet")

## 📞 Support

- **Setup Issues?** → See [SETUP_GUIDE.md](SETUP_GUIDE.md) Troubleshooting
- **Hardware Issues?** → See [HARDWARE_SPECS.md](HARDWARE_SPECS.md)
- **API Questions?** → See [API_REFERENCE.md](API_REFERENCE.md)
- **Code Issues?** → Check inline comments in `.ino` and `.js` files

## ✨ What's Included

✅ **900+ lines** of well-commented ESP32 C++ code  
✅ **Responsive dashboard** with 4 analytics charts  
✅ **Real-time updates** via Supabase WebSocket  
✅ **Automatic leak detection** with dual sensors  
✅ **Pattern-based anomaly** detection  
✅ **Complete documentation** (4 MD files)  
✅ **API reference** with database schema  
✅ **Hardware guide** with calibration steps  

## 🎯 Success Criteria

✓ ESP32 boots and connects to WiFi  
✓ Data appears in Supabase within 10 seconds  
✓ Dashboard shows current readings  
✓ Charts populate after 1 minute  
✓ Alerts trigger correctly  
✓ Manual controls work via dashboard  

---

## 📅 Timeline

- **Minutes 0-30**: Hardware assembly & testing
- **Minutes 30-45**: ESP32 firmware upload
- **Minutes 45-55**: Supabase configuration
- **Minutes 55-65**: Dashboard deployment
- **Minutes 65-70**: First run verification
- **Hours 1-72**: Baseline learning phase
- **Day 4+**: Full system operational ✓

---

**Estimated Total Setup Time: 70 minutes**

**You're all set! Start monitoring your water usage today 💧**

---

For detailed guidance, refer to the appropriate documentation file above.

**Quick Links:**
- 🔗 [Full Setup Guide](SETUP_GUIDE.md)
- 🔗 [API Reference](API_REFERENCE.md)  
- 🔗 [Hardware Specs](HARDWARE_SPECS.md)
- 🔗 [Main README](README.md)

**Last Updated:** February 2026  
**Version:** 1.0.0
