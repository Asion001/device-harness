#pragma once
// Hardware-independent application logic. Keep all MCU/HAL calls out of here
// so it can be unit-tested on the host (pio test -e native).
#include <stdint.h>

namespace app {

// Example: blink pattern generator. Replace with real device logic.
// Returns true when the status LED should be on at time `ms`.
bool led_on(uint32_t ms, uint32_t period_ms = 1000, uint32_t on_ms = 100);

}  // namespace app
