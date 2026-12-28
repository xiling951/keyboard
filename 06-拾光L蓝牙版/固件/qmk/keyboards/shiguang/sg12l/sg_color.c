// SPDX-License-Identifier: GPL-2.0-or-later
#include QMK_KEYBOARD_H
#include "rgb_matrix_drivers.h"
#include "via.h"
#include "ws2812.h"
#include "usb_device_state.h"
#include "sg_priv.h"
#include "sg_wire.h"

// Matrix lookup -> serial index (0 based). Artwork reference numbers are 1 based.
static const uint8_t labels[24]={4,3,2,6,7,8,12,11,10,9,5,1,13,14,15,16,17,18,19,20,21,22,23,24};
led_config_t g_led_config={
    {{11,2,1,0},{10,3,4,5},{9,8,7,6},{15,16,19,18}},
    {{124,3},{90,3},{56,3},{56,16},{90,16},{124,16},
     {124,29},{90,29},{56,29},{22,29},{22,16},{22,3},
     {14,1},{73,1},{131,1},{168,26},{200,26},{215,47},
     {203,54},{170,54},{159,56},{146,34},{97,38},{38,36}},
    {4,4,4,4,4,4,4,4,4,4,4,4,2,2,2,4,4,2,4,4,2,2,2,2}
};
typedef struct {
    uint8_t tag[2],individual,extension,flip;
    uint8_t hsv[24][3];
    uint8_t spare;
    uint8_t crc[2];
} lighting_t;
_Static_assert(sizeof(lighting_t)==VIA_EEPROM_CUSTOM_CONFIG_SIZE,"VIA custom data");
static lighting_t settings;
static rgb_t buffer[24];
static uint8_t indication;
static uint32_t until;
void sg_colors_init(void){
    via_read_custom_config(&settings,0,sizeof settings);
    if(memcmp(settings.tag,"L1",2) || settings.extension>8 || settings.individual>1 ||
       sg_u16(settings.crc)!=sg_crc((const uint8_t*)&settings,sizeof settings-2)){
        memset(&settings,0,sizeof settings);memcpy(settings.tag,"L1",2);
        for(int i=0;i<24;i++){
            settings.hsv[i][0]=i==11?244:i<12?23:132;
            settings.hsv[i][1]=i<12?110:184;
            settings.hsv[i][2]=255;
        }
    }
}
uint8_t sg_flip(void){return settings.flip;}
void sg_indicate(uint8_t code){indication=code;until=timer_read32()+940;}
static void set_one(int i,uint8_t r,uint8_t g,uint8_t b){
    if((unsigned)i<24)buffer[i]=(rgb_t){r,g,b};
}
static void set_all(uint8_t r,uint8_t g,uint8_t b){
    for(int i=0;i<24;i++)set_one(i,r,g,b);
}
static void flush(void){
    uint32_t now=timer_read32();
    bool usb=usb_device_state_get_configure_state()==USB_DEVICE_STATE_CONFIGURED;
    bool lit=sg_power_ready() && rgb_matrix_is_enabled() && rgb_matrix_get_val()!=0 && (usb||sg_radio_selected());
    bool notice=until && !sg_due(now,until);
    // Bound *every* effect including indicators. 24 * 10 = 240 maximum sum
    // per channel. A configured J4 extension shares the same budget.
    uint8_t limit=(usb?(sg_radio_selected()?96:144):240)/(24+settings.extension);
    for(int i=0;i<32;i++){
        rgb_t v=buffer[i<24?i:12+(i-24)];
        if(settings.individual){
            const uint8_t *h=settings.hsv[labels[i<24?i:12+(i-24)]-1];
            v=hsv_to_rgb((hsv_t){h[0],h[1],(uint8_t)(((uint16_t)h[2]*rgb_matrix_get_val()+127)/255)});
        }
        if(notice && i>=12 && i<=15){
            if(indication<=3)v=(i==12+indication)?(rgb_t){255,255,255}:(rgb_t){0,0,0};
            else if(indication==SG_LED_BLE)v=(rgb_t){24,90,255};
            else if(indication==SG_LED_USB)v=(rgb_t){0,255,68};
            else if(indication==SG_LED_PAIR)v=(rgb_t){218,32,255};
            else v=(rgb_t){255,36,0};
        }else if(i==20&&sg_radio_selected()&&!sg_ready()){
            v=(now/450)%2?(rgb_t){0,64,192}:(rgb_t){0,0,0};
        }
        if(!lit||i>=24+settings.extension)v=(rgb_t){0,0,0};
        ws2812_set_color(i,(v.r*limit+127)/255,(v.g*limit+127)/255,(v.b*limit+127)/255);
    }
    ws2812_flush();
}
const rgb_matrix_driver_t rgb_matrix_driver={.init=ws2812_init,.flush=flush,.set_color=set_one,.set_color_all=set_all};

void via_custom_value_command_kb(uint8_t *b,uint8_t length){
    if(length!=32 || b[1]!=8){b[0]=id_unhandled;return;}
    uint8_t op=b[0],id=b[2];
    if(op==id_custom_save){
        sg_put16(settings.crc,sg_crc((uint8_t*)&settings,sizeof settings-2));
        via_update_custom_config(&settings,0,sizeof settings);return;
    }
    bool write=op==id_custom_set_value;
    if(!write && op!=id_custom_get_value){b[0]=id_unhandled;return;}
    if(id==1){
        if(write)settings.individual=(b[3]!=0);
        b[3]=settings.individual;
    }else if(id==2){
        if(write && b[3]>8){b[0]=id_unhandled;return;}
        if(write)settings.extension=b[3];
        b[3]=settings.extension;
    }else if(id>=3&&id<=6){
        uint8_t mask=1u<<(id-3);
        if(write)settings.flip=b[3]?settings.flip|mask:settings.flip&~mask;
        b[3]=(settings.flip&mask)?1:0;
    }else if(id>=10&&id<34){
        uint8_t *h=settings.hsv[id-10];
        if(write){h[0]=b[3];h[1]=b[4];}
        b[3]=h[0];b[4]=h[1];
    }else if(id>=34&&id<58){
        if(write)settings.hsv[id-34][2]=b[3];
        b[3]=settings.hsv[id-34][2];
    }else if(id==60&&!write){
        b[3]=sg_radio_state();b[4]=get_highest_layer(layer_state);b[5]=sg_radio_selected();
    }else b[0]=id_unhandled;
}
bool via_command_kb(uint8_t *b,uint8_t len){
    // Stop the current macro before the first write touching a VIA table.
    if(len==32 && (b[0]==id_dynamic_keymap_macro_set_buffer || b[0]==id_dynamic_keymap_macro_reset ||
                    b[0]==id_dynamic_keymap_set_buffer || b[0]==id_dynamic_keymap_set_keycode ||
                    b[0]==id_dynamic_keymap_reset || b[0]==id_eeprom_reset))sg_macro_cancel();
    return false;
}
