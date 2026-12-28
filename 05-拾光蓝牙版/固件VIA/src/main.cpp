#include <Arduino.h>
#include <Wire.h>
#include <Preferences.h>
#include <USB.h>
#include <USBHIDKeyboard.h>
#include <USBHIDConsumerControl.h>
#include <USBHIDMouse.h>
#include <BLEDevice.h>
#include <BLEHIDDevice.h>
#include <BLESecurity.h>
#include <esp32-hal-rmt.h>
#include "profile.h"
#include "via.h"
static sgvia::Via viaProtocol;
static uint32_t turnUntil[8];
#include "driver/gpio.h"
#include "soc/gpio_struct.h"
static Profile cfg;
static Preferences prefs;
static bool nvs, debugMode, matrixOK, bluetooth, overrideBle, lastCable;
static uint8_t layer, effect, level;
static uint32_t flashUntil[20], infoUntil;
static uint8_t infoCode;
static const uint8_t addr=0x20;
static bool due(uint32_t now, uint32_t deadline){return (int32_t)(now-deadline)>=0;}
static USBHIDKeyboard keyboard;
static USBHIDConsumerControl consumer;
static USBHIDMouse mouse;
static BLECharacteristic *bleReport[3];
static BLEServer *server;
static BLEAdvertising *adv;
static volatile bool bleLinked, bleRestart;
static volatile uint16_t connId;
static volatile uint32_t connectedAt;
static uint8_t reportMap[] = {
    TUD_HID_REPORT_DESC_KEYBOARD(HID_REPORT_ID(1)),
    TUD_HID_REPORT_DESC_CONSUMER(HID_REPORT_ID(2)),
    TUD_HID_REPORT_DESC_MOUSE(HID_REPORT_ID(3))
};
class Link : public BLEServerCallbacks {
  void onConnect(BLEServer*,esp_ble_gatts_cb_param_t *ev) override {
    connId=ev->connect.conn_id; connectedAt=millis(); bleLinked=true;
  }
  void onDisconnect(BLEServer*) override { bleLinked=false; bleRestart=true; }
};
static void initRadio(){
    BLEDevice::init("Shiguang 12+4");
    BLEDevice::setEncryptionLevel(ESP_BLE_SEC_ENCRYPT);
    auto security=new BLESecurity();
    security->setAuthenticationMode(ESP_LE_AUTH_REQ_SC_BOND);
    security->setCapability(ESP_IO_CAP_NONE);
    security->setInitEncryptionKey(ESP_BLE_ENC_KEY_MASK|ESP_BLE_ID_KEY_MASK);
    security->setRespEncryptionKey(ESP_BLE_ENC_KEY_MASK|ESP_BLE_ID_KEY_MASK);
    server=BLEDevice::createServer();
    server->setCallbacks(new Link());
    auto hid=new BLEHIDDevice(server);
    hid->manufacturer("Shiguang DIY");
    // Arduino-ESP32 2.0.17 serializes each PnP argument high-byte first.
    hid->pnp(2,__builtin_bswap16(USB.VID()),__builtin_bswap16(USB.PID()),0x0001);
    hid->hidInfo(0,2);
    for(int i=0;i<3;i++) bleReport[i]=hid->inputReport(i+1);
    hid->outputReport(1);
    hid->reportMap(reportMap,sizeof reportMap);
    hid->startServices(); // No battery gauge on this externally powered design.
    adv=server->getAdvertising();
    adv->setAppearance(HID_KEYBOARD);
    adv->addServiceUUID(hid->hidService()->getUUID());
    adv->setScanResponse(true);
}
static bool ready(){
    if(bluetooth) return bleLinked && millis()-connectedAt>1200;
    return bool(USB);
}
static void report(uint16_t action,bool down) {
    if(!ready()) return;
    KeyReport key={};
    uint16_t media=0;
    uint8_t move[5]={};
    const int type=action>>12;
    if(type==0){
        if(down){key.modifiers=(action>>8)&15; key.keys[0]=(uint8_t)action;}
        if(!bluetooth){keyboard.sendReport(&key);return;}
    }else if(type==1){
        if(down)media=action&0xfff;
        if(!bluetooth){if(media)consumer.press(media); else consumer.release();return;}
    }else if(type==2){
        if(!down)return;
        move[3]=(action==0x2001)?1:255;
        if(!bluetooth){mouse.move(0,0,(int8_t)move[3]);return;}
    }else return;
    auto out=bleReport[type];
    if(!out||!bleLinked)return;
    if(type==0)out->setValue((uint8_t*)&key,sizeof key);
    if(type==1)out->setValue((uint8_t*)&media,2);
    if(type==2)out->setValue(move,sizeof move);
    if(bleLinked)out->notify();
}
static uint16_t fifo[24],held;
static uint8_t head,count;
static uint32_t nextReport;
static void flushInput(){
    if(held)report(held,false);
    held=head=count=0;
    nextReport=millis();
}
static void sendNext(){
    if(!ready()||debugMode){if(held||count)flushInput();return;}
    uint32_t now=millis();
    if(!due(now,nextReport))return;
    if(held){
        report(held,false);
        held=0;
    }else if(count){
        held=fifo[head];
        head=(head+1)%24; count--;
        report(held,true);
    }else return;
    nextReport=now+(bluetooth?16:6);
}
static void queueAction(uint16_t a){
    if(!a || !ready() || count>=24)return;
    fifo[(head+count)%24]=a; count++;
}
static void setLink(bool bt){
    if(bluetooth==bt)return;
    flushInput(); bluetooth=bt;
    if(bt){if(!server)initRadio();if(!bleLinked)adv->start();}
    else if(adv){adv->stop(); if(bleLinked)server->disconnect(connId);}
    infoCode=bt?11:10;infoUntil=millis()+650;
}
static void linkTask(){
    const bool cable=bool(USB);
    if(!cable)overrideBle=false;
    if(cable!=lastCable){flushInput();lastCable=cable;}
    setLink(!cable||overrideBle);
    if(bleRestart){bleRestart=false;flushInput();if(bluetooth&&adv&&!bleLinked)adv->start();}
}
static void selectLayer(uint8_t v){
    layer=v%4;
    infoCode=layer;infoUntil=millis()+650;
}
static void fire(int slot){
    if(slot>=16)turnUntil[slot-16]=millis()+90;
    int led=slot<4?12+slot:slot<16?slot-4:12+(slot-16)/2;
    flashUntil[led]=millis()+160;
    if(debugMode){if(Serial)Serial.printf("KEY %d %d\n",layer,slot);return;}
    uint16_t a=cfg.keys[layer][slot];
    if(a==0x4004){a=cfg.keys[0][slot];if(a==0x4004)return;}
    if((a>>12)==3){
        if(count<=16)for(auto b:cfg.macros[a&15])queueAction(b);
    }else if((a>>12)==4)selectLayer(a&3);
    else if(a==0x5000)effect=(effect+1)%4;
    else if(a==0x5001&&level<16)level++;
    else if(a==0x5002&&level>0)level--;
    else if(ordinary(a))queueAction(a);
}

// Four independent quadrature inputs. Keep ISR state in internal RAM.
struct Rotary { uint8_t a,b,state; volatile int8_t net; };
static Rotary enc[4]={{1,2,0,0},{4,5,0,0},{6,7,0,0},{10,11,0,0}};
static portMUX_TYPE mux=portMUX_INITIALIZER_UNLOCKED;
static DRAM_ATTR int8_t transition[16]={0,-1,1,0, 1,0,0,-1, -1,0,0,1, 0,1,-1,0};
static void IRAM_ATTR pulse(void *arg){
    auto &e=*(Rotary*)arg;
    portENTER_CRITICAL_ISR(&mux);
    uint32_t p=GPIO.in;
    uint8_t s=((p>>e.a)&1)*2+((p>>e.b)&1);
    if((s^e.state)==3)e.net=0;
    else {
        int v=e.net+transition[4*e.state+s];
        if(v>=-16 && v<=16)e.net=v;
    }
    e.state=s;
    portEXIT_CRITICAL_ISR(&mux);
}
static void readKnobs(){
    for(int i=0;i<4;i++){
        auto &e=enc[i]; int v=cfg.step[i], threshold=abs(v), n=0;
        portENTER_CRITICAL(&mux);
        if(e.net>=threshold){e.net-=threshold;n=1;}
        if(e.net<=-threshold){e.net+=threshold;n=-1;}
        portEXIT_CRITICAL(&mux);
        if(n) fire(16+2*i+((n*v)>0));
    }
}
static bool portWrite(uint8_t bits) {
    Wire.beginTransmission(addr); Wire.write(bits);
    return Wire.endTransmission()==0;
}
static bool readMatrix(uint16_t &pressed){
    pressed=0;
    for(int r=0;r<4;r++){
        if(!portWrite(0xff^(1<<r)))return false;
        if(Wire.requestFrom(addr,(uint8_t)1)!=1)return false;
        int v=Wire.read();
        if(v<0 || (v&15)!=(15^(1<<r)))return false;
        pressed|=uint16_t((~v>>4)&15)<<(4*r);
    }
    return portWrite(0xff);
}
static uint16_t stable, maskHeld;
static uint8_t debounce[16];
static void scanKeys(){
    static uint32_t last;
    static uint8_t chord;
    static uint32_t started;
    uint32_t now=millis();
    if(now-last<(matrixOK?3u:120u))return;
    last=now;
    uint16_t raw;
    if(!readMatrix(raw)){
        portWrite(0xff);
        matrixOK=false;chord=0;stable=maskHeld=0;memset(debounce,0,sizeof debounce);
        return;
    }
    if(!matrixOK){matrixOK=true;maskHeld=raw;stable=raw;return;}
    uint16_t prior=stable;
    for(int n=0;n<16;n++){
        uint16_t m=1<<n;
        if((raw^stable)&m) {
            if(++debounce[n]>=3){stable^=m;debounce[n]=0;}
        }else debounce[n]=0;
    }
    const uint16_t down=stable&~prior, up=prior&~stable;
    if(!debugMode){
        if(chord && (stable&chord)!=chord)chord=0;
        if(!chord && !(maskHeld&15)){
            if((stable&9)==9)chord=9;
            else if((stable&6)==6)chord=6;
            if(chord){started=now;maskHeld|=chord;}
        }
        if(chord && now-started>=900){
            if(chord==9){
                if(USB){overrideBle=!overrideBle;setLink(overrideBle);}
                else {infoCode=11;infoUntil=millis()+650;}
            }else selectLayer(layer+1);
            chord=0;
        }
    }
    uint16_t triggers=((down&0xfff0)|(up&15))&~maskHeld;
    maskHeld&=stable;
    for(int i=0;i<16;i++)if(triggers&(1<<i))fire(i);
}

static rmt_obj_t *pixels;
static rmt_data_t dataBits[20*24];
static void lights(){
    static uint32_t stamp;
    uint32_t now=millis();
    if(!pixels||now-stamp<32)return;
    stamp=now;
    uint8_t data[60]; int total=0;
    for(int i=0;i<20;i++){
        int fade=255;
        if(effect==2)fade=32+(int)abs((int)((now/7)%448)-224);
        if(effect==3 && due(now,flashUntil[i]) && i<16)fade=42;
        if(effect==0)fade=0;
        for(int c=0;c<3;c++){
            int v=cfg.rgb[i][c]*fade/255;
            if(effect && !due(now,infoUntil) && i>=16){
                if(infoCode<=3)v=i-16==infoCode?255:0;
                else v=c==(infoCode==11?2:1)?255:0;
            }
            const int pos=3*i+(c==0?1:c==1?0:2);
            data[pos]=(v*level+127)/255;
            total+=data[pos];
        }
    }
    int k=0;
    for(auto b:data){
        int value=total>450?b*450/total:b;
        for(int i=7;i>=0;i--){
            auto &s=dataBits[k++];
            s.level0=1;s.level1=0;
            s.duration0=(value&(1<<i))?13:6;
            s.duration1=25-s.duration0;
        }
    }
    rmtWriteBlocking(pixels,dataBits,480);
    delayMicroseconds(320); // ensure a reset longer than 280us even after task delays
}
static void applyConfig(){
    flushInput();
    layer=0;effect=cfg.effect;level=cfg.level;
    maskHeld=stable;
    portENTER_CRITICAL(&mux);
    for(auto &e:enc)e.net=0;
    portEXIT_CRITICAL(&mux);
}
static void command(char *line){
    if(!strcmp(line,"HELLO")){Serial.println("SG01 518"); return;}
    if(!strcmp(line,"STATUS")){
        Serial.printf("STATE %s %s %u %s %s\n",bluetooth?"BLE":"USB",ready()?"READY":"WAIT",
                      layer,matrixOK?"MATRIX_OK":"NO_PCF",debugMode?"TEST":"LIVE");
        return;
    }
    if(!strcmp(line,"GET")){
        static char out[2*sizeof(Profile)+8];
        memcpy(out,"DATA ",5);
        const char *h="0123456789ABCDEF";
        const uint8_t *bytes=(uint8_t*)&cfg;
        for(size_t i=0;i<sizeof cfg;i++){
            out[5+2*i]=h[bytes[i]>>4];out[6+2*i]=h[bytes[i]&15];
        }
        out[5+2*sizeof cfg]=0;Serial.println(out);return;
    }
    if(!strncmp(line,"PUT ",4)){
        Profile temp;
        if(!decode(line+4,temp)){Serial.println("ERR profile");return;}
        if(!nvs || prefs.putBytes("settings",&temp,sizeof temp)!=sizeof temp){
            Serial.println("ERR storage");return;
        }
        viaProtocol.writing=false;
        cfg=temp;applyConfig();Serial.println("OK saved");return;
    }
    if(!strcmp(line,"TEST 1")||!strcmp(line,"TEST 0")){
        flushInput();maskHeld=stable;debugMode=line[5]=='1';Serial.println("OK mode");return;
    }
    Serial.println("ERR command");
}
static void serialTask(){
    static char line[2*sizeof(Profile)+8];
    static unsigned used;
    static bool tooLong;
    if(!Serial){
        if(debugMode){maskHeld=stable;debugMode=false;}
        tooLong=false;used=0;return;
    }
    for(int i=0;i<160 && Serial.available();i++){
        int c=Serial.read();if(c<0)break;
        if(c=='\r')continue;
        if(c=='\n'){
            line[used]=0;
            if(tooLong)Serial.println("ERR size");
            else if(used)command(line);
            used=0;tooLong=false;
        }else if(c<32||c>126||used>=sizeof line-1)tooLong=true;
        else line[used++]=(char)c;
    }
}
extern bool registerVia();
extern void pollVia();
void setup(){
    Serial.enableReboot(false);
    Serial.setRxBufferSize(2048);
    keyboard.begin();consumer.begin();mouse.begin();
    registerVia();
    USB.VID(0x303a);USB.PID(0x0002);
    USB.productName("Shiguang 12+4 VIA");
    USB.begin();
    defaults(cfg);
    nvs=prefs.begin("shiguang",false);
    if(nvs && prefs.getBytesLength("settings")==sizeof cfg){
        prefs.getBytes("settings",&cfg,sizeof cfg);if(!valid(cfg))defaults(cfg);
    }
    Wire.begin(8,9,100000);Wire.setTimeOut(12);portWrite(0xff);
    pixels=rmtInit(12,RMT_TX_MODE,RMT_MEM_64);
    if(pixels)rmtSetTick(pixels,50);
    // Bound startup time. No waiting for a serial monitor or a USB host.
    delay(1200);
    linkTask();
    for(auto &e:enc){
        pinMode(e.a,INPUT_PULLUP);pinMode(e.b,INPUT_PULLUP);
        e.state=2*digitalRead(e.a)+digitalRead(e.b);
        attachInterruptArg(e.a,pulse,&e,CHANGE);
        attachInterruptArg(e.b,pulse,&e,CHANGE);
    }
    applyConfig();
    scanKeys();
}
void loop(){
    linkTask();serialTask();pollVia();scanKeys();readKnobs();sendNext();lights();
    delay(1);
}
void handleVia(uint8_t *b){
    uint32_t now=millis(), bits=stable;
    for(int i=0;i<8;i++)if(turnUntil[i]&&!due(now,turnUntil[i]))bits|=uint32_t(1)<<(16+i);
    Profile temp=cfg;
    if(!viaProtocol.command(temp,b,now,bits))return;
    if(!valid(temp)||!nvs||prefs.putBytes("settings",&temp,sizeof temp)!=sizeof temp){b[0]=0xff;return;}
    cfg=temp;flushInput();maskHeld=stable;
}
