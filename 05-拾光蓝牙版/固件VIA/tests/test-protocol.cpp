#include <assert.h>
#include <stdio.h>
#include "../src/via.h"
using namespace sgvia;
static Via via;
static Profile p;
static uint8_t b[32],image[Via::capacity];
static uint8_t *frame(unsigned cmd,uint16_t off=0,unsigned len=0) {
    memset(b,0,sizeof b);b[0]=cmd;put(b+1,off);b[3]=len;return b;
}
static void run(bool writes=false, bool ok=true){
    const int cmd=b[0];
    Profile old=p;
    bool change=via.command(p,b,0x12345678,0x317eda);
    assert(change==writes);
    if(!writes)assert(memcmp(&old,&p,sizeof p)==0);
    assert(b[0]==(ok?cmd:255));
    assert(valid(p));
}
static void readMacros(){
    for(unsigned i=0;i<sizeof image;i+=28){
        frame(14,i,28);run();memcpy(image+i,b+4,28);
    }
}
static void writeMacros(unsigned len,bool ok){
    frame(16);run();
    frame(15,Via::capacity-1,1);b[4]=255;run();
    for(unsigned i=0;i<len;i+=28){
        unsigned n=(len-i<28?len-i:28);
        frame(15,i,n);memcpy(b+4,image+i,n);run();
    }
    frame(15,Via::capacity-1,1);run(ok,ok);
}
int main(){
    defaults(p);
    frame(1);run();assert(big(b+1)==10);
    frame(17);run();assert(b[1]==4);
    frame(2);b[1]=1;run();assert(big(b+2)==0x1234&&big(b+4)==0x5678);
    frame(2);b[1]=3;run();assert(!memcmp(b+2,"\x0a\x0d\x0e\x07\x01\x03",6));
    frame(12);run();assert(b[1]==16);
    frame(13);run();assert(big(b+1)==Via::capacity);
    puts("PASS - version 10, uptime, 6x4 switch state, four layers, 16 macro slots");
    unsigned supported=0;
    for(unsigned k=0;k<=65535;k++){
        uint16_t a=fromVia(k);
        if(a==0xffff)continue;
        assert(toVia(a)==k);
        p.keys[0][0]=a;assert(valid(p));supported++;
    }
    printf("PASS - %u distinct supported keycodes round-trip\n",supported);
    defaults(p);
    for(int i=0;i<96;i++){
        frame(4);b[1]=i/24;b[2]=i%24/4;b[3]=i%4;run();
        assert(big(b+4)==toVia(p.keys[i/24][i%24]));
        b[0]=5;put(b+4,0x106);run(true);
        assert(p.keys[i/24][i%24]==0x106);
    }
    for(int i=0;i<32;i++){
        frame(21);b[1]=i/8;b[2]=i%8/2;b[3]=i%2;put(b+4,0xa9);run(true);
        b[0]=20;run();assert(big(b+4)==0xa9);
        assert(p.keys[i/8][16+i%8]==0x10e9);
    }
    frame(6);run(true);
    for(int i=0;i<192;i+=28){
        int n=i+28<=192?28:192-i;
        frame(18,i,n);run();
        for(int j=0;j<n/2;j++){
            int k=i/2+j;
            assert(big(b+4+2*j)==toVia(p.keys[k/24][k%24]));
            put(b+4+2*j,0x5000+k%4);
        }
        b[0]=19;run(true);
    }
    for(int i=0;i<96;i++)assert(p.keys[i/24][i%24]==0x4000+i%4);
    frame(19,0,6);put(b+4,43);put(b+6,0xffff);run(false,false);
    frame(18,3,2);run(false,false);frame(19,192,2);run(false,false);
    frame(18,8,29);run(false,false);frame(5);b[1]=4;run(false,false);
    frame(21);b[2]=4;run(false,false);frame(11);run(false,false);
    puts("PASS - 96 slots, 32 encoder actions, 28-byte batches, invalid ranges and codes");
    defaults(p);readMacros();
    uint8_t first[]={2,0xe0,1,4,3,0xe0,2,0xe0,1,6,3,0xe0,0};
    assert(!memcmp(image,first,sizeof first));
    for(auto &row:p.macros)for(auto &k:row)k=0xf04;
    Profile all=p;readMacros();defaults(p);writeMacros(2320,true);
    assert(!memcmp(p.macros,all.macros,sizeof p.macros));
    memcpy(image,"Bc3_!@~?",8);image[8]=0;writeMacros(9,true);
    assert(p.macros[0][0]==0x205&&p.macros[0][1]==6&&p.macros[0][2]==32);
    assert(p.macros[0][3]==0x22d&&p.macros[0][6]==0x235&&p.macros[0][7]==0x238);
    memset(image,'X',9);writeMacros(9,false);
    image[0]=2;image[1]=0xe0;writeMacros(2,false);
    image[0]=1;image[1]=0;writeMacros(2,false);
    frame(14,Via::capacity-1,2);run(false,false);
    frame(15,Via::capacity-1,1);run(false,false);
    puts("PASS - stock macro, maximum capacity, ASCII, invalid and partial transactions");
}
