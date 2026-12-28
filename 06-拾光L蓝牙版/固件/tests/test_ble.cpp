// SPDX-License-Identifier: GPL-2.0-or-later
// Compile the production receiver, connection and power state machine with
// synthetic NimBLE callbacks. This never opens a serial port or radio.
#include <stdint.h>
#include <stdlib.h>
void *operator new(size_t n){return malloc(n);}
void operator delete(void *p) noexcept{free(p);}
#include <stdio.h>
#include <assert.h>
#include <string.h>
#include "sg_wire.h"
#undef assert
#define assert(ok) do{if(!(ok)){fprintf(stderr,"test_ble.cpp:%d: %s\n",__LINE__,#ok);exit(2);}}while(0)
static uint32_t ticks;
static bool padDisabled,highImpedance;
struct gpio_config_t {uint64_t pin_bit_mask;int mode;};
enum {GPIO_MODE_DISABLE=0};
static void usb_serial_jtag_ll_enable_pad(bool state){padDisabled=!state;}
static void gpio_config(gpio_config_t *cfg){
    assert(cfg->pin_bit_mask==((1ULL<<18)|(1ULL<<19))&&cfg->mode==GPIO_MODE_DISABLE);
    highImpedance=true;
}
static bool sleeping,adv,restricted,bonds,failNotify,stopRequested,stack;
static unsigned battery=255;
static unsigned denyNeutral;
#define CONFIG_BT_NIMBLE_MAX_BONDS 3
struct ble_addr_t { int address; };
struct MockAddress {
  ble_addr_t addr;
  bool isNull(){return addr.address==0;}
  const ble_addr_t* getBase(){return &addr;}
};
static int peers[3]={0x12,0x34,0x56},peerCount=1,filter[3],filterCount;
static bool refuseFilter;
static int ble_gap_wl_set(const ble_addr_t* list,uint8_t count){
    assert(count>=1 && count<=3);
    if(refuseFilter)return 1;
    filterCount=count;
    for(int i=0;i<count;i++)filter[i]=list[i].address;
    return 0;
}
static unsigned sent[5],releases[5];
static uint8_t lastNotification[8],output[16],fromStm[96];
static unsigned rxat,rxend;
static uint32_t millis(){return ticks;}
static void delay(int ms){ticks+=ms;}
static uint32_t esp_random(){return 1234;}
enum { SERIAL_8N1=8,GPIO_NUM_4=4,ESP_GPIO_WAKEUP_GPIO_LOW=0,ESP_OK=0, BLE_HS_CONN_HANDLE_NONE=65535,
       BLE_HS_IO_NO_INPUT_OUTPUT=3,BLE_SM_PAIR_KEY_DIST_ENC=1,BLE_SM_PAIR_KEY_DIST_ID=2 };
static void gpio_pullup_en(int p){assert(p==4);}
static int gpio_get_level(int p){return 1;}
static int esp_deep_sleep_enable_gpio_wakeup(uint64_t m,int e){assert(m==16&&e==0);return 0;}
static void esp_deep_sleep_start(){sleeping=true;}
#define portMUX_TYPE int
#define portMUX_INITIALIZER_UNLOCKED 0
#define portENTER_CRITICAL(x) ((void)0)
#define portEXIT_CRITICAL(x) ((void)0)
struct SerialMock{
    void setRxBufferSize(int n){}
    void begin(int n,int cfg,int rx,int tx){assert(n==115200&&cfg==8&&rx==4&&tx==5);}
    int available(){return rxat<rxend;}
    int read(){return available()?fromStm[rxat++]:-1;}
    void write(uint8_t *p,int n){assert(n==16);memcpy(output,p,16);}
    void flush(){}
} Serial1;
struct NimBLEConnInfo{
    bool auth=true;
    uint16_t getConnHandle(){return 52;}
    bool isEncrypted(){return auth;}
    bool isBonded(){return auth;}
};
struct NimBLECharacteristic;
struct NimBLECharacteristicCallbacks{
    virtual void onWrite(NimBLECharacteristic*,NimBLEConnInfo&){}
    virtual void onSubscribe(NimBLECharacteristic*,NimBLEConnInfo&,uint16_t){}
};
struct NimBLEServer;
struct NimBLEServerCallbacks{
    virtual void onConnect(NimBLEServer*,NimBLEConnInfo&){}
    virtual void onDisconnect(NimBLEServer*,NimBLEConnInfo&,int){}
    virtual void onAuthenticationComplete(NimBLEConnInfo&){}
};
struct NimBLEServer{
    NimBLEServerCallbacks *cb;
    void updateConnParams(uint16_t,int,int,int,int){}
    void disconnect(uint16_t h){assert(h==52);stopRequested=true;}
    void setCallbacks(NimBLEServerCallbacks *p,bool){cb=p;}
    bool start(){return true;}
    void advertiseOnDisconnect(bool){}
} fakeServer;
struct NimBLEAdvertising{
    void setAppearance(int a){assert(a==0x03c1);}
    void addServiceUUID(int n){assert(n==0x1812);}
    void setName(const char *s){assert(!strcmp(s,"Shiguang L12"));}
    void setMinInterval(int n){}
    void setMaxInterval(int n){}
    void enableScanResponse(bool){}
    bool isAdvertising(){return adv;}
    void stop(){adv=false;}
    bool start(){adv=true;return true;}
    void setScanFilter(bool a,bool b){restricted=b;}
} fakeAdv;
struct NimBLEDevice{
    static bool init(const char*){stack=true;return true;}
    static bool deinit(bool){stack=false;return true;}
    static void startSecurity(uint16_t n){}
    static void setPower(int){}
    static void setSecurityIOCap(int){}
    static void setSecurityAuth(bool a,bool b,bool c){assert(a&&!b&&c);}
    static void setSecurityInitKey(int){}
    static void setSecurityRespKey(int){}
    static NimBLEServer* createServer(){return &fakeServer;}
    static NimBLEAdvertising* getAdvertising(){return &fakeAdv;}
    static int getNumBonds(){return bonds?peerCount:0;}
    static MockAddress getBondedAddress(int i){return {{peers[i]}};}

};
struct FakeValue{int size(){return 1;} uint8_t operator[](int){return 3;}};
struct NimBLECharacteristic{
    int id;
    NimBLECharacteristicCallbacks *cb;
    unsigned len;
    void setValue(uint8_t *p,unsigned n){
        len=n;
        for(unsigned i=0;i<n;i++)assert(p[i]==0);
    }
    FakeValue getValue(){return {};}
    int getUUID(){return 0x1812;}
    void setCallbacks(NimBLECharacteristicCallbacks *p){cb=p;}
    bool notify(const uint8_t *p,unsigned n,uint16_t conn){
        assert(n==sg_len(id)&&conn==52);
        if(failNotify)return false;
        uint8_t z[8]={0};
        if(denyNeutral==id && !memcmp(p,z,n))return false;
        sent[id]++;
        if(!memcmp(p,z,n))releases[id]++;
        memcpy(lastNotification,p,n);
        return true;
    }
} chars[5];
struct NimBLEHIDDevice{
    explicit NimBLEHIDDevice(NimBLEServer*){}
    void setManufacturer(const char*){}
    void setPnp(int,int vid,int pid,int){assert(vid==0x5347&&pid==0x5c12);}
    void setHidInfo(int,int){}
    void setBatteryLevel(uint8_t level,bool notify){assert(!notify);battery=level;}
    void setReportMap(uint8_t*,int len){assert(len>130);}
    NimBLECharacteristic *getInputReport(int n){chars[n].id=n;return chars+n;}
    NimBLECharacteristic *getOutputReport(int){return chars;}
    NimBLECharacteristic *getHidService(){return chars;}
};
#include "main.cpp"
static void exchange(uint8_t type,uint8_t seq,uint16_t epoch,uint8_t first=0){
    sg_frame_t f;
    uint8_t data[8]={first,1,0x0d,0xff,1};
    sg_build(&f,type,seq,epoch,data);
    rxat=0;rxend=16;memcpy(fromStm,f.v,16);
    memset(output,0,sizeof output);loop();
    assert(output[0]==0xd6 && output[2]==SG_REPLY && output[3]==seq && output[9]==type);
    assert(sg_crc(output,14)==sg_u16(output+14));
}
static void corruption(){
    sg_frame_t f;
    uint8_t p[8]={0xd6,0x4c,0,1,2,3,0xd6,0x4c};
    sg_build(&f,SG_INPUT+2,99,0x1624,p);
    for(int k=0;k<128;k++){
        sg_reader_t test={};
        for(int i=0;i<16;i++){
            uint8_t x=f.v[i];if(k/8==i)x^=1u<<(k%8);
            assert(!sg_feed(&test,x));
        }
        int frames=0;for(uint8_t x:f.v)frames+=sg_feed(&test,x);
        assert(frames==1&&!memcmp(f.v,test.frame.v,16));
    }
    for(int k=0;k<16;k++){
        sg_reader_t test={};
        for(int i=0;i<16;i++)if(i!=k)assert(!sg_feed(&test,f.v[i]));
        int frames=0;for(uint8_t x:f.v)frames+=sg_feed(&test,x);
        assert(frames==1);
    }
    puts("PASS - 128 single-bit corruptions and 16 missing-byte positions rejected, next frame recovered");
}
int main(){
    corruption();
    assert(padDisabled);
    setup();
    assert(padDisabled&&highImpedance);
    puts("PASS - simulated C3 application releases IO18/19 for the ROM-only USB path");
    exchange(SG_HELLO,1,0,SG_SYNC);
    assert(!enabled && !stack && !adv);
    exchange(SG_HELLO,2,0,SG_SYNC|SG_RADIO);
    loop();assert(adv&&!restricted&&stack&&pairing);
    assert(chars[0].len==1 && battery==0);
    for(int i=1;i<=4;i++)assert(chars[i].len==sg_len(i));
    puts("PASS - 1-byte keyboard LED output and no-battery BAS initialized to zero without notification");
    adv=false;
    NimBLEConnInfo peer;
    fakeServer.cb->onConnect(server,peer);
    loop();assert(!ready);
    exchange(SG_INPUT+1,3,receiver.epoch,5);assert(!sent[1]&&!(output[6]&SG_ACK));
    bonds=true;
    fakeServer.cb->onAuthenticationComplete(peer);
    for(int i=1;i<=4;i++)chars[i].cb->onSubscribe(chars+i,peer,1);
    chars[0].cb->onWrite(chars,peer);
    ticks+=520;loop();
    for(int i=1;i<=4;i++)assert(sent[i]==1&&releases[i]==1);
    assert(ready&&current.leds==3);
    uint16_t epoch=receiver.epoch;
    exchange(SG_INPUT+2,4,epoch,1);
    assert((output[6]&SG_ACK)&&sent[2]==2&&lastNotification[3]==255);
    exchange(SG_INPUT+2,4,epoch,1);assert(sent[2]==2);
    failNotify=true;exchange(SG_INPUT+3,5,epoch,0x81);
    assert((output[6]&SG_BUSY)&&sent[3]==1);
    failNotify=false;exchange(SG_INPUT+3,5,epoch,0x81);assert(sent[3]==2);
    exchange(SG_INPUT+4,6,epoch,0xe9);assert(sent[4]==2);
    exchange(SG_INPUT+1,7,epoch,5);assert(sent[1]==2);
    puts("PASS - encrypted subscription gate, neutral baseline, 4 reports, retry without duplicated wheel motion");
    // Unsubscribe and immediately resubscribe before the bridge has run.
    // The prior UART generation may not be used for this input.
    unsigned oldReleases[5];
    memcpy(oldReleases,releases,sizeof releases);
    chars[2].cb->onSubscribe(chars+2,peer,0);
    chars[2].cb->onSubscribe(chars+2,peer,1);
    exchange(SG_INPUT+2,81,epoch,1);
    assert(!(output[6]&SG_ACK) && ready && epoch!=receiver.epoch && output[7]==15);
    for(int i=1;i<=4;i++)assert(releases[i]==oldReleases[i]+1);
    epoch=receiver.epoch;
    chars[2].cb->onSubscribe(chars+2,peer,1);
    exchange(SG_INPUT+2,82,epoch,1);
    assert((output[6]&SG_ACK) && epoch==receiver.epoch);
    puts("PASS - fast resubscription flushes old input, renewed report generation works, duplicate subscription is idempotent");
    // Dropping only keyboard subscriptions must block input even when
    // the media characteristic is still subscribed.
    chars[1].cb->onSubscribe(chars+1,peer,0);loop();assert(!ready);
    exchange(SG_INPUT+4,83,receiver.epoch,0xe9);
    assert(!(output[6]&SG_ACK)&&output[7]==14);
    chars[1].cb->onSubscribe(chars+1,peer,1);loop();
    assert(ready && receiver.epoch!=epoch && zeroed==15);epoch=receiver.epoch;
    puts("PASS - keyboard unsubscribe blocks all input until keyboard subscription is re-established");
    ticks+=SG_RELEASE_MS+10;loop();
    assert(!enabled&&!ready&&stopping);
    for(int i=1;i<=4;i++)assert(releases[i]>=2);
    ticks+=80;loop();assert(stopRequested);
    fakeServer.cb->onDisconnect(server,peer,1);loop();assert(!online());
    exchange(SG_HELLO,8,0,SG_SYNC|SG_RADIO);
    peerCount=3;
    loop();assert(restricted&&adv&&!pairing && filterCount==3);
    for(int i=0;i<3;i++)assert(filter[i]==peers[i]);
    adv=false;peerCount=2;peers[0]=0x78;peers[1]=0x90;refuseFilter=true;
    advertise();assert(!adv);
    refuseFilter=false;advertise();
    assert(adv&&restricted&&filterCount==2&&filter[0]==0x78&&filter[1]==0x90);
    puts("PASS - one active connection, replacement of saved peer list, no advertising if list update fails");
    adv=false;fakeServer.cb->onConnect(server,peer);
    fakeServer.cb->onAuthenticationComplete(peer);
    chars[1].cb->onSubscribe(chars+1,peer,1);
    ticks+=530;loop();assert(ready);
    exchange(SG_INPUT+1,9,epoch,5);assert(!(output[6]&SG_ACK));
    exchange(SG_INPUT+2,10,receiver.epoch,1);assert(!(output[6]&SG_ACK));
    assert(output[7]==1);
    // Host restores reports at different times. Deny the media neutral
    // once the keyboard is already ready, but allow non-neutral data.
    uint16_t joined=receiver.epoch;
    chars[4].cb->onSubscribe(chars+4,peer,1);
    const unsigned beforeMedia=sent[4];
    denyNeutral=4;
    exchange(SG_INPUT+4,84,joined,0xe9);
    assert(ready && receiver.epoch==joined && output[7]==1 && !(output[6]&SG_ACK));
    assert(sent[4]==beforeMedia);
    chars[2].cb->onSubscribe(chars+2,peer,1);
    exchange(SG_INPUT+2,85,joined,1);
    assert((output[6]&SG_ACK)&&output[7]==3&&sent[4]==beforeMedia);
    denyNeutral=0;
    exchange(SG_INPUT+4,86,joined,0xe9);
    assert((output[6]&SG_ACK)&&output[7]==11&&sent[4]==beforeMedia+2);
    chars[3].cb->onSubscribe(chars+3,peer,1);
    exchange(SG_INPUT+3,87,joined,0x82);
    assert((output[6]&SG_ACK)&&output[7]==15&&receiver.epoch==joined);
    puts("PASS - staggered keyboard, media, wheel and system subscriptions and per-report retry of failed neutral");
    exchange(SG_HELLO,11,0,SG_SYNC);
    ticks+=100;loop();fakeServer.cb->onDisconnect(server,peer,1);loop();
    ticks+=3000;loop();assert(!stack&&sleeping);
    puts("PASS - timeout released all reports, bonded-only reconnect, stale command rejected and deep sleep requested");
    return 0;
}
