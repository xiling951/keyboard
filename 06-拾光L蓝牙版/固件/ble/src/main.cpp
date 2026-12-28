// SPDX-License-Identifier: GPL-2.0-or-later
// ESP32-C3-WROOM-02-N4. USART0 is reserved for the ROM loader at TP4.
#include <Arduino.h>
#include <NimBLEDevice.h>
#include <NimBLEHIDDevice.h>
#include <driver/gpio.h>
#include <esp_sleep.h>
#include <hal/usb_serial_jtag_ll.h>
#include "sg_hid.h"
#include "sg_receiver.h"

#if defined(ARDUINO_ARCH_ESP32)
static_assert(CONFIG_BT_NIMBLE_MAX_CONNECTIONS==1, "U3 tracks one live HID host");
static_assert(MYNEWT_VAL_BLE_STORE_MAX_CCCDS>=6*CONFIG_BT_NIMBLE_MAX_BONDS, "CCCD slots for every bonded host");
static_assert(MYNEWT_VAL_BLE_STORE_MAX_CSFCS>=CONFIG_BT_NIMBLE_MAX_BONDS, "Client feature slots for every bonded host");
#endif

// Hub port 2 is an ESP ROM programming path only. This application-local
// register write is lost on EN reset. It cannot prevent an initial attach by
// ROM or the second-stage bootloader. There is no permanent eFuse change.
__attribute__((constructor(150))) static void detachProgrammingPort(){
    usb_serial_jtag_ll_enable_pad(false);
}

static NimBLEServer *server;
static NimBLEAdvertising *advertising;
static NimBLECharacteristic *input[4];
static sg_reader_t reader;
static Receiver receiver;
static bool enabled,initialized,bonded,pairing,ready,stopping;
static uint32_t expiry,lastCommand,stopAt,nextAdv;
static uint8_t zeroed;
struct Link {
    uint16_t conn=BLE_HS_CONN_HANDLE_NONE;
    uint8_t subscriptions=0,leds=0;
    bool authenticated=false;
    uint32_t started=0,changes=0,subscriptionLosses=0;
};
static Link live,current;
static portMUX_TYPE mux=portMUX_INITIALIZER_UNLOCKED;
static Link snapshot(){
    portENTER_CRITICAL(&mux);
    Link result=live;
    portEXIT_CRITICAL(&mux);
    return result;
}
class Reports: public NimBLECharacteristicCallbacks {
    void onSubscribe(NimBLECharacteristic *ch,NimBLEConnInfo &peer,uint16_t value) override {
        portENTER_CRITICAL(&mux);
        if(live.conn==peer.getConnHandle()){
            for(int i=0;i<4;i++)if(ch==input[i]){
                if(value&1)live.subscriptions|=1u<<i;
                else if(live.subscriptions&(1u<<i)){
                    live.subscriptions&=~(1u<<i);
                    // A fast unsubscribe/resubscribe can happen entirely between
                    // two iterations of loop(). Never accept queued old reports.
                    ++live.subscriptionLosses;
                }
            }
        }
        portEXIT_CRITICAL(&mux);
    }
    void onWrite(NimBLECharacteristic *ch,NimBLEConnInfo &peer) override {
        if(!peer.isEncrypted())return;
        auto p=ch->getValue();
        if(p.size()!=1)return;
        portENTER_CRITICAL(&mux);
        if(live.conn==peer.getConnHandle())live.leds=p[0]&31;
        portEXIT_CRITICAL(&mux);
    }
};
static Reports reports;
class Events: public NimBLEServerCallbacks {
    void onConnect(NimBLEServer *s,NimBLEConnInfo &peer) override {
        portENTER_CRITICAL(&mux);
        uint32_t epoch=live.changes+1;
        live=Link{};live.changes=epoch;
        live.conn=peer.getConnHandle();live.started=millis();
        portEXIT_CRITICAL(&mux);
        s->updateConnParams(peer.getConnHandle(),12,24,0,300);
        NimBLEDevice::startSecurity(peer.getConnHandle());
    }
    void onAuthenticationComplete(NimBLEConnInfo &peer) override {
        // A new pairing requires the physical pairing window or the initial
        // unbonded window. Other attempts are filtered at the controller.
        bool ok=peer.isEncrypted() && peer.isBonded();
        portENTER_CRITICAL(&mux);
        if(live.conn==peer.getConnHandle())live.authenticated=ok;
        portEXIT_CRITICAL(&mux);
        if(!ok)server->disconnect(peer.getConnHandle());
    }
    void onDisconnect(NimBLEServer*,NimBLEConnInfo &peer,int) override {
        portENTER_CRITICAL(&mux);
        if(live.conn==peer.getConnHandle()){
            uint32_t epoch=live.changes+1;
            live=Link{};live.changes=epoch;
        }
        portEXIT_CRITICAL(&mux);
    }
};
static Events callbacks;
static bool startStack(){
    if(initialized)return true;
    if(!NimBLEDevice::init("Shiguang L12"))return false;
    NimBLEDevice::setPower(0);
    NimBLEDevice::setSecurityIOCap(BLE_HS_IO_NO_INPUT_OUTPUT);
    NimBLEDevice::setSecurityAuth(true,false,true);
    NimBLEDevice::setSecurityInitKey(BLE_SM_PAIR_KEY_DIST_ENC|BLE_SM_PAIR_KEY_DIST_ID);
    NimBLEDevice::setSecurityRespKey(BLE_SM_PAIR_KEY_DIST_ENC|BLE_SM_PAIR_KEY_DIST_ID);
    server=NimBLEDevice::createServer();
    if(!server)return false;
    server->setCallbacks(&callbacks,false);
    server->advertiseOnDisconnect(false);
    auto hid=new NimBLEHIDDevice(server);
    hid->setManufacturer("Shiguang DIY");
    hid->setPnp(2,0x5347,0x5c12,0x0100);
    hid->setHidInfo(0,2);
    hid->setReportMap(hidMap,sizeof hidMap);
    uint8_t zeros[8]={};
    for(uint8_t i=0;i<4;i++){
        input[i]=hid->getInputReport(i+1);
        input[i]->setValue(zeros,sg_len(i+1));
        input[i]->setCallbacks(&reports);
    }
    auto ledOutput=hid->getOutputReport(SG_KBD);
    ledOutput->setValue(zeros,1);
    ledOutput->setCallbacks(&reports);
    // HOGP 1.1 section 3.2 requires BAS. BAS 1.1 section 3.1.1 recommends
    // zero when no battery is present. This is not a power-bank measurement.
    hid->setBatteryLevel(0,false);
    if(!server->start())return false;
    advertising=NimBLEDevice::getAdvertising();
    advertising->setAppearance(0x03c1);
    advertising->addServiceUUID(hid->getHidService()->getUUID());
    advertising->enableScanResponse(true);
    advertising->setName("Shiguang L12");
    advertising->setMinInterval(80);advertising->setMaxInterval(144);
    bonded=NimBLEDevice::getNumBonds()>0;
    initialized=true;
    return true;
}
static bool online(){return current.conn!=BLE_HS_CONN_HANDLE_NONE;}
static bool sendInput(uint8_t id,const uint8_t *data,uint8_t length){
    if(!online() || !current.authenticated || !(current.subscriptions&(1u<<(id-1))))return false;
    Link check=snapshot();
    if(check.changes!=current.changes || check.subscriptionLosses!=current.subscriptionLosses ||
       !check.authenticated || !(check.subscriptions&(1u<<(id-1))))return false;
    return input[id-1]->notify(data,length,current.conn);
}
static void releaseReports(){
    const uint8_t zero[8]={};
    for(uint8_t i=0;i<4;i++){
        uint8_t mask=1u<<i;
        if((current.subscriptions&mask)&&!(zeroed&mask)&&sendInput(i+1,zero,sg_len(i+1)))zeroed|=mask;
    }
}
static void resetInput(){
    ready=false;zeroed=0;receiver.renew();
    if(initialized&&online()&&current.authenticated)releaseReports();
}
static void closePeer(uint32_t now){
    if(!online())return;
    resetInput();
    stopping=true;stopAt=now+70;
}
static void setControl(uint8_t flags){
    bool want=flags&SG_RADIO;
    if(want && !startStack())return;
    uint32_t now=millis();
    if(enabled!=want||flags&SG_SYNC)resetInput();
    if(want && (!enabled || flags&SG_PAIR)){
        if(initialized && advertising->isAdvertising())advertising->stop();
        if((flags&SG_PAIR)&&online())closePeer(now);
        pairing=!bonded||(flags&SG_PAIR);expiry=now+120000;nextAdv=now;
    }
    if(!want&&enabled){
        pairing=false;
        if(advertising->isAdvertising())advertising->stop();
        closePeer(now);
    }
    enabled=want;
}
static void advertise(){
    if(!pairing && !bonded)return;
    if(!pairing){
        int count=NimBLEDevice::getNumBonds();
        if(count<1||count>CONFIG_BT_NIMBLE_MAX_BONDS)return;
        // Replace the complete controller list while idle. An evicted bond
        // must not remain allowed until the next power cycle.
        ble_addr_t peers[CONFIG_BT_NIMBLE_MAX_BONDS];
        for(int i=0;i<count;i++){
            auto peer=NimBLEDevice::getBondedAddress(i);
            if(peer.isNull())return;
            peers[i]=*peer.getBase();
        }
        if(ble_gap_wl_set(peers,(uint8_t)count)!=0)return;
    }
    advertising->setScanFilter(false,!pairing);
    advertising->start();
}
static void updateRadio(){
    if(!initialized)return;
    uint32_t now=millis();
    Link next=snapshot();
    bool changed=next.changes!=current.changes;
    bool lost=next.subscriptionLosses!=current.subscriptionLosses;
    current=next;
    if(changed){
        stopping=false;resetInput();
        nextAdv=now+280;
        bonded=NimBLEDevice::getNumBonds()>0;
    }else if(lost){
        // Invalidate U1's buffered inputs and send fresh neutrals before
        // accepting any further input, including on a reused connection.
        resetInput();
    }
    if(enabled&&now-lastCommand>SG_RELEASE_MS)setControl(0);
    if(pairing&&sg_due(now,expiry)){
        pairing=false;advertising->stop();
        if(online()&&!current.authenticated)closePeer(now);
    }
    if(!online()){
        if(enabled&&sg_due(now,nextAdv)&&!advertising->isAdvertising()){advertise();nextAdv=now+1000;}
        return;
    }
    if(!enabled&&!stopping)closePeer(now);
    if(stopping){
        releaseReports();
        if(sg_due(now,stopAt)){server->disconnect(current.conn);stopAt=now+250;}
        return;
    }
    if(!current.authenticated){
        if(now-current.started>25000)closePeer(now);
        return;
    }
    if(pairing){pairing=false;bonded=true;}
    zeroed&=current.subscriptions;
    releaseReports();
    // Deliver only after encryption, report subscription, and a neutral
    // notification. No backlog is replayed from a pre-pairing key press.
    bool accept=(zeroed&1) && now-current.started>=500;
    if(accept!=ready){receiver.renew();ready=accept;}
}
static void dispatch(const sg_frame_t &f){
    static sg_frame_t lastControl;
    static uint32_t lastControlAt;
    const uint8_t *p=f.v;
    uint8_t result=0;
    if(p[2]==SG_HELLO && p[7]==1 && !(p[6]&~7)){
        if(memcmp(&lastControl,&f,sizeof f)!=0||millis()-lastControlAt>600){
            lastControl=f;
            setControl(p[6]);lastControlAt=millis();
        }
        receiver.fresh=false;
        if(enabled==!!(p[6]&SG_RADIO))result=SG_ACK;
    }else if(sg_len(p[2]-SG_INPUT)){
        result=receiver.input(f,ready&&enabled,zeroed,sendInput);
    }else return;
    lastCommand=millis();
    if(ready)result|=SG_READY;
    if(online())result|=SG_CONNECTED;
    if(bonded)result|=SG_BONDED;
    if(pairing)result|=SG_OPEN;
    uint8_t data[8]={result,zeroed,current.leds,p[2],1};
    sg_frame_t reply;
    sg_build(&reply,SG_REPLY,p[3],receiver.epoch,data);
    Serial1.write(reply.v,sizeof reply.v);
}
void setup(){
    detachProgrammingPort();
    gpio_config_t unused={};
    unused.pin_bit_mask=(1ULL<<18)|(1ULL<<19);
    unused.mode=GPIO_MODE_DISABLE;
    gpio_config(&unused);
    Serial1.setRxBufferSize(512);
    Serial1.begin(115200,SERIAL_8N1,4,5);
    gpio_pullup_en(GPIO_NUM_4);
    receiver.epoch=(uint16_t)(esp_random()|1u);
    // No unsolicited UART traffic. PA10 also belongs to STM32's ROM loader.
}
static void sleepWired(){
    // C3 RTC GPIO4 can wake from deep sleep on a UART start bit. It is
    // expected that this first frame is lost. The STM32 waits for a valid
    // SYNC response and resends before enabling the BLE input path.
    if(enabled || online() || stopping || millis()<2700 || millis()-lastCommand<1200)return;
    if(Serial1.available() || !gpio_get_level(GPIO_NUM_4))return;
    if(esp_deep_sleep_enable_gpio_wakeup(1ULL<<4,ESP_GPIO_WAKEUP_GPIO_LOW)!=ESP_OK)return;
    if(initialized && !NimBLEDevice::deinit(false))return;
    Serial1.flush();
    esp_deep_sleep_start();
}
void loop(){
    updateRadio();
    for(int i=0;i<96&&Serial1.available();i++){
        int x=Serial1.read();
        if(x>=0 && sg_feed(&reader,(uint8_t)x))dispatch(reader.frame);
    }
    sleepWired();
    delay(1);
}
