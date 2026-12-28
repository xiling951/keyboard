// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <stdint.h>
#include <stdbool.h>
bool sg_radio_selected(void);
bool sg_power_ready(void);
bool sg_ready(void);
void sg_select(bool wireless);
void sg_pair(void);
void sg_colors_init(void);
void sg_indicate(uint8_t code);
uint8_t sg_radio_state(void);
void sg_macro_cancel(void);
void sg_macro_init(void);
void sg_macro_task(void);
void sg_macro_start(uint8_t id);
void sg_block_until_release(void);
void sg_next_layer(void);
bool sg_locked(void);
uint8_t sg_flip(void);
void sg_rotary_suspend(bool suspend);
void sg_io_suspend(bool suspend);
void sg_stop_usb(void);
enum { SG_LED_USB=4,SG_LED_BLE,SG_LED_PAIR,SG_LED_WARN,SG_LED_TEST };
