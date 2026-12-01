#include <unity.h>
#include "app.h"

void setUp() {}
void tearDown() {}

void test_led_on_at_start() { TEST_ASSERT_TRUE(app::led_on(0)); }
void test_led_off_after_on_window() { TEST_ASSERT_FALSE(app::led_on(150)); }
void test_led_repeats_each_period() { TEST_ASSERT_TRUE(app::led_on(1050)); }
void test_zero_period_is_off() { TEST_ASSERT_FALSE(app::led_on(5, 0)); }

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_led_on_at_start);
    RUN_TEST(test_led_off_after_on_window);
    RUN_TEST(test_led_repeats_each_period);
    RUN_TEST(test_zero_period_is_off);
    return UNITY_END();
}
