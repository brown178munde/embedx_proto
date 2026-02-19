#!/usr/bin/env python3
"""
Quick Setup Script for Water Leak Detection Simulation
Validates environment and provides setup guidance
"""

import os
import sys
import subprocess
from pathlib import Path

def check_python_version():
    """Check if Python version is 3.7+"""
    if sys.version_info < (3, 7):
        print("❌ Python 3.7+ required")
        print(f"   Current version: {sys.version}")
        return False
    print(f"✅ Python version OK: {sys.version.split()[0]}")
    return True

def check_required_files():
    """Check if all required files exist"""
    required_files = [
        "sample_data.csv",
        "detection_logic.py",
        "mqtt_layer.py",
        "simulator.py",
        "requirements.txt",
        "SIMULATION_GUIDE.md"
    ]
    
    all_exist = True
    for filename in required_files:
        if os.path.exists(filename):
            print(f"✅ {filename}")
        else:
            print(f"❌ {filename} - MISSING")
            all_exist = False
    
    return all_exist

def install_dependencies():
    """Install required Python packages"""
    print("\nInstalling dependencies...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("✅ Dependencies installed")
        return True
    except subprocess.CalledProcessError:
        print("❌ Failed to install dependencies")
        print("   Try: pip install -r requirements.txt")
        return False

def check_mqtt_broker():
    """Check if MQTT broker is accessible"""
    print("\nChecking MQTT broker connectivity...")
    try:
        import paho.mqtt.client as mqtt
        
        client = mqtt.Client()
        client.connect("localhost", 1883, keepalive=5)
        client.disconnect()
        print("✅ MQTT broker accessible on localhost:1883")
        return True
    except Exception as e:
        print("⚠️  MQTT broker not accessible on localhost:1883")
        print("   You can:")
        print("   1. Start Mosquitto: sudo systemctl start mosquitto")
        print("   2. Use Docker: docker run -d -p 1883:1883 eclipse-mosquitto")
        print("   3. Use test broker: python simulator.py --broker test.mosquitto.org")
        return False

def main():
    """Run all checks"""
    print("=" * 60)
    print("WATER LEAK DETECTION SIMULATION - SETUP CHECKER")
    print("=" * 60)
    print()
    
    checks = [
        ("Python Version", check_python_version),
        ("Required Files", check_required_files),
        ("Dependencies", install_dependencies),
        ("MQTT Broker", check_mqtt_broker)
    ]
    
    passed = 0
    failed = 0
    
    for check_name, check_func in checks:
        print(f"\n[{check_name}]")
        try:
            if check_func():
                passed += 1
            else:
                failed += 1
        except Exception as e:
            print(f"❌ Error: {e}")
            failed += 1
    
    # Summary
    print("\n" + "=" * 60)
    print("SETUP SUMMARY")
    print("=" * 60)
    print(f"Passed: {passed}/4")
    print(f"Failed: {failed}/4")
    print()
    
    if failed == 0:
        print("✅ All checks passed! Ready to run simulation.")
        print("\nQuick Start:")
        print("  python simulator.py")
        print("\nOr with MQTT monitoring in another terminal:")
        print("  Terminal 1: mosquitto_sub -h localhost -t 'esp32/#' -v")
        print("  Terminal 2: python simulator.py")
        return 0
    else:
        print("⚠️  Some checks failed. See above for guidance.")
        print("\nFor full setup instructions:")
        print("  See: SIMULATION_GUIDE.md")
        return 1

if __name__ == "__main__":
    exit(main())
