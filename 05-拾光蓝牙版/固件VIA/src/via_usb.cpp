/* A second, unnumbered 32-byte HID interface for the VIA configuration port.
   The normal bootless keyboard/mouse/consumer collection is left untouched. */
#include <Arduino.h>
#include "esp32-hal-tinyusb.h"
#include "device/usbd_pvt.h"

namespace {
constexpr uint8_t bytesPerReport=32;
constexpr uint8_t rawDescriptor[]={
    0x06,0x60,0xff, 0x09,0x61, 0xa1,0x01,       // vendor page FF60, application 61
    0x15,0x00, 0x26,0xff,0x00, 0x75,0x08, 0x95,0x20,
    0x09,0x62, 0x81,0x02, 0x09,0x63, 0x91,0x02, 0xc0
};
uint8_t iface=0xff, epRx, epTx;
uint8_t hidDescriptor[9];
uint8_t idle;
alignas(4) uint8_t rx[32], tx[32], ctrl[32];
QueueHandle_t queueIn;
uint16_t describe(uint8_t *destination,uint8_t *number) {
    uint8_t ep=tinyusb_get_free_duplex_endpoint();
    if(!ep)return 0;
    iface=*number;
    const uint8_t desc[]={
        TUD_HID_INOUT_DESCRIPTOR(iface,0,HID_ITF_PROTOCOL_NONE,sizeof rawDescriptor,ep,(uint8_t)(0x80|ep),32,1)
    };
    static_assert(sizeof desc==TUD_HID_INOUT_DESC_LEN,"USB descriptor");
    memcpy(hidDescriptor,desc+9,9);
    memcpy(destination,desc,sizeof desc);
    (*number)++;
    return sizeof desc;
}
void init(){}
void reset(uint8_t){
    epRx=epTx=0;
    idle=0;
    if(queueIn)xQueueReset(queueIn);
}
uint16_t openRaw(uint8_t rh,tusb_desc_interface_t const *itf,uint16_t len){
    if(itf->bInterfaceNumber!=iface||itf->bInterfaceClass!=TUSB_CLASS_HID||
       itf->bNumEndpoints!=2||len<TUD_HID_INOUT_DESC_LEN)return 0;
    const uint8_t *eps=reinterpret_cast<const uint8_t*>(itf)+18;
    if(!usbd_open_edpt_pair(rh,eps,2,TUSB_XFER_INTERRUPT,&epRx,&epTx))return 0;
    if(!usbd_edpt_xfer(rh,epRx,rx,sizeof rx))return 0;
    return TUD_HID_INOUT_DESC_LEN;
}
bool control(uint8_t rh,uint8_t stage,tusb_control_request_t const *r){
    if(r->wIndex!=iface)return false;
    if(stage!=CONTROL_STAGE_SETUP){
        if(stage==CONTROL_STAGE_ACK && r->bmRequestType==0x21 && r->bRequest==9 &&
           r->wValue==0x0200 && r->wLength==32 && queueIn)xQueueSend(queueIn,ctrl,0);
        return true;
    }
    if(r->bmRequestType==0x81&&r->bRequest==TUSB_REQ_GET_DESCRIPTOR){
        if(r->wValue==0x2200)return tud_control_xfer(rh,r,(void*)rawDescriptor,sizeof rawDescriptor);
        if(r->wValue==0x2100)return tud_control_xfer(rh,r,hidDescriptor,sizeof hidDescriptor);
    }
    if(r->bmRequestType==0x21){
        if(r->bRequest==9&&r->wValue==0x0200&&r->wLength==32)return tud_control_xfer(rh,r,ctrl,32);
        if(r->bRequest==10){idle=r->wValue>>8;return tud_control_status(rh,r);}
    }
    if(r->bmRequestType==0xa1){
        if(r->bRequest==1&&r->wValue==0x0100)return tud_control_xfer(rh,r,tx,sizeof tx);
        if(r->bRequest==2)return tud_control_xfer(rh,r,&idle,1);
    }
    return false;
}
bool transfer(uint8_t rh,uint8_t ep,xfer_result_t result,uint32_t n){
    if(ep==epRx){
        if(result==XFER_RESULT_SUCCESS&&n==bytesPerReport&&queueIn)xQueueSend(queueIn,rx,0);
        return usbd_edpt_xfer(rh,epRx,rx,sizeof rx);
    }
    return ep==epTx;
}
const usbd_class_driver_t driver={
#if CFG_TUSB_DEBUG >= CFG_TUD_LOG_LEVEL
    "Shiguang Raw HID",
#endif
    init,reset,openRaw,control,transfer,nullptr
};
}
extern "C" usbd_class_driver_t const* usbd_app_driver_get_cb(uint8_t *count){
    *count=1;
    return &driver;
}
bool registerVia(){
    queueIn=xQueueCreate(8,bytesPerReport);
    return queueIn && tinyusb_enable_interface(USB_INTERFACE_CUSTOM,TUD_HID_INOUT_DESC_LEN,describe)==ESP_OK;
}
void handleVia(uint8_t *message);
void pollVia(){
    if(!queueIn||!epTx||!tud_mounted()||!uxQueueMessagesWaiting(queueIn))return;
    uint8_t ep=epTx;
    if(!usbd_edpt_claim(0,ep))return;
    if(!xQueueReceive(queueIn,tx,0)){usbd_edpt_release(0,ep);return;}
    handleVia(tx);
    if(tud_mounted() && ep==epTx)usbd_edpt_xfer(0,ep,tx,sizeof tx);
}
