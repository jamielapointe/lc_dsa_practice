#include <stddef.h>
#include <stdint.h>

#include "qemu_exit.h"

static constexpr uintptr_t PL011_UART0_DR_ADDR = 0x0900'0000U;
static constexpr uintptr_t PL011_UART0_FR_ADDR = 0x0900'0018U;
static constexpr uint32_t PL011_UARTFR_TXFF_MASK = (1U << 5U);
static constexpr uint32_t PL011_TX_POLL_BUDGET = 100'000U;
static constexpr size_t PANIC_DETAIL_MAX_LEN = 128U;

static void pl011_putc_bounded(char ch) {
  // NOLINTBEGIN(performance-no-int-to-ptr)
  volatile uint32_t* const uart0_dr = (volatile uint32_t*)PL011_UART0_DR_ADDR;
  const volatile uint32_t* const uart0_fr =
      (const volatile uint32_t*)PL011_UART0_FR_ADDR;
  // NOLINTEND(performance-no-int-to-ptr)

  for (uint32_t spin = 0U; spin < PL011_TX_POLL_BUDGET; ++spin) {
    if ((*uart0_fr & PL011_UARTFR_TXFF_MASK) == 0U) {
      break;
    }
  }
  *uart0_dr = (uint32_t)(uint8_t)ch;
}

static void pl011_puts_bounded(const char* str, size_t max_len) {
  if (str == nullptr) {
    return;
  }
  for (size_t i = 0U; i < max_len && str[i] != '\0'; ++i) {
    pl011_putc_bounded(str[i]);
  }
}

// NOLINTBEGIN(bugprone-reserved-identifier,cert-dcl37-c,misc-use-internal-linkage,readability-identifier-naming)
[[noreturn]] void __gnat_last_chance_handler(const char* msg, int line);

[[noreturn]] void __gnat_last_chance_handler(const char* msg, int line) {
  (void)line;
  static const char PANIC_PREFIX[] =
      "\n[FATAL] GNAT Last Chance Handler invoked: ";
  static const char PANIC_SUFFIX[] = " | Halting.\n";
  pl011_puts_bounded(PANIC_PREFIX, sizeof(PANIC_PREFIX) - 1U);
  if (msg != nullptr) {
    pl011_puts_bounded(msg, PANIC_DETAIL_MAX_LEN);
  }
  pl011_puts_bounded(PANIC_SUFFIX, sizeof(PANIC_SUFFIX) - 1U);
  qemu_exit(1);
}
// NOLINTEND(bugprone-reserved-identifier,cert-dcl37-c,misc-use-internal-linkage,readability-identifier-naming)
