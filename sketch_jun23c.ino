#include <Servo.h>

Servo dispenser;
const int SERVO_PIN = 9;
const int BUZZER_PIN = 6;
const int BUTTON_PIN = 2;

void setup() {
  dispenser.attach(SERVO_PIN);
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(BUTTON_PIN, INPUT_PULLUP);
  dispenser.write(0);   // gate closed at rest
}

void dispenseTreat() {
  tone(BUZZER_PIN, 880, 100);  // reward marker sound
  delay(300);
  dispenser.write(90);   // open gate
  delay(150);             // tune this — start short, adjust from your hand-test
  dispenser.write(0);    // close gate
}

void loop() {
  if (digitalRead(BUTTON_PIN) == LOW) {
    dispenseTreat();
    delay(1000);  // debounce/cooldown while testing
  }
}

