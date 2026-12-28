// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include "sg_wire.h"
// One session for each connected, encrypted subscriber generation. Retried
// packets are acknowledged without repeating relative mouse or wheel motion.
struct Receiver {
    uint16_t epoch=1;
    bool fresh=false;
    sg_frame_t last{};
    void renew(){
        if(++epoch==0)epoch=1;
        fresh=false;
    }
    uint8_t input(const sg_frame_t &f,bool ready,uint8_t subscribed,
                  bool (*notify)(uint8_t,const uint8_t*,uint8_t)){
        uint8_t id=f.v[2]-SG_INPUT;
        uint8_t n=sg_len(id);
        if(!n||!ready||sg_u16(f.v+4)!=epoch||!(subscribed&(1u<<(id-1))))return 0;
        if(fresh&&!memcmp(&last,&f,sizeof f))return SG_ACK;
        if(!notify(id,f.v+6,n))return SG_BUSY;
        last=f;fresh=true;
        return SG_ACK;
    }
};
