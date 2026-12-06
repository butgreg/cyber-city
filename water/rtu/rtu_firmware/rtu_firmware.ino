// Cyber City water station: ESP32 RTU firmware (RTU-100 pump station, RTU-200 / RTU-300 towers)
//
// One sketch for all three RTUs. Set SITE below before flashing each board.
// Register map: water/plc/TAG_MAP.md ("RTU side"). Pins: wiring plan, "Pin assignments".
//
// Library: "modbus-esp8266" by Alexander Emelianov (Arduino Library Manager), which also
// supports the ESP32 (ModbusIP_ESP8266.h). Board: "ESP32 Dev Module" (ESP32 DevKitC, WROOM-32).
//
// Failsafe (damage review H6). Outputs drop to OFF, and stay OFF until the PLC writes them
// again, whenever ANY of these is true:
//   - the PLC watchdog (holding register 0) has not changed for WD_TIMEOUT_MS
//   - Wi-Fi is not connected
//   - the loop hangs: the ESP32 task watchdog resets the board after 2 s, and every output
//     is driven LOW in setup() before anything else runs
// RTU-100: pump OFF, alarm lamp ON (it shows that the station lost its controller).
// RTU-200/300: fill valve CLOSED, supply valve held as it was (design: fail-last).
//
// STATUS: written against the library's documented API; NOT YET COMPILED OR BENCH-TESTED.
// Before any wet run, do the failsafe tests in water/rtu/README.md with only the relay LEDs.

#include <WiFi.h>
#include <ModbusIP_ESP8266.h>
#include <esp_task_wdt.h>

// ----------------------------------------------------------------- settings
#define SITE 100                  // 100 = pump station, 200 = Tank A, 300 = Tank B

const char *WIFI_SSID = "water-vlan30";   // the demo's own access point, never venue Wi-Fi
const char *WIFI_PASS = "change-me";
const IPAddress GATEWAY(172, 16, 3, 1);
const IPAddress SUBNET(255, 255, 255, 0);
#if SITE == 100
const IPAddress MY_IP(172, 16, 3, 51);
const uint32_t WD_TIMEOUT_MS = 2000;
#elif SITE == 200
const IPAddress MY_IP(172, 16, 3, 52);
const uint32_t WD_TIMEOUT_MS = 5000;
#elif SITE == 300
const IPAddress MY_IP(172, 16, 3, 53);
const uint32_t WD_TIMEOUT_MS = 5000;
#else
#error "SITE must be 100, 200 or 300"
#endif

const uint32_t TASK_WDT_S = 2;          // loop hang -> reset (outputs LOW again at boot)
const uint32_t HEARTBEAT_MS = 250;      // input-register heartbeat, 4 Hz (PLC stale limit 2-3 s)

// Float sense: true if the dry-contact float CLOSES (pulls the pin LOW) when wet.
// Meter every float before fitting it (damage review M4) and set these to match.
const bool LSL100_CLOSED_WHEN_WET = true;   // RTU-100 GPIO16
const bool LSH_CLOSED_WHEN_WET = true;      // tower GPIO17 (fill stop)

// YF-S401: frequency (Hz) = 98 x flow (L/min), per the common datasheet. Calibrate on the bench.
const float FLOW_HZ_PER_LPM = 98.0;

// ----------------------------------------------------------------- pins
const int PIN_OUT1 = 25;   // relay CH1: pump run (100) / fill valve (200, 300). HIGH = on
const int PIN_OUT2 = 26;   // relay CH2: alarm lamp (100) / supply valve (200, 300). HIGH = on
#if SITE == 100
const int PIN_FLOW = 27;      // YF-S401 through a 10k/20k divider
const int PIN_HAND = 32;      // HOA HAND, LOW = selected (internal pull-up)
const int PIN_AUTO = 33;      // HOA AUTO, LOW = selected (internal pull-up)
const int PIN_LOCAL = 34;     // Local/Remote, LOW = Local (external 10k pull-up)
const int PIN_K1OK = 35;      // PC817 IN2, active LOW
const int PIN_RUNNING = 36;   // PC817 IN3, active LOW
const int PIN_ESTOPOK = 39;   // PC817 IN1, active LOW
const int PIN_FD = 13;        // PC817 IN4, active LOW
const int PIN_LSL100 = 16;    // reservoir low float, dry contact, 10k pull-up
#else
const int PIN_LSL = 32;       // PC817 IN4: tank above emergency floor, active LOW
const int PIN_FILLPWR = 33;   // PC817 IN1: fill valve powered, active LOW
const int PIN_SUPPWR = 34;    // PC817 IN3: supply valve powered, active LOW
const int PIN_HHOK = 35;      // PC817 IN2: LSHH healthy (K-x01 in), active LOW
const int PIN_BELOWSTART = 16;// 33k/10k divider from LSL-x02: HIGH = below fill start
const int PIN_LSH = 17;       // fill-stop float, dry contact, 10k pull-up
#endif

// ----------------------------------------------------------------- state
ModbusIP mb;
uint16_t lastWd = 0;
uint32_t lastWdChange = 0;
bool failsafe = true;          // start safe until the PLC proves it is there
uint16_t heartbeat = 0;
uint32_t lastBeat = 0;
volatile uint32_t pulses = 0;
uint32_t lastFlowCalc = 0;
uint16_t flowMlMin = 0;

#if SITE == 100
void IRAM_ATTR onPulse() { pulses++; }
#endif

static bool low(int pin) { return digitalRead(pin) == LOW; }

void outputsOff() {
  digitalWrite(PIN_OUT1, LOW);
#if SITE == 100
  digitalWrite(PIN_OUT2, HIGH);       // lamp on: lost the controller
#endif
  // tower: the supply valve (OUT2) is held as it was (fail-last)
}

void setup() {
  // outputs first, before Wi-Fi or anything that can stall
  pinMode(PIN_OUT1, OUTPUT); digitalWrite(PIN_OUT1, LOW);
  pinMode(PIN_OUT2, OUTPUT); digitalWrite(PIN_OUT2, LOW);

#if ESP_ARDUINO_VERSION_MAJOR >= 3
  esp_task_wdt_config_t cfg = { .timeout_ms = TASK_WDT_S * 1000, .idle_core_mask = 0, .trigger_panic = true };
  esp_task_wdt_reconfigure(&cfg);
#else
  esp_task_wdt_init(TASK_WDT_S, true);
#endif
  esp_task_wdt_add(NULL);

#if SITE == 100
  pinMode(PIN_HAND, INPUT_PULLUP); pinMode(PIN_AUTO, INPUT_PULLUP);
  pinMode(PIN_LOCAL, INPUT); pinMode(PIN_K1OK, INPUT); pinMode(PIN_RUNNING, INPUT);
  pinMode(PIN_ESTOPOK, INPUT); pinMode(PIN_FD, INPUT); pinMode(PIN_LSL100, INPUT);
  pinMode(PIN_FLOW, INPUT);
  attachInterrupt(digitalPinToInterrupt(PIN_FLOW), onPulse, FALLING);
#else
  pinMode(PIN_LSL, INPUT); pinMode(PIN_FILLPWR, INPUT); pinMode(PIN_SUPPWR, INPUT);
  pinMode(PIN_HHOK, INPUT); pinMode(PIN_BELOWSTART, INPUT); pinMode(PIN_LSH, INPUT);
#endif

  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.config(MY_IP, GATEWAY, SUBNET);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASS);     // not waited on: the loop keeps feeding the watchdog

  mb.server(502);
  // holding register 0: PLC watchdog
  mb.addHreg(0, 0);
#if SITE == 100
  mb.addIsts(0, false, 8);   // HAND, AUTO, LOCAL, K1 ok, running, E-stop ok, LSL-100 wet, FD
  mb.addIreg(0, 0, 2);       // FT-101 mL/min, heartbeat
  mb.addCoil(0, false, 3);   // pump, lamp, horn (horn has no relay here)
#else
  mb.addIsts(0, false, 6);   // LSL wet, fill powered, supply powered, LSHH ok, start wet, stop wet
  mb.addIreg(0, 0, 1);       // heartbeat
  mb.addCoil(0, false, 2);   // fill, supply
#endif
  lastWdChange = millis();
}

void readInputs() {
#if SITE == 100
  mb.Ists(0, low(PIN_HAND));
  mb.Ists(1, low(PIN_AUTO));
  mb.Ists(2, low(PIN_LOCAL));
  mb.Ists(3, low(PIN_K1OK));
  mb.Ists(4, low(PIN_RUNNING));
  mb.Ists(5, low(PIN_ESTOPOK));
  mb.Ists(6, LSL100_CLOSED_WHEN_WET ? low(PIN_LSL100) : !low(PIN_LSL100));
  mb.Ists(7, low(PIN_FD));
  uint32_t now = millis();
  if (now - lastFlowCalc >= 1000) {
    noInterrupts(); uint32_t n = pulses; pulses = 0; interrupts();
    float hz = n * 1000.0f / (now - lastFlowCalc);
    flowMlMin = (uint16_t)(hz / FLOW_HZ_PER_LPM * 1000.0f);
    lastFlowCalc = now;
  }
  mb.Ireg(0, flowMlMin);
#else
  mb.Ists(0, low(PIN_LSL));
  mb.Ists(1, low(PIN_FILLPWR));
  mb.Ists(2, low(PIN_SUPPWR));
  mb.Ists(3, low(PIN_HHOK));
  mb.Ists(4, digitalRead(PIN_BELOWSTART) == LOW);            // start float wet = not below start
  mb.Ists(5, LSH_CLOSED_WHEN_WET ? low(PIN_LSH) : !low(PIN_LSH));
#endif
}

void loop() {
  esp_task_wdt_reset();
  mb.task();
  uint32_t now = millis();

  // ---- PLC watchdog
  uint16_t wd = mb.Hreg(0);
  if (wd != lastWd) { lastWd = wd; lastWdChange = now; }
  bool stale = (now - lastWdChange) > WD_TIMEOUT_MS;
  bool wifiOk = WiFi.status() == WL_CONNECTED;
  bool lost = stale || !wifiOk;

  if (lost && !failsafe) {
    failsafe = true;
    // clear the stored commands so nothing old is applied when the link comes back:
    // the PLC rewrites every coil each poll (FC15), so a fresh command must arrive first
    mb.Coil(0, false);
#if SITE == 100
    mb.Coil(1, true);
#endif
  }
  if (!lost && failsafe) {
    failsafe = false;           // outputs follow the coils again from the next write on
  }

  readInputs();

  // ---- outputs
  if (failsafe) {
    outputsOff();
  } else {
    digitalWrite(PIN_OUT1, mb.Coil(0) ? HIGH : LOW);
    digitalWrite(PIN_OUT2, mb.Coil(1) ? HIGH : LOW);
  }

  // ---- heartbeat for the PLC
  if (now - lastBeat >= HEARTBEAT_MS) {
    lastBeat = now;
    heartbeat = (heartbeat + 1) % 30000;
#if SITE == 100
    mb.Ireg(1, heartbeat);
#else
    mb.Ireg(0, heartbeat);
#endif
  }
}
