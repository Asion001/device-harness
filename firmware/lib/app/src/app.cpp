#include "app.h"

namespace app {

bool led_on(uint32_t ms, uint32_t period_ms, uint32_t on_ms) {
    if (period_ms == 0) return false;
    return (ms % period_ms) < on_ms;
}

}  // namespace app
