# Scan and Print - Hardware Wiring Diagram

Complete wiring guide for the ESP32-based 3D Scanner system.

---

## Power Rails Summary

| Rail | Voltage | Connection | Purpose |
|------|---------|-----------|---------|
| **r1** | 5V | ESP32 (microUSB) | Main MCU and sensor power |
| **r2** | VCC | White power cable (PW) | Servo S2 power |
| **r3** | 5V | ESP32 (microUSB) | Backup power distribution |
| **r4** | VCC | Black power cable (PB) | Servo S1 power |

### Common Ground
All ground rails connected together:
```
r1- ↔ r2- ↔ r3- ↔ r4-
```

---

## ESP32 Pin Configuration

### GPIO Assignments

| GPIO | Component | Function |
|------|-----------|----------|
| **GPIO21** | LCD I2C SDA | I2C data line |
| **GPIO22** | LCD I2C SCL | I2C clock line |
| **GPIO25** | Buzzer | Audio feedback (HIGH = buzzer on) |
| **GPIO13** | Servo S1 | Horizontal servo (pan) signal |
| **GPIO12** | Servo S2 | Vertical servo (tilt) signal |
| **GPIO26** | Ultrasonic TRIG | Sensor trigger pulse |
| **GPIO27** | Voltage Divider | Echo signal input (5V→3.3V) |

---

## Component Connections

### LCD Display (I2C, 16x2, Address 0x27)

```
LCD Pin    Connection
─────────────────────
SDA     -> GPIO21
SCL     -> GPIO22
VCC     -> r1+ (5V)
GND     -> r1- (Ground)
```

### Buzzer (Active Buzzer)

```
Buzzer Pin    Connection
──────────────────────
+ (Positive)  -> GPIO25
- (Negative)  -> r1- (Ground)

Note: Buzzer activates when GPIO25 goes HIGH
```

### HC-SR04 Ultrasonic Sensor

```
Sensor Pin    Connection
──────────────────────
VCC       -> r1+ (5V)
GND       -> r1- (Ground)
TRIG      -> GPIO26 (trigger pulse output)
ECHO      -> Voltage Divider IN (5V signal reduced to 3.3V)
```

**Why Voltage Divider?**
ESP32 GPIO27 expects 3.3V max, but ultrasonic sensor echo outputs 5V.
Voltage divider converts 5V signal to 3.3V for safe input.

### Voltage Divider (for Echo Signal)

```
Divider Pin    Connection
──────────────────────────
IN         -> Sensor ECHO pin
MID        -> GPIO27 (ESP32 input)
OUT        -> r1- (Ground)

Formula: Vout = Vin × (R2 / (R1 + R2))
Standard: R1=10kΩ, R2=10kΩ → Vout = 5V × 0.5 = 2.5V ✓ (safe)
```

---

## Servo Motors

### Servo S1 (Horizontal Pan)

```
Servo S1 Pin    Connection
─────────────────────────
Signal      -> GPIO13
VCC         -> r4+ (black power cable VCC)
GND         -> r4- (black power cable GND)

Angle Range: 50° - 140°
Step: 5°
```

### Servo S2 (Vertical Tilt)

```
Servo S2 Pin    Connection
─────────────────────────
Signal      -> GPIO12
VCC         -> r2+ (white power cable VCC)
GND         -> r2- (white power cable GND)

Angle Range: 50° - 120°
Step: 5°
```

---

## Power Stability Capacitors

### Capacitor 1 (Servo S2 Power Smoothing)

```
Capacitor 1 Pin    Connection
────────────────────────────
+ (Positive)    -> r2+ (white power VCC)
- (Negative)    -> r2- (white power GND)

Purpose: Reduces voltage ripple on servo S2 power line
Recommended: 100-470 µF, 16V+ rated
```

### Capacitor 2 (Servo S1 Power Smoothing)

```
Capacitor 2 Pin    Connection
────────────────────────────
+ (Positive)    -> r4+ (black power VCC)
- (Negative)    -> r4- (black power GND)

Purpose: Reduces voltage ripple on servo S1 power line
Recommended: 100-470 µF, 16V+ rated
```

---

## Complete Power Distribution Tree

```
ESP32 microUSB (5V, 2A)
├── r1+ (5V)
│   ├── LCD VCC
│   ├── Buzzer (via GPIO25)
│   ├── Ultrasonic Sensor VCC
│   └── Voltage Divider OUT (Ground reference)
│
└── r1- (GND)
    ├── LCD GND
    ├── Buzzer GND
    ├── Ultrasonic Sensor GND
    ├── Voltage Divider OUT
    ├── r2- ──┬─→ Servo S2 GND
    │         └─→ Capacitor 1 Negative
    └── r4- ──┬─→ Servo S1 GND
              └─→ Capacitor 2 Negative

White Power Cable (PW)
├── r2+ (VCC)
│   ├── Servo S2 VCC
│   └── Capacitor 1 Positive
└── r2- (GND) ↔ r1-

Black Power Cable (PB)
├── r4+ (VCC)
│   ├── Servo S1 VCC
│   └── Capacitor 2 Positive
└── r4- (GND) ↔ r1-
```

---

## Connection Verification Checklist

- [ ] ESP32 GPIO21 → LCD SDA (I2C data)
- [ ] ESP32 GPIO22 → LCD SCL (I2C clock)
- [ ] ESP32 GPIO25 → Buzzer positive
- [ ] Buzzer negative → GND rail (r1-)
- [ ] ESP32 GPIO13 → Servo S1 signal
- [ ] ESP32 GPIO12 → Servo S2 signal
- [ ] ESP32 GPIO26 → Ultrasonic TRIG
- [ ] ESP32 GPIO27 → Voltage Divider MID
- [ ] Ultrasonic ECHO → Voltage Divider IN
- [ ] All GND connections tied together (r1- ↔ r2- ↔ r3- ↔ r4-)
- [ ] LCD power: VCC→r1+, GND→r1-
- [ ] Servo S1: Signal→GPIO13, VCC→r4+, GND→r4-
- [ ] Servo S2: Signal→GPIO12, VCC→r2+, GND→r2-
- [ ] Ultrasonic: VCC→r1+, GND→r1-
- [ ] Capacitor 1: +→r2+, -→r2-
- [ ] Capacitor 2: +→r4+, -→r4-

---

## Troubleshooting

### LCD Not Displaying
- Check I2C address (0x27) matches your module
- Verify GPIO21 (SDA) and GPIO22 (SCL) connections
- Ensure 5V power supply is stable
- Test with `Wire.beginTransmission()` debug code

### Servo Motors Not Moving
- Check servo signal cables (GPIO13, GPIO12)
- Verify separate power supplies (r2+ for S2, r4+ for S1)
- Test servo calibration with known PWM values
- Add capacitors if servo jerks or resets ESP32

### Ultrasonic Sensor Unreliable
- Verify GPIO26 (TRIG) and voltage divider input
- Check ESP32 GPIO27 is receiving 2.5-3.3V (not 5V)
- Ensure sensor has 5V stable power supply
- Test with simple distance measurement code

### ESP32 Resets During Servo Movement
- Power supply current may be insufficient
- Add larger capacitors on servo power rails
- Use separate power supply for servos (not microUSB alone)
- Check all ground connections are solid

---

## Notes

- All signal connections use 3.3V GPIO levels
- Servo motors require 5V power (cannot use 3.3V)
- Voltage divider is **critical** to protect ESP32 GPIO27 from 5V echo signal
- Capacitors on servo power rails reduce noise and prevent reset issues
- Common ground connection ensures proper reference voltages across system
