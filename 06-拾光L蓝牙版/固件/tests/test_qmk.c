// SPDX-License-Identifier: GPL-2.0-or-later
// Host-only runtime. No actual QMK sources are replaced in the embedded build.
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <assert.h>
#define QMK_KEYBOARD_H "hal.h"
#define MATRIX_ROW_PINS {0,1,2,3}
#define MATRIX_COL_PINS {4,5,6,7}
#define ENCODER_A_PINS {8,10,12,14}
#define ENCODER_B_PINS {9,11,13,15}
#define VIA_EEPROM_CUSTOM_CONFIG_SIZE 80
enum { USB_DEVICE_STATE_INIT=1,USB_DEVICE_STATE_CONFIGURED,USB_DEVICE_STATE_SUSPEND,
       OU_BT,OU_USB,OU_AUTO,OU_NEXT,OU_PREV,OU_NONE,QK_OUTPUT_2P4GHZ,
       QK_MACRO=0x7700,QK_MACRO_MAX=0x771f };
enum { CONNECTION_HOST_USB=2,CONNECTION_HOST_BLUETOOTH=3 };
enum { KC_A=4,KC_C=6,KC_F=9,KC_F3=60,KC_HOME=74,KC_END=77,KC_RGHT=79,KC_LEFT=80,KC_LCTL=224,KC_LSFT=225 };
enum { RCC_APB1ENR_CRSEN=1, CRS_CR_AUTOTRIMEN=2,CRS_CR_CEN=4 };
enum { id_custom_set_value=7,id_custom_get_value=8,id_custom_save=9,id_eeprom_reset=10,
       id_dynamic_keymap_set_keycode=5, id_dynamic_keymap_reset=6,
       id_dynamic_keymap_macro_set_buffer=15,id_dynamic_keymap_macro_reset=16,
       id_dynamic_keymap_set_buffer=19,id_unhandled=255 };
typedef uint8_t pin_t;
typedef uint8_t matrix_row_t;
typedef struct {struct {bool pressed;} event;} keyrecord_t;
typedef struct {uint8_t mods,keys[6];}report_keyboard_t;
typedef struct {uint8_t buttons;int8_t x,y,v,h;}report_mouse_t;
typedef struct {void (*send_raw_hid)(uint8_t*,uint8_t);}host_driver_t;
typedef struct {uint8_t r,g,b;}rgb_t;
typedef struct {uint8_t h,s,v;}hsv_t;
typedef struct {uint8_t rows[4][4],coords[24][2],flags[24];}led_config_t;
typedef struct {void(*init)(void);void(*set_color)(int,uint8_t,uint8_t,uint8_t);
    void(*set_color_all)(uint8_t,uint8_t,uint8_t);void(*flush)(void);}rgb_matrix_driver_t;
enum { B8=16,B9=17,A7=18,PAL_OUTPUT_TYPE_PUSHPULL=2,PAL_OUTPUT_SPEED_HIGHEST=4,
       PAL_PUPDR_FLOATING=8,RCC_APB1ENR_PWREN=8,EXTI_IMR_MR18=1<<18,PWR_CR_PDDS=2,
       PWR_CR_LPDS=1,SCB_SCR_SLEEPDEEP_Msk=4,USB_CNTR_FSUSP=8,USB_CNTR_LPMODE=4,
       USB_ISTR_WKUP=4,USB_ISTR_RESET=8,RCC_CR2_HSI48ON=1,RCC_CR2_HSI48RDY=2,
       RCC_CFGR_SW=3,RCC_CFGR_SW_HSI48=3,RCC_CFGR_SWS=12,RCC_CFGR_SWS_HSI48=12 };
#define PAL_MODE_ALTERNATE(i) (i)
static struct {uint32_t APB1ENR,CR,CR2,CFGR,SCR,IMR,CNTR,ISTR;} regs,pwr;
#define RCC (&regs)
#define CRS (&regs)
#define PWR (&pwr)
#define USB (&regs)
#define SCB (&regs)
#define EXTI (&regs)
static int locked,stopCycles,skipped,driveCount;
static bool output[19],levels[19],sampled;
static uint8_t rotation[4][2];
static bool encoder_queue_event(int i,bool cw){rotation[i][cw]++;return true;}
static void chSysLock(void){assert(!locked);locked=1;}
static void chSysUnlock(void){assert(locked);locked=0;}
static void __DSB(void){}
static void __ISB(void){}
static void NVIC_SystemReset(void){abort();}
static void __WFI(void){
    assert(locked&&(regs.SCR&4)&&(regs.IMR&EXTI_IMR_MR18));
    assert((regs.CNTR&4)&&(pwr.CR&1)&&!(pwr.CR&2));
    assert(!levels[B8]&&!levels[B9]&&output[A7]&&!levels[A7]);
    for(int i=0;i<16;i++)assert(!output[i]);
    regs.CR2=2;regs.CFGR=12;stopCycles++;
}
static uint32_t nowms,stored;
static uint8_t layer_state,host,usbstate=USB_DEVICE_STATE_CONFIGURED;
static bool rgb_on=true;
static uint8_t physical[4],pins[16],leds[32][3],nv[96],macros[1024],out[256],inq[64];
static unsigned activeRow,emitted,up,down,lastRaw,txCount,rxlen,rxpos,clearCount;
static uint8_t tx[16];
static bool validEE;
static unsigned writes;
bool via_eeprom_is_valid(void){return validEE;}
void via_eeprom_set_valid(bool flag){validEE=flag;}
void eeconfig_init_user(void){}
void dynamic_keymap_macro_set_buffer(unsigned offset,unsigned n,uint8_t *p){
    assert(offset+n<=sizeof macros&&!validEE);
    if(!offset)assert(macros[sizeof macros-1]==255);
    memcpy(macros+offset,p,n);
    writes++;
}
uint32_t timer_read32(void){return nowms;}
void wait_us(int n){if(n>=500&&levels[B8]&&levels[B9])sampled=true;}
void wait_ms(int n){nowms+=n;}
void gpio_write_pin_low(unsigned pin){levels[pin]=false;if(pin==B8||pin==B9)sampled=false;}
void gpio_write_pin_high(unsigned pin){levels[pin]=true;}
void gpio_set_pin_output(unsigned pin){
    if(pin==B8||pin==B9)assert(levels[pin]);
    if(pin<4){activeRow=pin;driveCount++;}
    output[pin]=true;
}
void gpio_set_pin_input(unsigned pin){output[pin]=false;}
void palSetLineMode(unsigned pin,unsigned mode){assert(pin==A7&&mode==15);output[A7]=false;}
bool gpio_read_pin(unsigned pin){
    if(pin>=8){assert(sampled&&levels[B8]&&levels[B9]);return pins[pin];}
    assert(activeRow<4 && pin>=4);return !(physical[activeRow]&(1u<<(pin-4)));
}
void clear_keyboard(void){clearCount++;}
int get_highest_layer(int n){return n;}
void layer_move(int n){layer_state=n;}
void eeconfig_update_kb(uint32_t v){stored=v;}
uint32_t eeconfig_read_kb(void){return stored;}
void keyboard_post_init_user(void){}
bool process_record_user(uint16_t c,keyrecord_t *r){return true;}
void register_code(uint8_t v){down++;out[emitted++]=v;}
void unregister_code(uint8_t v){up++;}
void tap_code(uint8_t v){out[emitted++]=v;}
void send_char(char c){out[emitted++]=c;}
void dynamic_keymap_macro_get_buffer(unsigned at,unsigned n,uint8_t *p){
    assert(at+n<=sizeof macros);memcpy(p,macros+at,n);
}
uint16_t dynamic_keymap_macro_get_buffer_size(void){return sizeof macros;}
void via_read_custom_config(void *p,int at,int n){memcpy(p,nv+at,n);}
void via_update_custom_config(void *p,int at,int n){memcpy(nv+at,p,n);}
int usb_device_state_get_configure_state(void){return usbstate;}
void connection_set_host_noeeprom(int mode){host=mode;}
void raw_out(uint8_t *p,uint8_t n){lastRaw=n;}
host_driver_t *host_get_driver(void){static host_driver_t d={raw_out};return &d;}
void host_consumer_send(int n){}
void host_system_send(int n){}
void host_mouse_send(report_mouse_t *r){assert(!r->v&&!r->h&&!r->buttons);}
void uart_init(unsigned n){assert(n==115200);}
bool uart_available(void){return rxpos<rxlen;}
uint8_t uart_read(void){return inq[rxpos++];}
void uart_transmit(const uint8_t *p,int n){assert(n==16);memcpy(tx,p,n);txCount++;}
bool rgb_matrix_is_enabled(void){return rgb_on;}
uint8_t rgb_matrix_get_val(void){return 255;}
rgb_t hsv_to_rgb(hsv_t c){return (rgb_t){c.v,c.v,c.v};}
void ws2812_init(void){}
void ws2812_set_color(int n,uint8_t r,uint8_t g,uint8_t b){
    assert(n<32);leds[n][0]=r;leds[n][1]=g;leds[n][2]=b;
}
void ws2812_flush(void){}
void ws2812_set_color_all(uint8_t r,uint8_t g,uint8_t b){
    for(int i=0;i<32;i++)ws2812_set_color(i,r,g,b);
}
#include "sg_stop.c"
#include "sg_rotary.c"
#include "sg_scan.c"
#include "sg_macros.c"
#include "sg_link.c"
#include "sg_color.c"

static void ack(uint8_t flags,uint16_t epoch){
    sg_frame_t r;
    uint8_t data[8]={flags,15,2,tx[2],1};
    sg_build(&r,SG_REPLY,tx[3],epoch,data);
    memcpy(inq,r.v,16);rxlen=16;rxpos=0;bluetooth_task();
}
static void edges(void){
    sg_keys_t s={0};
    uint8_t cmd;int controls=0;
    for(unsigned t=0;t<1550;t++){
        uint8_t r=(t<2||t==4?0:1)|(t>=68?8:0);
        if(t>1350)r=(t<1400?8:0);
        assert(sg_keys(&s,r,t,false,&cmd)==0);
        if(cmd){assert(cmd==SG_KEY_SWITCH);controls++;}
    }
    assert(controls==1);
    for(unsigned p=0;p<4;p++){
        memset(&s,0,sizeof s);int presses=0;uint8_t old=0;
        for(unsigned t=0;t<800;t++){
            uint8_t r=((t>=10&&t<=50)||(t>=200&&t<660))?(1u<<p):0;
            uint8_t result=sg_keys(&s,r,t,false,&cmd);
            if(t>365 && t<650)assert(result==(1u<<p));
            if(!old && result)presses++;
            assert(!cmd);old=result;
        }
        assert(presses==2);
    }
    memset(&s,0,sizeof s);
    controls=0;
    for(unsigned t=0;t<2200;t++){
        uint8_t r=t<1300?6:0;
        assert(!sg_keys(&s,r,t+0xfffffc00u,false,&cmd));
        if(cmd){assert(cmd==SG_KEY_LAYER);controls++;}
    }
    assert(controls==1);
    memset(&s,0,sizeof s);
    for(unsigned t=0;t<500;t++){assert(!sg_keys(&s,t<230?9:0,t,false,&cmd));assert(!cmd);}
    memset(&s,0,sizeof s);
    for(unsigned t=0;t<1700;t++){
        uint8_t pair=(t<1350?1:0)|(t>220&&t<1500?8:0);
        uint8_t result=sg_keys(&s,pair,t,false,&cmd);
        assert(!(result&8)&&!cmd);
        if(t>200&&t<1350)assert(result==1);
    }
    puts("PASS - taps/holds, debounce, switch/layer chords, early release, late Delete suppression, 32-bit wrap");
}
static void matrix(void){
    uint8_t values[4]={0};
    physical[3]=8;
    for(nowms=0;nowms<150;nowms++){matrix_scan_custom(values);assert(!values[3]);}
    physical[3]=0;
    for(;nowms<250;nowms++){matrix_scan_custom(values);assert(!values[3]);}
    for(int k=0;k<4096;k++){
        for(int j=0;j<3;j++)physical[j]=(k>>(j*4))&15;
        matrix_scan_custom(values);assert(!memcmp(physical,values,3));nowms++;
    }
    memset(physical,0,sizeof physical);
    puts("PASS - boot-held Delete suppressed, 4096 mechanical switch states");
}
static void factory(void){
    validEE=false;
    via_init_kb();
    keyboard_post_init_kb();
    assert(writes==3&&validEE&&!memcmp(macros,sg_defaults,121));
    const uint8_t expected[11][2]={{224,6},{224,4},{224,9},{0,60},{224,80},{224,79},
        {0,74},{0,77},{224,74},{224,77},{225,60}};
    for(int i=0;i<16;i++){
        emitted=up=down=0;
        keyrecord_t pressed={{true}};
        assert(!process_record_kb(QK_MACRO+i,&pressed));
        for(int j=0;j<8;j++){sg_macro_task();nowms+=8;}
        assert(!player.active&&down==up);
        if(i<11){
            assert(emitted==(expected[i][0]?2:1));
            if(expected[i][0])assert(out[0]==expected[i][0]);
            assert(out[emitted-1]==expected[i][1]);
        }else assert(!emitted);
    }
    memset(macros,0,sizeof macros);
    via_init_kb();keyboard_post_init_kb();
    assert(writes==3&&!macros[0]); // empty by user choice stays empty
    eeconfig_init_kb();assert(writes==6&&validEE&&!memcmp(macros,sg_defaults,121));
    via_init_kb();keyboard_post_init_kb();assert(writes==6);
    memset(macros,0,sizeof macros);
    writes=down=up=emitted=0;
    puts("PASS - factory M0..M10 action and release, M11..M15 empty, no reseed on ordinary boot, explicit reset");
}
static void play(void){
    emitted=0;
    for(unsigned i=0;i<16;i++)macros[2*i]='A'+i;
    keyrecord_t press={{true}};
    for(unsigned i=0;i<16;i++){
        assert(!process_record_kb(QK_MACRO+i,&press));
        sg_macro_task();nowms+=20;sg_macro_task();
    }
    assert(emitted==16&&!memcmp(out,"ABCDEFGHIJKLMNOP",16));
    memset(macros,0,sizeof macros);
    uint8_t combo[]={1,2,0xe0,1,4,'7','5','|',1,1,6,1,3,0xe0};
    memcpy(macros,combo,sizeof combo);emitted=up=down=0;
    sg_macro_start(0);sg_macro_task();nowms+=9;sg_macro_task();
    nowms+=74;sg_macro_task();assert(emitted==1&&!up);
    nowms+=1;sg_macro_task();assert(out[1]==6);
    nowms+=10;sg_macro_task();assert(up==1&&down==1);
    nowms+=10;sg_macro_task();assert(!player.active);
    macros[sizeof macros-1]=255;
    sg_macro_start(0);assert(!player.active);
    macros[sizeof macros-1]=0;
    sg_macro_start(0);sg_macro_task();sg_macro_cancel();assert(up==2);
    memset(macros,0,sizeof macros);macros[0]=macros[1]=1;
    sg_macro_start(0);assert(!player.active);
    puts("PASS - received ABCDEFGHIJKLMNOP, 16 distinct VIA slots, delays, release and interrupted writes");
}
static void colors(void){
    until=0;
    set_all(255,255,255);
    uint8_t b[32]={7,8,2,0};
    for(int n=0;n<=8;n++){
        b[3]=n;via_custom_value_command_kb(b,32);flush();
        unsigned sum=0;for(int i=0;i<32;i++){
            assert(leds[i][0]==(i<24+n?144/(24+n):0));
            sum+=leds[i][0];
        }
        assert(sum<=144);
    }
    b[2]=3;b[3]=1;via_custom_value_command_kb(b,32);b[0]=9;via_custom_value_command_kb(b,32);
    memset(&settings,0,sizeof settings);sg_colors_init();assert(settings.extension==8&&settings.flip==1);
    assert(sg_flip()==1);
    nv[3]^=0x77;sg_colors_init();assert(!settings.extension&&!settings.flip);
    usbstate=USB_DEVICE_STATE_SUSPEND;flush();for(unsigned i=0;i<32;i++)assert(!leds[i][1]);
    usbstate=USB_DEVICE_STATE_CONFIGURED;
    puts("PASS - all J4 lengths, physical PWM limit, suspend black, flip persistence and CRC fallback");
}
static void step(int i,int value){
    pins[8+i*2]=value&1;pins[9+i*2]=value>>1;
    encoder_driver_task();
}
static void rotary(void){
    for(int i=0;i<4;i++){
        // Back-and-forth chatter on each contact; one net detent in each direction.
        step(i,1);step(i,0);step(i,1);step(i,3);step(i,1);step(i,3);
        assert(rotation[i][1]==1&&!rotation[i][0]);
        step(i,1);step(i,0);
        assert(rotation[i][0]==1&&rotation[i][1]==1);
        settings.flip=1<<i;
        step(i,1);step(i,3);step(i,2);step(i,0);
        assert(rotation[i][0]==3&&rotation[i][1]==1);
        settings.flip=0;
        step(i,3);step(i,0);
        assert(rotation[i][0]==3&&rotation[i][1]==1);
    }
    puts("PASS - 4 EC11s: two edges/detent, bounce, flip, two-bit jump rejection");
}
static void cycle_layers(void){
    uint8_t result[4]={0};
    assert(!preferred_layer && !layer_state);
    for(int n=1;n<=4;n++){
        unsigned changes=0;
        for(int i=0;i<1450;i++,nowms++){
            // E2 first, E3 90 ms later. Hold both, release E3 first.
            physical[3]=(i>=55&&i<1360?2:0)|(i>=145&&i<1300?4:0);
            matrix_scan_custom(result);
            assert(!result[3]);
            if(gesture){assert(gesture==SG_KEY_LAYER&&i>=1245);changes++;}
            housekeeping_task_kb();
        }
        assert(changes==1&&layer_state==n%4&&preferred_layer==n%4);
        layer_state=preferred_layer=0xff;
        keyboard_post_init_kb();
        assert(layer_state==n%4&&preferred_layer==n%4);
    }
    puts("PASS - E2+E3: physical scan, 1.1 s hold, no push leakage, cycle 0/1/2/3/0 and NVM restore");
}
static void boot_holdoff(void){
    uint32_t initial=nowms;
    for(int mode=0;mode<2;mode++){
        nowms=mode?0xffffff00u:0;
        stored=0x53474c04u;
        usbstate=mode?USB_DEVICE_STATE_CONFIGURED:USB_DEVICE_STATE_INIT;
        bluetooth_init();keyboard_post_init_kb();
        unsigned n=txCount;
        set_all(255,255,255);
        for(int i=0;i<1700;i++,nowms++){
            bluetooth_task();
            assert(radio&&host==CONNECTION_HOST_BLUETOOTH&&!sg_ready()&&!sg_power_ready());
            assert(txCount==n);
            flush();
            for(int j=0;j<32;j++)assert(!leds[j][0]&&!leds[j][1]&&!leds[j][2]);
        }
        bluetooth_task();flush();
        assert(sg_power_ready()&&txCount==n+1&&tx[6]==(SG_SYNC|SG_RADIO));
        assert(leds[0][0]==(mode?4:10));
        // Time wraps back to the boot timestamp after normal operation.
        nowms=boot;assert(sg_power_ready());
    }
    stored=0;prefer_ble=radio=false;usbstate=USB_DEVICE_STATE_CONFIGURED;
    nowms=initial;
    bluetooth_init();keyboard_post_init_kb();
    assert(!sg_power_ready()&&sg_ready());
    set_all(255,255,255);flush();assert(!leds[0][0]);
    nowms+=1700;assert(sg_power_ready());
    puts("PASS - cold boot holdoff, remembered BLE with and without USB, wired HID available, no early LED or radio, rollover latch");
}
static void link_test(void){
    bluetooth_task();assert(tx[2]==SG_HELLO);ack(SG_ACK,19);
    int before=txCount;nowms+=1500;bluetooth_task();assert(txCount==before);
    sg_select(true);bluetooth_task();assert(tx[6]==(SG_RADIO|SG_SYNC));ack(SG_ACK|SG_READY,20);
    assert(sg_ready() && bluetooth_keyboard_leds()==2);
    uint8_t dummy[32]={0};bluetooth_send_raw_hid(dummy,32);assert(lastRaw==32);
    report_keyboard_t k={.mods=5,.keys={13}};
    report_mouse_t m={.buttons=2,.x=1,.y=-1,.v=-1,.h=1};
    bluetooth_send_keyboard(&k);bluetooth_send_mouse(&m);bluetooth_send_system(0x82);bluetooth_send_consumer(0xe9);
    assert(count==4);bluetooth_task();assert(tx[2]==SG_INPUT+1&&tx[6]==5&&tx[8]==13);
    uint8_t previous[16];memcpy(previous,tx,16);
    nowms+=17;bluetooth_task();assert(!memcmp(previous,tx,16));
    ack(SG_ACK|SG_READY,20);assert(tx[2]==SG_INPUT+2&&tx[9]==255&&tx[10]==1);
    ack(SG_ACK|SG_READY,20);assert(tx[2]==SG_INPUT+3&&tx[6]==0x82);
    ack(SG_ACK|SG_READY,20);assert(tx[2]==SG_INPUT+4&&tx[6]==0xe9);
    ack(SG_ACK|SG_READY,20);assert(!count);
    bluetooth_send_keyboard(&k);bluetooth_task();nowms+=561;bluetooth_task();
    assert(!count&&!sg_ready()&&tx[2]==SG_HELLO);
    ack(SG_ACK|SG_READY,21);
    bluetooth_send_keyboard(&k);bluetooth_task();ack(SG_ACK,22);assert(!sg_ready()&&!count);
    usbstate=USB_DEVICE_STATE_SUSPEND;bluetooth_task();assert(!radio&&host==CONNECTION_HOST_USB);
    regs.CNTR=USB_CNTR_FSUSP;regs.ISTR=USB_ISTR_WKUP;
    ack(SG_ACK,23);assert(!stopCycles);
    regs.ISTR=0;
    int rowsDriven=driveCount;
    uint8_t result[4]={1,2,3,4};
    for(int i=0;i<5;i++){
        bluetooth_task();
        step(0,(i+1)%4);
        matrix_scan_custom(result);
    }
    assert(stopCycles==5&&!locked&&!regs.IMR&&!regs.SCR&&regs.CFGR==15);
    assert(!regs.ISTR&&regs.CNTR==USB_CNTR_FSUSP&&!pwr.CR&&regs.CR2==3);
    assert(!result[0]&&!result[1]&&!result[2]&&!result[3]&&driveCount==rowsDriven);
    step(0,3);
    usbstate=USB_DEVICE_STATE_CONFIGURED;bluetooth_task();assert(radio);
    assert(sampled&&levels[B8]&&levels[B9]&&!output[A7]);
    step(0,1);step(0,0);
    nowms+=45;matrix_scan_custom(result);encoder_driver_task();
    assert(rotation[0][0]==3&&rotation[0][1]==1);
    step(0,1);step(0,3);assert(rotation[0][1]==2);
    puts("PASS - stop entry register model, wake race, pullup rails and row drive off, zero ghost rotation on resume");
    sg_select(false);assert(host==CONNECTION_HOST_USB&&!prefer_ble);
    sg_next_layer();assert(layer_state==1);
    keyboard_post_init_kb();assert(!radio && preferred_layer==1);
    usbstate=USB_DEVICE_STATE_INIT;keyboard_post_init_kb();nowms=boot+1800;bluetooth_task();assert(radio);
    usbstate=USB_DEVICE_STATE_SUSPEND;bluetooth_task();assert(radio&&!sleeping&&levels[B8]&&levels[B9]);
    usbstate=USB_DEVICE_STATE_CONFIGURED;bluetooth_task();assert(!radio);
    first=blocked=true;physical[3]=15;nowms=0;
    for(;nowms<=6000;nowms++){
        matrix_scan_custom(result);assert(!result[3]);
        if(nowms<6000)assert(!gesture);
    }
    assert(gesture==SG_KEY_PAIR);housekeeping_task_kb();bluetooth_task();
    assert(radio&&tx[6]==(SG_PAIR|SG_SYNC|SG_RADIO));
    ack(SG_ACK|SG_OPEN,35);
    physical[3]=0;nowms+=45;matrix_scan_custom(result);
    assert(!force_pair&&!sg_locked());
    puts("PASS - cold boot all four held for 6000 ms, explicit pairing request and release guard");
    puts("PASS - USB standby, BLE reports, lost ACK retry, timeout, generation, suspend/resume, NVM and no-host boot");
}
int main(void){
    board_init();assert(regs.CR==6);encoder_driver_init();matrix_init_custom();
    bluetooth_init();keyboard_post_init_kb();edges();matrix();factory();play();colors();rotary();cycle_layers();boot_holdoff();link_test();
    return 0;
}
