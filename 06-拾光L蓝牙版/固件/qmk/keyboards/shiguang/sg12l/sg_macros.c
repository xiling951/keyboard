// SPDX-License-Identifier: GPL-2.0-or-later
#include QMK_KEYBOARD_H
#include "dynamic_keymap.h"
#include "via.h"
#include "sg_priv.h"
#include "sg_macro_engine.h"
#include "sg_wire.h"

static sg_macro_t player;
// Factory defaults are reconstructed shortcuts. This is the exact VIA v11+
// macro wire format emitted by the official app for VIA/Factory.layout.json.
// Use ordinary QMK keycodes, and expose all actions to VIA for editing.
#define COMBO(mod,key) 1,SG_DOWN,mod, 1,SG_DOWN,key, 1,SG_UP,key, 1,SG_UP,mod, 0
#define SINGLE(key) 1,SG_TAP,key, 0
static uint8_t sg_defaults[]={
    COMBO(KC_LCTL,KC_C), COMBO(KC_LCTL,KC_A), COMBO(KC_LCTL,KC_F), SINGLE(KC_F3),
    COMBO(KC_LCTL,KC_LEFT), COMBO(KC_LCTL,KC_RGHT), SINGLE(KC_HOME), SINGLE(KC_END),
    COMBO(KC_LCTL,KC_HOME), COMBO(KC_LCTL,KC_END), COMBO(KC_LSFT,KC_F3),
    0,0,0,0,0
};
#undef COMBO
#undef SINGLE
_Static_assert(sizeof sg_defaults==121,"VIA factory macro table");
static bool needs_defaults;
void via_init_kb(void){
    // Called by QMK before it clears invalid VIA data. Never reseed a valid
    // but empty user layout: clearing a macro is a meaningful edit.
    needs_defaults=!via_eeprom_is_valid();
}
void sg_macro_init(void){
    if(!needs_defaults)return;
    needs_defaults=false;
    uint16_t n=dynamic_keymap_macro_get_buffer_size();
    if(n<=sizeof sg_defaults)return;
    via_eeprom_set_valid(false);
    uint8_t marker=0xff;
    dynamic_keymap_macro_set_buffer(n-1,1,&marker);
    dynamic_keymap_macro_set_buffer(0,sizeof sg_defaults,sg_defaults);
    marker=0;
    dynamic_keymap_macro_set_buffer(n-1,1,&marker);
    via_eeprom_set_valid(true);
}
void eeconfig_init_kb(void){
    // The core calls this after eeconfig_init_via during a factory reset.
    eeconfig_update_kb(0);
    eeconfig_init_user();
    needs_defaults=true;
    sg_macro_init();
}
static uint8_t read_byte(uint16_t at){
    uint8_t v=0;
    dynamic_keymap_macro_get_buffer(at,1,&v);return v;
}
void sg_macro_cancel(void){
    if(!player.active)return;
    player.active=false;
    for(int i=1;i<256;i++)if(player.down[i>>3]&(1u<<(i&7)))unregister_code(i);
    memset(player.down,0,sizeof player.down);
}
void sg_macro_start(uint8_t id){
    sg_macro_cancel();
    if(!sg_macro_locate(&player,id,dynamic_keymap_macro_get_buffer_size(),read_byte))return;
    sg_macro_t check=player;
    while(check.pos<check.end){
        if(sg_macro_decode(&check,read_byte).type==SG_BAD){sg_indicate(SG_LED_WARN);return;}
    }
    player.active=true;player.due=timer_read32();
}
void sg_macro_task(void){
    if(!player.active)return;
    if(!sg_ready()||sg_locked()){sg_macro_cancel();return;}
    if(!sg_due(timer_read32(),player.due))return;
    sg_op_t op=sg_macro_decode(&player,read_byte);
    uint8_t v=op.value;
    switch(op.type){
        case SG_TAP: tap_code(v);break;
        case SG_DOWN: player.down[v>>3]|=1u<<(v&7);register_code(v);break;
        case SG_UP: player.down[v>>3]&=~(1u<<(v&7));unregister_code(v);break;
        case SG_ASCII: send_char((char)v);break;
        case SG_DELAY: player.due=timer_read32()+op.value;return;
        default:sg_macro_cancel();return;
    }
    player.due=timer_read32()+6;
}
