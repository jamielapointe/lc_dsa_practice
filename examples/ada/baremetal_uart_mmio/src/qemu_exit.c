#include "qemu_exit.h"

#include <stdint.h>

[[noreturn]] void qemu_exit(int status) {
#ifdef __aarch64__
  struct {
    uint64_t reason;
    uint64_t exit_code;
  } param_block = {
      .reason = 0x20026ULL,
      .exit_code = (uint64_t)(uint32_t)status,
  };

  register uint64_t x0 __asm__("x0") = 0x18ULL;
  register uint64_t x1 __asm__("x1") = (uint64_t)(uintptr_t)&param_block;

  __asm__ volatile("hlt #0xf000" : "+r"(x0), "+r"(x1) : : "memory");

  register uint64_t psci_fn __asm__("x0") = 0x84000008ULL;
  __asm__ volatile("hvc #0" : "+r"(psci_fn) : : "memory");

  for (;;) {
    __asm__ volatile("wfe");
  }
#else
  (void)status;
  for (;;) {
  }
#endif
}
