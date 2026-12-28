// SPDX-License-Identifier: GPL-2.0-or-later
#include QMK_KEYBOARD_H
#include "sg_priv.h"

// EC11E15244G1: 30 detents per 15 quadrature cycles. Accept two adjacent
// net edges per detent. Contact bounce reverses its own increment.
// A two-bit jump is ambiguous, so discard partial progress instead of guessing.
static const pin_t ab_a[]=ENCODER_A_PINS,ab_b[]=ENCODER_B_PINS;
static const int8_t delta[16]={0,-1,1,0, 1,0,0,-1, -1,0,0,1, 0,1,-1,0};
static uint8_t previous[4];
static int8_t progress[4];
static bool stopped;
static uint8_t phase(int i){
    return (!!gpio_read_pin(ab_a[i]))|((!!gpio_read_pin(ab_b[i]))<<1);
}
void sg_rotary_suspend(bool suspend){
    stopped=true;
    for(int i=0;i<4;i++){
        gpio_set_pin_input(ab_a[i]);
        gpio_set_pin_input(ab_b[i]); // no internal pullups
    }
    if(suspend){
        gpio_write_pin_low(B8);
        gpio_write_pin_low(B9);
        return;
    }
    // Set ODR before MODER to avoid a transient at power-up.
    gpio_write_pin_high(B8);gpio_write_pin_high(B9);
    gpio_set_pin_output(B8);gpio_set_pin_output(B9);
    wait_us(500);
    for(int i=0;i<4;i++){
        previous[i]=phase(i);
        progress[i]=0;
    }
    stopped=false;
}
void encoder_driver_init(void){sg_rotary_suspend(false);}
void encoder_driver_task(void){
    if(stopped)return;
    bool ignore=sg_locked();
    for(int i=0;i<4;i++){
        uint8_t old=previous[i],current=phase(i);
        previous[i]=current;
        if(ignore || (old^current)==3){
            progress[i]=0;
            continue;
        }
        progress[i]+=delta[(old<<2)|current];
        if(progress[i]==2 || progress[i]==-2){
            bool direction=(progress[i]<0)^!!(sg_flip()&(1u<<i));
            encoder_queue_event(i,direction);
            progress[i]=0;
        }
    }
}
