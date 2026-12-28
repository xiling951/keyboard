// SPDX-License-Identifier: GPL-2.0-or-later
#include QMK_KEYBOARD_H
#include "bluetooth.h"
#include "connection.h"
#include "usb_device_state.h"
#include "uart.h"
#include "host.h"
#include "sg_wire.h"
#include "sg_priv.h"

typedef struct { uint8_t id,data[8]; } entry_t;
enum { CAPACITY=32 };
static entry_t pending[CAPACITY];
static sg_reader_t rx;
static sg_frame_t request;
static uint8_t head,count,sequence,state,locks,subscribed;
static uint16_t token;
static uint32_t boot,last_ack,last_send,began;
static bool radio,prefer_ble,seen_usb,awake,armed,waiting,resync,force_pair,started,inhibit;
static uint8_t preferred_layer;
static bool power_ready;

// A boot-only holdoff avoids starting LED PWM and the radio as soon as U4
// turns on. The hub power switch has no direct status wire to the STM32.
// Latch the transition so a 32-bit timer rollover cannot re-arm the delay.
bool sg_power_ready(void){
    if(!power_ready && timer_read32()-boot>=1700)power_ready=true;
    return power_ready;
}

static bool configured(void){return usb_device_state_get_configure_state()==USB_DEVICE_STATE_CONFIGURED;}
bool sg_radio_selected(void){return radio;}
uint8_t sg_radio_state(void){return state;}
bool bluetooth_is_connected(void){return radio && armed && !resync && (state&SG_READY);}
bool sg_ready(void){return started && (radio?bluetooth_is_connected():configured());}
uint8_t bluetooth_keyboard_leds(void){return locks;}
bool bluetooth_can_send_nkro(void){return false;}

// The custom Bluetooth transport has no Raw HID characteristic. Route VIA
// replies back to the physical USB driver even while the BLE HID host is active.
void bluetooth_send_raw_hid(uint8_t *p,uint8_t n){
    host_driver_t *usb=host_get_driver();
    if(configured() && usb && usb->send_raw_hid)usb->send_raw_hid(p,n);
}
static void reset_stream(void){
    waiting=armed=false;resync=true;head=count=0;state=locks=subscribed=0;
    token=0;last_send=timer_read32()-SG_POLL_MS;
}
static void neutral(void){
    inhibit=true;
    sg_macro_cancel();
    clear_keyboard();
    host_consumer_send(0);
    host_system_send(0);
    report_mouse_t released={0};
    host_mouse_send(&released);
    sg_block_until_release();
    inhibit=false;
}
static void route(bool wireless){
    if(wireless==radio)return;
    neutral(); // release USB before selecting BLE. SG_SYNC releases BLE in the reverse direction.
    reset_stream();
    radio=wireless;
    connection_set_host_noeeprom(radio?CONNECTION_HOST_BLUETOOTH:CONNECTION_HOST_USB);
    sg_indicate(radio?SG_LED_BLE:SG_LED_USB);
}
static void remember(void){
    uint32_t value=0x53474c00u | (prefer_ble?4:0) | preferred_layer;
    if(eeconfig_read_kb()!=value)eeconfig_update_kb(value);
}
void sg_select(bool wireless){
    if(!wireless && !configured()){sg_indicate(SG_LED_WARN);return;}
    prefer_ble=wireless;
    route(wireless);remember();
}
void sg_pair(void){
    sg_select(true);
    force_pair=true;
    reset_stream();
    sg_indicate(SG_LED_PAIR);
}
void sg_next_layer(void){
    sg_macro_cancel();clear_keyboard();
    preferred_layer=(get_highest_layer(layer_state)+1)%4;
    layer_move(preferred_layer);
    remember();
    sg_indicate(preferred_layer);
}
void bluetooth_init(void){
    uart_init(115200);
    boot=timer_read32();
    power_ready=false;
    reset_stream();
}
void keyboard_post_init_kb(void){
    sg_macro_init();
    sg_colors_init();
    uint32_t v=eeconfig_read_kb();
    if((v&0xfffffff8u)==0x53474c00u){
        prefer_ble=(v&4)!=0;
        preferred_layer=v&3;
    }
    radio=prefer_ble;
    connection_set_host_noeeprom(radio?CONNECTION_HOST_BLUETOOTH:CONNECTION_HOST_USB);
    layer_move(preferred_layer);
    seen_usb=awake=configured();
    started=true;
    keyboard_post_init_user();
}
static void fail_closed(void){
    reset_stream();
    if(radio){
        neutral();
        sg_indicate(SG_LED_WARN);
    }
}
static void receive_ack(const sg_frame_t *reply,uint32_t now){
    const uint8_t *p=reply->v;
    if(!waiting || p[2]!=SG_REPLY || p[3]!=request.v[3] || p[9]!=request.v[2] || p[10]!=1)return;
    waiting=false;last_ack=now;
    uint16_t next=sg_u16(p+4);
    bool ready=(p[6]&SG_READY)!=0;
    if(radio && armed && (next!=token || ready!=!!(state&SG_READY))){
        head=count=0;neutral();
        sg_indicate(ready?SG_LED_BLE:SG_LED_WARN);
    }
    token=next;state=p[6];subscribed=p[7];locks=p[8];
    if(request.v[2]==SG_HELLO){
        if(!(state&SG_ACK)){fail_closed();return;}
        resync=force_pair=false;armed=true;
    }else if(state&SG_BUSY){
        // Resend the identical packet. A stale or unaccepted notification
        // never advances the queue or changes the packet number.
        if(count && ready && token==sg_u16(request.v+4)){
            waiting=true;last_send=now;
        }else fail_closed();
    }else if(!(state&SG_ACK)){
        fail_closed();
    }else if(count){head=(head+1)%CAPACITY;--count;}
}
static void pump(void){
    uint32_t now=timer_read32();
    for(int i=0;i<96&&uart_available();i++){
        if(sg_feed(&rx,uart_read()))receive_ack(&rx.frame,now);
    }
    // The C3 sleeps after the final wired-mode acknowledgement. A mode
    // change sends SYNC repeatedly, waking it through GPIO4's first low bit.
    if(!radio&&armed&&!waiting)return;
    if(armed && (now-last_ack>SG_LINK_TIMEOUT_MS || (waiting && now-began>360)))fail_closed();
    if(!waiting){
        if(count && bluetooth_is_connected()){
            sg_build(&request,SG_INPUT+pending[head].id,++sequence,token,pending[head].data);
        }else{
            if(now-last_send<SG_POLL_MS)return;
            uint8_t control[8]={ (radio?SG_RADIO:0)|(resync?SG_SYNC:0)|(force_pair?SG_PAIR:0),1 };
            sg_build(&request,SG_HELLO,++sequence,token,control);
        }
        waiting=true;began=now;
    }else if(now-last_send<(armed?SG_RETRY_MS:SG_POLL_MS))return;
    uart_transmit(request.v,sizeof request.v);last_send=now;
}
void bluetooth_task(void){
    if(!started)return;
    bool usb=configured();
    if(usb)seen_usb=true;
    if(usb!=awake){
        awake=usb;
        if(!radio)neutral();
    }
    // Never redirect a sleeping computer's keystrokes to a different host.
    // Auto-BLE is used only if USB has never enumerated since power-up.
    bool suspended=seen_usb && usb_device_state_get_configure_state()==USB_DEVICE_STATE_SUSPEND;
    static bool parked;
    static uint32_t parked_since;
    bool warm=sg_power_ready();
    route(!suspended && (prefer_ble||(!seen_usb && warm)));
    if(suspended!=parked){
        parked=suspended;parked_since=timer_read32();
        sg_io_suspend(suspended);
    }
    // Keep the remembered BLE route selected (no transient USB output).
    // Only a wired/off request may be sent to the C3 during boot holdoff.
    if(!radio||warm)pump();
    if(suspended){
        // Let the peer acknowledge its off command. A missing C3 must not
        // keep the CPU awake forever. The peer also has its own watchdog.
        if(armed || timer_read32()-parked_since>=170)sg_stop_usb();
        wait_ms(2);
    }
}
static void enqueue(uint8_t id,const uint8_t *data){
    if(inhibit||!bluetooth_is_connected()||!(subscribed&(1u<<(id-1))))return;
    if(count==CAPACITY){fail_closed();return;}
    entry_t *out=&pending[(head+count)%CAPACITY];
    out->id=id;memset(out->data,0,8);memcpy(out->data,data,sg_len(id));++count;
}
void bluetooth_send_keyboard(report_keyboard_t *r){
    uint8_t p[8]={r->mods,0};
    memcpy(p+2,r->keys,6);enqueue(SG_KBD,p);
}
void bluetooth_send_mouse(report_mouse_t *r){
    uint8_t p[5]={r->buttons,(uint8_t)r->x,(uint8_t)r->y,(uint8_t)r->v,(uint8_t)r->h};
    enqueue(SG_MOUSE,p);
}
void bluetooth_send_system(uint16_t usage){
    uint8_t p[2];sg_put16(p,usage);enqueue(SG_SYSTEM,p);
}
void bluetooth_send_consumer(uint16_t usage){
    uint8_t p[2];sg_put16(p,usage);enqueue(SG_MEDIA,p);
}
