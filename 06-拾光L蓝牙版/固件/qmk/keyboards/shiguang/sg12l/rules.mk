# SPDX-License-Identifier: GPL-2.0-or-later
CUSTOM_MATRIX = lite
DEBOUNCE_TYPE = sym_defer_pk
BLUETOOTH_ENABLE = yes
BLUETOOTH_DRIVER = custom
UART_DRIVER_REQUIRED = yes
EEPROM_DRIVER = wear_leveling
WEAR_LEVELING_DRIVER = embedded_flash
RGB_MATRIX_ENABLE = yes
RGB_MATRIX_DRIVER = custom
WS2812_DRIVER_REQUIRED = yes
WS2812_DRIVER = pwm
LTO_ENABLE = no
SRC += sg_scan.c sg_link.c sg_color.c sg_macros.c sg_rotary.c sg_stop.c
