#include <SPI.h>

// Use a controller with compatible I/O levels. Supply TinyPIO clk separately
// (at least 8 MHz here) and release reset before running setup().
constexpr int CS_PIN = 10;  // ui[0]. Connect SCK to ui[1], MOSI to ui[2].
constexpr int RUN_PIN = 8;   // ui[3]
constexpr int STEP_PIN = 9;  // ui[4]
constexpr int IRQ_PIN = 2;   // uo[7]. Connect uo[0] to dedicated MISO.
constexpr uint8_t squareWave[8] = {0x21, 0x31, 0x02, 0x61, 0, 0, 0, 0};

uint8_t commandTinyPIO(uint8_t command, uint8_t data) {
  SPI.beginTransaction(SPISettings(1000000, MSBFIRST, SPI_MODE0));
  digitalWrite(CS_PIN, LOW);
  delayMicroseconds(2);
  SPI.transfer(command);
  uint8_t result = SPI.transfer(data);
  delayMicroseconds(2);
  digitalWrite(CS_PIN, HIGH);
  delayMicroseconds(2);
  SPI.endTransaction();
  return result;
}

void uploadTinyPIO(const uint8_t (&program)[8]) {
  commandTinyPIO(0x81, 2);  // Disable and reset execution.
  for (uint8_t i = 0; i < 8; ++i) {
    commandTinyPIO(0x90 + i, program[i]);
  }
  commandTinyPIO(0x82, 0);  // Divide by 1.
  commandTinyPIO(0x81, 1);  // Enable.
}

// Optional v0.4 self-test. Wire GPIO0 to GPIO2, leave GPIO1 unloaded.
// Call after SPI.begin() and before uploading the square wave.
bool loopbackTinyPIO() {
  const uint8_t exchange[8] = {0x23, 0x90, 0x32, 0x82, 0x32, 0xB1, 0xC0, 0x67};
  digitalWrite(RUN_PIN, LOW);
  uploadTinyPIO(exchange);
  commandTinyPIO(0x82, 7);     // Eight system clocks per instruction.
  commandTinyPIO(0x89, 0x96);  // OSR
  commandTinyPIO(0x8A, 8);     // X
  digitalWrite(RUN_PIN, HIGH);
  unsigned long start = micros();
  while (!digitalRead(IRQ_PIN) && micros() - start < 10000UL) {}
  digitalWrite(RUN_PIN, LOW);
  bool ok = digitalRead(IRQ_PIN) && commandTinyPIO(0x08, 0) == 0x96;
  commandTinyPIO(0x81, 2);
  return ok;
}

// Call with RUN low.
void singleStep() {
  digitalWrite(STEP_PIN, HIGH);
  delayMicroseconds(2);
  digitalWrite(STEP_PIN, LOW);
  delayMicroseconds(2);
}

void setup() {
  pinMode(IRQ_PIN, INPUT);
  pinMode(RUN_PIN, OUTPUT);
  pinMode(STEP_PIN, OUTPUT);
  digitalWrite(RUN_PIN, LOW);
  digitalWrite(STEP_PIN, LOW);
  digitalWrite(CS_PIN, HIGH);
  pinMode(CS_PIN, OUTPUT);
  SPI.begin();
  uploadTinyPIO(squareWave);
  singleStep();  // Execute DIR while halted.
  digitalWrite(RUN_PIN, HIGH);
}

void loop() {
  // The square wave has no SAMPLE. Programs using SAMPLE can signal here.
  if (digitalRead(IRQ_PIN)) {
    commandTinyPIO(0x81, 5);  // Clear IRQ and keep enabled.
    uint8_t sampleValue = commandTinyPIO(0x05, 0) & 0x0F;
    (void)sampleValue;  // Process the latest sample here.
  }
}
