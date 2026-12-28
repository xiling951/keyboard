// SPDX-License-Identifier: GPL-2.0-or-later
// The two processors use the same on-wire definition. No struct casts, padding
// or native word ordering. Payloads are always eight bytes, short ones zero padded.
#pragma once
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
enum {
    SG_BYTES=16, SG_HELLO=0x20, SG_INPUT=0x30, SG_REPLY=0x50,
    SG_KBD=1, SG_MOUSE=2, SG_SYSTEM=3, SG_MEDIA=4,
    SG_RADIO=1, SG_SYNC=2, SG_PAIR=4,
    SG_ACK=1, SG_BUSY=2, SG_READY=4, SG_BONDED=8, SG_OPEN=16, SG_CONNECTED=32,
    SG_RETRY_MS=16, SG_POLL_MS=100, SG_LINK_TIMEOUT_MS=550, SG_RELEASE_MS=1050
};
typedef struct { uint8_t v[SG_BYTES]; } sg_frame_t;
typedef struct { sg_frame_t frame; uint8_t count; } sg_reader_t;
static inline uint8_t sg_len(uint8_t id) {
    return id==SG_KBD ? 8 : id==SG_MOUSE ? 5 : (id==SG_MEDIA || id==SG_SYSTEM) ? 2 : 0;
}
static inline uint16_t sg_crc(const uint8_t *data, unsigned n) {
    uint16_t crc=0xffff;
    while(n--) {
        crc^=(uint16_t)(*data++)<<8;
        for(int k=0;k<8;k++)crc=(uint16_t)((crc<<1)^((crc&0x8000)?0x1021:0));
    }
    return crc;
}
static inline uint16_t sg_u16(const uint8_t *p){return (uint16_t)p[0]|((uint16_t)p[1]<<8);}
static inline void sg_put16(uint8_t *p, uint16_t v){p[0]=(uint8_t)v;p[1]=(uint8_t)(v>>8);}
static inline void sg_build(sg_frame_t *f, uint8_t type, uint8_t seq, uint16_t token, const uint8_t data[8]){
    uint8_t *p=f->v;
    p[0]=0xd6; p[1]=0x4c; p[2]=type; p[3]=seq;
    sg_put16(p+4,token);memcpy(p+6,data,8);sg_put16(p+14,sg_crc(p,14));
}
// Re-search even inside a bad frame so a missing byte cannot consume the next start marker.
static inline bool sg_feed(sg_reader_t *r, uint8_t x){
    uint8_t *p=r->frame.v;
    if(!r->count && x!=0xd6)return false;
    if(r->count==1&&x!=0x4c){r->count=(x==0xd6);return false;}
    p[r->count++]=x;
    if(r->count<SG_BYTES)return false;
    r->count=0;
    if(sg_crc(p,14)==sg_u16(p+14))return true;
    for(uint8_t i=1;i<SG_BYTES;i++){
        if(p[i]!=0xd6||(i<SG_BYTES-1&&p[i+1]!=0x4c))continue;
        r->count=SG_BYTES-i;memmove(p,p+i,r->count);break;
    }
    return false;
}
static inline bool sg_due(uint32_t now,uint32_t when){return (int32_t)(now-when)>=0;}
