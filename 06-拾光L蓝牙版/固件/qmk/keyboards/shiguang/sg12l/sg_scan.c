// SPDX-License-Identifier: GPL-2.0-or-later
#include QMK_KEYBOARD_H
#include <hal.h>
#include "sg_keys.h"
#include "sg_priv.h"
#include "ws2812.h"

static const pin_t rows[]=MATRIX_ROW_PINS;
static const pin_t cols[]=MATRIX_COL_PINS;
static sg_keys_t buttons;
static bool blocked=true, first=true, pairing, sleeping;
static uint32_t pressed_since,quiet_since;
static uint8_t gesture;

// HSI48 is selected in mcuconf.h. ST RM0091: reset CFGR selects USB SOF,
// 1 kHz, reload=47999. The factory trim remains available without a USB host.
void board_init(void) {
    RCC->APB1ENR |= RCC_APB1ENR_CRSEN;
    (void)RCC->APB1ENR;
    CRS->CR |= CRS_CR_AUTOTRIMEN | CRS_CR_CEN;
}
void matrix_init_custom(void){
    for(int i=0;i<4;i++){
        gpio_set_pin_input(cols[i]); // permanent 3.3 k pullups
        gpio_set_pin_input(rows[i]); // high impedance unless scanning this row
    }
}
void sg_block_until_release(void){
    blocked=true;quiet_since=timer_read32();
    memset(&buttons,0,sizeof buttons);
}
void sg_io_suspend(bool suspend){
    sleeping=suspend;
    pairing=false;gesture=0;
    matrix_init_custom();
    sg_block_until_release();
    sg_rotary_suspend(suspend);
    if(suspend){
        ws2812_set_color_all(0,0,0);ws2812_flush();
        wait_ms(4); // at least two complete 32-pixel DMA frames
        gpio_write_pin_low(A7);gpio_set_pin_output(A7);
    }else{
        palSetLineMode(A7,PAL_MODE_ALTERNATE(1)|PAL_OUTPUT_TYPE_PUSHPULL|PAL_OUTPUT_SPEED_HIGHEST|PAL_PUPDR_FLOATING);
    }
}
bool sg_locked(void){return sleeping || blocked || pairing;}
bool matrix_scan_custom(matrix_row_t current[]){
    matrix_row_t next[4]={0};
    if(sleeping){
        bool changed=memcmp(next,current,sizeof next)!=0;
        memcpy(current,next,sizeof next);
        return changed;
    }
    for(int i=0;i<4;i++){
        gpio_write_pin_low(rows[i]);gpio_set_pin_output(rows[i]);
        wait_us(8);
        for(int j=0;j<4;j++)if(!gpio_read_pin(cols[j]))next[i]|=1u<<j;
        gpio_set_pin_input(rows[i]);wait_us(5);
    }
    uint32_t now=timer_read32();
    bool keys=next[0]||next[1]||next[2];
    if(first){
        first=false;pressed_since=quiet_since=now;
        pairing=!keys && next[3]==15;
    }
    // Hold all four push switches from a cold start to arm one pairing window.
    // This cannot be entered by holding an ordinary two-button gesture.
    if(pairing){
        if(keys||next[3]!=15)pairing=false;
        else if(now-pressed_since>=6000){pairing=false;gesture=SG_KEY_PAIR;}
    }
    if(blocked){
        if(keys||next[3])quiet_since=now;
        if(now-quiet_since>=40)blocked=false;
        memset(next,0,sizeof next);
    }else{
        uint8_t cmd=0;
        next[3]=sg_keys(&buttons,next[3],now,keys,&cmd);
        if(cmd)gesture=cmd;
    }
    bool changed=memcmp(next,current,sizeof next)!=0;
    memcpy(current,next,sizeof next);
    return changed;
}
void housekeeping_task_kb(void){
    uint8_t cmd=gesture;gesture=0;
    if(cmd==SG_KEY_SWITCH)sg_select(!sg_radio_selected());
    if(cmd==SG_KEY_LAYER)sg_next_layer();
    if(cmd==SG_KEY_PAIR)sg_pair();
    sg_macro_task();
}
bool process_record_kb(uint16_t code, keyrecord_t *record){
    if(record->event.pressed){
        if(sg_locked() || gesture)return false;
        if(code==OU_BT||code==OU_USB||code==OU_AUTO||code==OU_NEXT||code==OU_PREV){
            sg_select((code==OU_BT)||((code==OU_NEXT||code==OU_PREV)&&!sg_radio_selected()));
            return false;
        }
        if(code==OU_NONE||code==QK_OUTPUT_2P4GHZ)return false;
        if(code>=QK_MACRO&&code<=QK_MACRO_MAX){
            if(sg_ready())sg_macro_start(code-QK_MACRO);
            return false;
        }
        // A physical input always wins over a running user macro.
        sg_macro_cancel();
    }
    return process_record_user(code,record);
}
