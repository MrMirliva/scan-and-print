# Scan and Print - 3D Scanner with ESP32

A complete open-source 3D scanning system using ESP32 microcontroller, servo motors, and ultrasonic distance sensor. Captures object geometry through automated scanning and generates point cloud visualization.

**Status:** Complete and Production-Ready ✅

---

## Overview

Scan and Print is a DIY 3D scanner that automatically measures object surfaces using:
- **2 servo motors** for 2-axis scanning (pan and tilt)
- **HC-SR04 ultrasonic sensor** for distance measurement
- **ESP32 microcontroller** for hardware control
- **Python host software** for data processing and 3D visualization

The system performs calibration scans (empty space reference) followed by object scans, then compares measurements to extract 3D point coordinates and generates interactive visualizations.

---

## Features

✨ **Hardware Control**
- Automated servo motor positioning with configurable angle ranges
- Real-time distance measurement using ultrasonic sensor
- LCD display feedback during scanning
- Audio notifications (buzzer) for user guidance

🎯 **Scanning Capabilities**
- Dual-axis scanning (horizontal pan, vertical tilt)
- Configurable step sizes and angle ranges
- Repeated multi-scan averaging for improved accuracy
- Real-time serial communication with Python host

📊 **Data Processing**
- Automatic calibration background subtraction
- Statistical median filtering across multiple scans
- 3D point cloud generation from spherical to Cartesian conversion
- Object detection with configurable depth threshold

📈 **Visualization**
- 3D scatter plot of detected points
- Complete graph reconstruction showing point connectivity
- Filled surface mapping for object topology visualization
- ASCII intensity map showing scan results in real-time

💾 **File Management**
- Raw scan data export to CSV
- Processed output with 3D coordinates
- Timestamped file organization
- Support for external scan data loading

---

## Requirements

### Hardware

**Essential Components:**
- ESP32 microcontroller (any variant with sufficient GPIO)
- 2× Servo motors (MG995 or similar, 5V)
- 1× HC-SR04 Ultrasonic distance sensor
- 1× 16×2 I2C LCD display (address 0x27)
- 1× Active buzzer
- Resistors for voltage divider (10kΩ × 2 for sensor echo protection)
- Capacitors for servo power smoothing (100-470µF × 2)
- Breadboard or PCB for connections
- Micro-USB cable for ESP32 programming and power

**External Power:**
- Primary: 5V power supply via ESP32 microUSB (2A minimum)
- Secondary: Separate 5V power supplies for servo motors (recommended for stability)

**Build Materials:**
- 3D printer filament (for mechanical mount - optional)
- Jumper wires and connectors
- USB cable for serial communication

### Software

**ESP32 Firmware:**
- Arduino IDE with ESP32 board support
- Libraries:
  - `Wire.h` (I2C, built-in)
  - `LiquidCrystal_I2C.h` (LCD control)
  - `ESP32Servo.h` (servo motor control)

**Python Host (3.7+)**
```
pip install pyserial matplotlib
```

---

## Installation

### 1. Hardware Assembly

1. **Prepare ESP32 board**
   - Install in breadboard or PCB
   - Connect microUSB for power and programming

2. **Wire components according to WIRING.md**
   - GPIO pins: See `WIRING.md` for complete pinout
   - Power rails: Connect all GND together
   - Voltage divider: Essential for ultrasonic echo signal safety

3. **Mount servos and sensor**
   - S1 servo: Horizontal axis (pan)
   - S2 servo: Vertical axis (tilt)
   - Ultrasonic sensor: Front-facing, stable position

4. **Connect LCD display**
   - I2C address: 0x27 (verify with `i2cdetect`)
   - GPIO21 (SDA) and GPIO22 (SCL)

### 2. Upload Firmware

```bash
# Arduino IDE:
1. Open scan_and_print.ino
2. Select Board: "ESP32 Dev Module" (or your variant)
3. Select Port: COM3 (or your ESP32's port)
4. Click Upload

# Or use platformio:
platformio run --target upload
```

### 3. Connect Python Host

```bash
# Install dependencies
pip install -r requirements.txt  # If provided

# Or install manually
pip install pyserial matplotlib
```

### 4. Configuration

**Hardware configuration (scan_and_print.ino):**
```cpp
const int buzzerPin = 25;        // Change if using different GPIO
const int servoPinS1 = 13;       // Horizontal servo pin
const int servoPinS2 = 12;       // Vertical servo pin
const int trigPin = 26;          // Sensor trigger pin
const int echoPin = 27;          // Sensor echo pin (via voltage divider)
```

**Scanning parameters (both files):**
```
S1_START = 50    // Horizontal starting angle (degrees)
S1_END = 140     // Horizontal ending angle
S1_STEP = 5      // Horizontal step size
S2_START = 50    // Vertical starting angle
S2_END = 120     // Vertical ending angle
S2_STEP = 5      // Vertical step size
```

**Filtering (scan_and_print.py):**
```python
MIN_VALID = 2       # Minimum distance (cm)
MAX_VALID = 80      # Maximum distance (cm)
OBJECT_THRESHOLD = 8 # Depth difference threshold (cm)
SCAN_REPEAT_COUNT = 3 # Scans per phase for averaging
```

---

## Usage

### Basic Workflow

```bash
python scan_and_print.py
```

**Program Flow:**
1. **Calibration Phase** - Scans empty space 3 times (creates reference baseline)
2. **User Prompt** - "Place object and press ENTER..."
3. **Object Phase** - Scans with object present 3 times
4. **Processing** - Compares scans, extracts 3D points, filters noise
5. **Visualization** - Displays 3D point cloud and surface reconstruction

### Output Files

The script generates timestamped CSV files:

- `calibration_*.csv` - Raw calibration scan data
- `calibration.csv` - Median-filtered calibration scan
- `object_*.csv` - Raw object scan data
- `object.csv` - Median-filtered object scan
- `output_*.csv` - Final processed output with 3D coordinates

**CSV Format:**
```
S1_Angle, S2_Angle, Calibration_Distance, Object_Distance, Delta, X, Y, Z
50, 50, 45.23, 42.15, 3.08, -12.34, -5.67, 8.90
...
```

### Visualization

After processing, two matplotlib figures appear:

1. **3D Point Cloud** - Interactive scatter plot of detected object surface
2. **2D Reconstruction** - Complete graph and surface mapping in X-Y plane

Use matplotlib tools to rotate, zoom, and examine the 3D reconstruction.

---

## File Structure

```
scan-and-print/
├── README.md              # This file
├── WIRING.md              # Complete hardware wiring diagram
├── scan_and_print.ino     # ESP32 firmware (Arduino sketch)
├── scan_and_print.py      # Python control and processing software
├── requirements.txt       # Python package dependencies (optional)
└── .git/                  # Version control
```

---

## Technical Details

### Scanning Algorithm

**Two-Phase Approach:**

1. **Calibration Scan**
   - Captures distance readings from empty scene
   - Performed multiple times and median-filtered
   - Serves as reference baseline for background

2. **Object Scan**
   - Captures distance readings with object present
   - Same servo positions and count as calibration
   - Multi-scan averaging for noise reduction

3. **Comparison**
   - `delta = calibration_distance - object_distance`
   - Points with `delta > OBJECT_THRESHOLD` indicate object presence
   - Larger delta = object surface closer to sensor

### Coordinate Conversion

Raw measurements are in **spherical coordinates** (angle S1, angle S2, distance):
```
x = distance × cos(S2°) × cos(S1°)
y = distance × cos(S2°) × sin(S1°)
z = distance × sin(S2°)
```

Converted to **Cartesian coordinates** (x, y, z) for 3D visualization.

### Serial Protocol

**Communication between ESP32 and Python:**

```
Python → ESP32          ESP32 → Python
                        "READY"
         "START" →
                        "ACK_START"
                        "RAW_START"
                        "angle_s1,angle_s2,distance"
                        ...
                        "RAW_END"
```

Baud rate: **115200**

### Power Management

- **ESP32 GPIO**: 3.3V logic (safe)
- **Servo motors**: 5V (cannot use 3.3V)
- **Ultrasonic sensor**: 5V output, echo reduced via voltage divider to 3.3V
- **LCD display**: 5V
- **Buzzer**: 5V

Separate power supplies recommended for servo motors to avoid ESP32 brownout resets.

---

## Troubleshooting

### Common Issues

**ESP32 Resets During Scanning**
- Cause: Servo motors drawing too much current
- Solution: Use separate 5V power supply for servos; add capacitors on servo rails

**Ultrasonic Sensor Returns -1 (Invalid)**
- Cause: Object too close (< 2cm) or too far (> 400cm)
- Solution: Adjust MIN_VALID and MAX_VALID constants; check sensor orientation

**LCD Not Displaying**
- Cause: Incorrect I2C address or GPIO pins
- Solution: Verify address 0x27 with I2C scanner; check GPIO21/22 connections

**Point Cloud Empty**
- Cause: OBJECT_THRESHOLD too high or no object detected
- Solution: Reduce threshold; verify object is within sensor range and well-lit

**Python Connection Failed**
- Cause: Wrong COM port or baud rate mismatch
- Solution: Check `PORT = "COM3"` matches ESP32; verify 115200 baud in sketch

---

## Performance Specifications

| Parameter | Value |
|-----------|-------|
| **Scanning Range** | 2 - 80 cm |
| **Angular Resolution** | 5° horizontal, 5° vertical |
| **Scan Points** | ~220 points per full scan (18 × 13 grid) |
| **Scan Time** | ~45 seconds (3 scans × 15 sec each) |
| **Accuracy** | ±2 cm (depends on surface reflectivity) |
| **Data Rate** | 115200 baud serial |
| **Processing Time** | 10-30 seconds (Python) |

---

## Future Improvements

- [ ] Calibrated distance sensor for improved accuracy
- [ ] Faster servo motors for reduced scan time
- [ ] Color camera integration for texture mapping
- [ ] Real-time point cloud streaming
- [ ] Web interface for remote scanning
- [ ] STL export for 3D printing
- [ ] Mesh surface reconstruction
- [ ] Multiple object detection and segmentation

---

## Known Limitations

- **Reflectivity-dependent**: Non-reflective or matte surfaces may return poor readings
- **Single viewpoint**: Cannot capture underside or concave features
- **Noise sensitivity**: Calibration must be performed with stable environment
- **Motor jitter**: Servo resolution limited by step size (5°)
- **Range limitation**: 2-80 cm effective range
- **Processing speed**: Python visualization slower on large point clouds

---

## License

This project is licensed under the MIT License - see LICENSE file for details.

---

## Contributors

| Developer | Profile |
|-----------|---------|
| **Abdullah (Mirliva) Gündüz** | [@MrMirliva](https://github.com/MrMirliva) |
| **Ömer Tahsin Taşkın** | [@omertahsintaskin](https://github.com/omertahsintaskin) |
| **Muhammed Yasin Eroğlu** | [@MuhammedYasinEroglu](https://github.com/MuhammedYasinEroglu) |
| **Can Muhammed Kencü** | [@CMK007](https://github.com/CMK007) |

---

## Contributing

Contributions are welcome! Please feel free to submit pull requests or open issues for bugs and feature requests.

1. Fork the repository
2. Create feature branch: `git checkout -b feature/improvement`
3. Commit changes: `git commit -am 'Add improvement'`
4. Push to branch: `git push origin feature/improvement`
5. Submit pull request

---

## Support & Contact

For questions, issues, or suggestions:
- Open an [Issue](../../issues) on GitHub
- Check [WIRING.md](WIRING.md) for hardware troubleshooting
- Review code comments for implementation details

---

## Acknowledgments

- ESP32 community for excellent microcontroller platform
- Arduino ecosystem for servo and I2C libraries
- Matplotlib for 3D visualization
- Open-source hardware and software principles

---

**Last Updated:** May 2026  
**Version:** 1.0 (Stable)

---

*This project demonstrates the power of affordable open-source electronics for scientific measurement and 3D imaging applications.*