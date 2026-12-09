const int ENA = 5, IN1 = 7, IN2 = 8;
const int ENB = 6, IN3 = 9, IN4 = 10;
const int SPOOL_PIN = LED_BUILTIN;
const int TURN_SPEED = 200;

void setup() {
  Serial.begin(115200);
  pinMode(ENA, OUTPUT); pinMode(IN1, OUTPUT); pinMode(IN2, OUTPUT);
  pinMode(ENB, OUTPUT); pinMode(IN3, OUTPUT); pinMode(IN4, OUTPUT);
  pinMode(SPOOL_PIN, OUTPUT);
}

void loop() {
  if (Serial.available()) {
    String msg = Serial.readStringUntil('\n');
    msg.trim();
    String cmd = field(msg, 0);

    if (cmd == "DRIVE") drive(field(msg, 1) == "F", field(msg, 2).toInt());
    else if (cmd == "STOP") stopDrive();
    else if (cmd == "TURN") turn(field(msg, 1).toInt(), field(msg, 2) == "L");
    else if (cmd == "TURN_DONE") turnDone(field(msg, 1).toInt());
    else if (cmd == "SPOOL") spool(field(msg, 1) == "1");
  }
}

String field(String s, int n) {
  int start = 0;
  for (int i = 0; i < n; i++) {
    start = s.indexOf(',', start) + 1;
    if (start == 0) return "";
  }
  int end = s.indexOf(',', start);
  return end == -1 ? s.substring(start) : s.substring(start, end);
}

void motor(int en, int a, int b, int speed, bool fwd) {
  digitalWrite(a, fwd ? HIGH : LOW);
  digitalWrite(b, fwd ? LOW : HIGH);
  analogWrite(en, speed);
}

void drive(bool fwd, int speed) {
  motor(ENA, IN1, IN2, speed, fwd);
}

void stopDrive() {
  analogWrite(ENA, 0);
}

void turn(int seg, bool left) {
  motor(ENB, IN3, IN4, TURN_SPEED, left);  // bench stand-in: real robot picks actuator pair by seg
}

void turnDone(int seg) {
  analogWrite(ENB, 0);
}

void spool(bool on) {
  digitalWrite(SPOOL_PIN, on ? HIGH : LOW);
}
