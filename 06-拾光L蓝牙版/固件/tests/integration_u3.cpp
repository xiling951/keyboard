// SPDX-License-Identifier: GPL-2.0-or-later
#define main only_u3
#include "test_ble.cpp"
#undef main
static NimBLEConnInfo central;
extern "C" void peer_init(){setup();}
extern "C" void peer_connect(){
    assert(adv);
    adv=false;
    fakeServer.cb->onConnect(server,central);
    bonds=true;
    fakeServer.cb->onAuthenticationComplete(central);
    for(int i=1;i<=4;i++)chars[i].cb->onSubscribe(chars+i,central,1);
}
extern "C" void peer_down(){fakeServer.cb->onDisconnect(server,central,1);}
extern "C" bool peer_step(const uint8_t *input,uint8_t *reply){
    if(sleeping)return false;
    output[0]=0;
    if(input){memcpy(fromStm,input,16);rxat=0;rxend=16;}
    loop();
    if(!output[0])return false;
    memcpy(reply,output,16);
    return true;
}
extern "C" unsigned reports_sent(int id){return sent[id];}
extern "C" unsigned reports_released(int id){return releases[id];}
extern "C" bool peer_asleep(){return sleeping;}

extern "C" void peer_resubscribe(unsigned i){
    assert(i>=1&&i<=4);
    chars[i].cb->onSubscribe(chars+i,central,0);
    chars[i].cb->onSubscribe(chars+i,central,1);
}
