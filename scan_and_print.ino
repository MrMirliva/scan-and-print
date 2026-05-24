/**
 * Scan and Print - ESP32 3D Scanner Control Firmware
 * 
 * This firmware controls a 3D scanner system using:
 * - Two servo motors (pan and tilt movement)
 * - Ultrasonic distance sensor for depth measurement
 * - 16x2 I2C LCD display for user feedback
 * - Buzzer for audio notifications
 * 
 * Communication with Python host via Serial (115200 baud)
 * Protocol: READY -> START -> ACK_START -> RAW_START/RAW_END
 */

#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <ESP32Servo.h>

// Initialize I2C LCD display (address 0x27, 16 columns, 2 rows)
LiquidCrystal_I2C lcd(0x27, 16, 2);

// =========================
// PIN CONFIGURATION
// =========================
// Defines GPIO pins for all connected hardware devices

// Audio feedback buzzer
const int buzzerPin = 25;

// Servo motors: S1 (horizontal pan), S2 (vertical tilt)
const int servoPinS1 = 13;
const int servoPinS2 = 12;

// HC-SR04 Ultrasonic distance sensor: trigger and echo pins
const int trigPin = 26;
const int echoPin = 27;

// =========================
// SERVO MOTOR OBJECTS
// =========================
// Servo control objects for S1 (pan) and S2 (tilt) motors

Servo S1;  // Horizontal servo (left-right scanning)
Servo S2;  // Vertical servo (up-down scanning)

// =========================
// TIMING CONFIGURATION
// =========================
// Controls animation and motor speed timings (in milliseconds)

int dotSpeed = 300;          // Delay between dot animation frames

int servoSpeed = 200;        // Delay for servo motor positioning
int scanSampleDelay = 120;   // Delay between distance measurements

// =========================
// SCAN RANGE CONFIGURATION
// =========================
// Defines servo angles (in degrees) and step increments for scanning motion

// S1 (pan servo): horizontal rotation limits
const int S1_start = 50;
const int S1_end = 140;
const int S1_step = 5;

// S2 (tilt servo): vertical rotation limits
const int S2_start = 50;
const int S2_end = 120;
const int S2_step = 5;

// =========================
// LCD HELPER FUNCTIONS
// =========================

/**
 * clearRow - Clears a single row on the LCD display
 * @param row - Row number to clear (0 or 1)
 */
void clearRow(int row){
  lcd.setCursor(0, row);
  lcd.print("                ");
}

/**
 * showMessage - Displays up to two lines of text on LCD
 * @param line1 - Text for first row (required)
 * @param line2 - Text for second row (optional, defaults to empty)
 */
void showMessage(const String& line1, const String& line2 = ""){
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print(line1);
  lcd.setCursor(0, 1);
  lcd.print(line2);
}

// =========================
// BUZZER CONTROL
// =========================

/**
 * beep - Produces audio feedback through the buzzer
 * @param times - Number of beeps to produce
 * @param duration - Length of each beep in milliseconds (default: 100ms)
 * @param gap - Silence between beeps in milliseconds (default: 100ms)
 */
void beep(int times, int duration = 100, int gap = 100){
  for(int i = 0; i < times; i++){
    digitalWrite(buzzerPin, HIGH);
    delay(duration);
    digitalWrite(buzzerPin, LOW);
    delay(gap);
  }
}

// =========================
// DOT ANIMATION
// =========================

/**
 * showDots - Displays animated dots on LCD (e.g., "Scanning.", "Scanning..", etc.)
 * Creates a visual loading animation effect
 * @param baseText - Base text to display before dots
 * @param cycles - Number of animation cycles to perform
 */
void showDots(const String& baseText, int cycles){
  for(int i = 0; i < cycles; i++){
    for(int d = 0; d <= 3; d++){
      clearRow(0);
      lcd.setCursor(0, 0);
      lcd.print(baseText);
      for(int j = 0; j < d; j++){
        lcd.print(".");
      }
      delay(dotSpeed);
    }
  }
}

// =========================
// DISTANCE SENSOR READING
// =========================

/**
 * readDistance - Reads distance from HC-SR04 ultrasonic sensor
 * Calculates distance based on sound wave travel time
 * Returns -1 for invalid/out-of-range readings
 * 
 * @return Distance in centimeters, or -1 if reading is invalid
 */
float readDistance(){
  // Trigger the sensor pulse
  digitalWrite(trigPin, LOW);
  delayMicroseconds(2);
  digitalWrite(trigPin, HIGH);
  delayMicroseconds(10);
  digitalWrite(trigPin, LOW);

  // Measure echo pulse duration (max 30ms wait)
  long duration = pulseIn(echoPin, HIGH, 30000);

  if(duration == 0){
    return -1;  // No echo received (out of range)
  }

  // Convert pulse duration to distance in centimeters
  // Speed of sound: 343 m/s = 0.0343 cm/microsecond
  // Distance = (time * speed) / 2 (divide by 2 for round trip)
  float distance = duration * 0.0343 / 2.0;

  // Filter invalid readings
  if(distance < 1){
    return -1;  // Too close
  }
  if(distance > 400){
    return -1;  // Too far
  }

  return distance;
}

// =========================
// SERIAL PROTOCOL: WAIT FOR PYTHON START
// =========================

/**
 * waitForPythonStart - Establishes synchronization with Python host
 * Sends "READY" signal and waits for "START" command
 * Confirms with "ACK_START" acknowledgement
 * 
 * Protocol flow:
 * ESP32 sends: "READY"
 * Python sends: "START"
 * ESP32 responds: "ACK_START" + 2 beeps
 */
void waitForPythonStart(){
  showMessage("System Ready", "Send START");
  Serial.println("READY");

  while(true){
    if(Serial.available() > 0){
      String command = Serial.readStringUntil('\n');
      command.trim();

      if(command == "START"){
        Serial.println("ACK_START");
        beep(2, 80, 80);
        break;
      }
    }
    delay(100);
  }
}

// =========================
// RAW DISTANCE MATRIX SCANNING
// =========================

/**
 * sendRawDistanceMatrix - Performs 3D scanning and sends distance data
 * Sweeps S1 (pan) and S2 (tilt) servo motors through their full range
 * Reads distance at each position and sends via serial:
 * Format: "angleS1,angleS2,distance"
 * 
 * Serial protocol:
 * Sends "RAW_START" at beginning
 * Sends distance data for each position
 * Sends "RAW_END" at completion
 */
void sendRawDistanceMatrix(){
  Serial.println("RAW_START");

  // Sweep horizontal (S1) axis
  for(int angleS1 = S1_start; angleS1 <= S1_end; angleS1 += S1_step){
    S1.write(angleS1);
    delay(servoSpeed);

    // Sweep vertical (S2) axis
    for(int angleS2 = S2_start; angleS2 <= S2_end; angleS2 += S2_step){
      S2.write(angleS2);
      delay(servoSpeed);

      float distance = readDistance();

      // Display current position on LCD for user feedback
      lcd.setCursor(0, 0);
      lcd.print("RAW SCAN      ");
      lcd.setCursor(0, 1);
      lcd.print(angleS1);
      lcd.print(",");
      lcd.print(angleS2);
      lcd.print("   ");

      // Send measurement data to Python host
      Serial.print(angleS1);
      Serial.print(",");
      Serial.print(angleS2);
      Serial.print(",");
      Serial.println(distance);

      delay(scanSampleDelay);
    }
  }

  Serial.println("RAW_END");
}

// =========================
// MAIN SCANNING PROCEDURE
// =========================

/**
 * step_debugRawScan - Complete scan workflow with user feedback
 * 
 * Steps:
 * 1. Display waiting message
 * 2. Wait for Python host "START" command
 * 3. Show scanning message + beep
 * 4. Execute full 3D scan
 * 5. Display completion message + 3 beeps
 * 6. Delay before next iteration
 */
void step_debugRawScan(){
  showMessage("Debug Scan", "Waiting Start");
  waitForPythonStart();

  showMessage("Raw Scanning", "Please Wait");
  beep(2, 100, 100);

  sendRawDistanceMatrix();

  showMessage("Scan Done", "Ready Again");
  beep(3, 120, 120);

  delay(1000);
}

// =========================
// HARDWARE INITIALIZATION
// =========================

/**
 * setup - Arduino initialization function
 * Runs once on power-up or reset
 * Configures:
 * - Serial communication (115200 baud)
 * - GPIO pins (buzzer, sensor trigger/echo)
 * - I2C LCD display
 * - Servo motors (with pulse width limits)
 */
void setup(){
  // Initialize serial communication at 115200 baud rate
  Serial.begin(115200);

  // Configure buzzer as output
  pinMode(buzzerPin, OUTPUT);

  // Configure ultrasonic sensor pins
  pinMode(trigPin, OUTPUT);
  pinMode(echoPin, INPUT);

  // Initialize I2C LCD display
  lcd.init();
  lcd.backlight();

  // Attach and initialize servo motors
  // Pulse width range: 500-2400 microseconds for full motion
  S1.attach(servoPinS1, 500, 2400);
  S2.attach(servoPinS2, 500, 2400);

  // Move servos to starting position
  S1.write(S1_start);
  S2.write(S2_start);

  delay(1000);

  // Display startup message
  showMessage("ESP32 Ready");
}

// =========================
// MAIN LOOP
// =========================

/**
 * loop - Arduino main loop (runs repeatedly)
 * Executes the scanning procedure in continuous cycles
 * 
 * IMPORTANT: No blocking while(true) loops allowed here
 * Loop must complete and return to allow Arduino framework to function
 */
void loop(){
  step_debugRawScan();

  // IMPORTANT: No while(true) here - must allow loop to restart
}
