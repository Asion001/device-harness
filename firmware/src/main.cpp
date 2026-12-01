// Thin hardware layer: wires app:: logic to the MCU. One file per framework is fine.
#include "app.h"

#if defined(ARDUINO)
#include <Arduino.h>
#include "board.h"

void setup() {
    pinMode(PIN_LED_STATUS, OUTPUT);
}

void loop() {
    digitalWrite(PIN_LED_STATUS, app::led_on(millis()) ? HIGH : LOW);
    delay(10);
}

#else  // host build (env:native)
#include <cstdio>

int main() {
    for (uint32_t t = 0; t < 2000; t += 50) std::printf("%4u ms: %s\n", t, app::led_on(t) ? "on" : "off");
    return 0;
}
#endif
