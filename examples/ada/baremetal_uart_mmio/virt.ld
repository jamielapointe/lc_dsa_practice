/*
 * QEMU ARM64 (virt) Bare-Metal Linker Script
 * Memory Base: 0x4000_0000 (DRAM start)
 * Load Origin: 0x4008_0000 (Offset 512KB to avoid QEMU Device Tree Blob collision)
 * UART0: 0x0900_0000 (ARM PrimeCell PL011)
 */

ENTRY(_start)

MEMORY
{
    RAM (rwx) : ORIGIN = 0x40080000, LENGTH = 128M
}

PHDRS
{
    text   PT_LOAD FLAGS(5); /* PF_R | PF_X (0x4 | 0x1 = 0x5) */
    rodata PT_LOAD FLAGS(4); /* PF_R        (0x4)             */
    data   PT_LOAD FLAGS(6); /* PF_R | PF_W (0x4 | 0x2 = 0x6) */
}

SECTIONS
{
    .text.boot : {
        KEEP(*(.text.boot))
    } > RAM :text

    .text : ALIGN(8) {
        *(.text .text.*)
    } > RAM :text

    .rodata : ALIGN(4096) {
        *(.rodata .rodata.*)
    } > RAM :rodata

    .data : ALIGN(4096) {
        *(.data .data.*)
    } > RAM :data

    .bss (NOLOAD) : ALIGN(16) {
        __bss_start = .;
        *(.bss .bss.*)
        *(COMMON)
        . = ALIGN(8);
        __bss_end = .;
    } > RAM :data

    .stack (NOLOAD) : ALIGN(16) {
        . += 0x10000; /* 64 KB kernel stack */
        _stack_top = .;
        __stack_top = .;
    } > RAM :data

    /DISCARD/ : {
        *(.eh_frame)
        *(.eh_frame_hdr)
        *(.note*)
        *(.comment)
    }
}
