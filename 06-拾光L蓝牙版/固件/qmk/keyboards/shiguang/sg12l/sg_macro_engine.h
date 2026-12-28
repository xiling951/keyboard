// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <stdint.h>
#include <stdbool.h>
typedef struct{
    uint16_t pos,end;
    uint32_t due;
    uint8_t down[32];
    bool active;
} sg_macro_t;
typedef uint8_t (*sg_byte_t)(uint16_t offset);
enum { SG_END=0, SG_TAP=1, SG_DOWN=2, SG_UP=3, SG_DELAY=4, SG_ASCII=5, SG_BAD=6 };
typedef struct {uint8_t type;uint16_t value;} sg_op_t;
// VIA v3 stores 16 NUL-terminated strings. The final byte is a commit marker.
// Check the selected string's bounds before the first user action.
static inline bool sg_macro_locate(sg_macro_t *m, uint8_t id,uint16_t n,sg_byte_t get){
    if(id>=16||!n||get(n-1)!=0)return false;
    uint16_t cursor=0;
    while(id&&cursor<n){if(!get(cursor++))--id;}
    if(cursor>=n||!get(cursor))return false;
    m->pos=cursor;
    while(cursor<n && get(cursor))++cursor;
    m->end=cursor;return cursor<n;
}
static inline sg_op_t sg_macro_decode(sg_macro_t *m,sg_byte_t get){
    if(m->pos>=m->end)return (sg_op_t){SG_END,0};
    uint8_t code=get(m->pos++);
    if(code!=1)return (sg_op_t){code && code<128?SG_ASCII:SG_BAD,code};
    if(m->pos+1>=m->end)return (sg_op_t){SG_BAD,0};
    uint8_t kind=get(m->pos++);
    if(kind>=SG_TAP&&kind<=SG_UP){
        uint8_t arg=get(m->pos++);
        return (sg_op_t){arg?kind:SG_BAD,arg};
    }
    if(kind==SG_DELAY){
        uint32_t ms=0;
        uint16_t start=m->pos;
        while(m->pos<m->end){
            uint8_t digit=get(m->pos);
            if(digit<'0'||digit>'9')break;
            ms=ms*10+digit-'0';
            if(ms>65535)return (sg_op_t){SG_BAD,0};
            ++m->pos;
        }
        if(m->pos==start)return (sg_op_t){SG_BAD,0};
        if(m->pos<m->end && get(m->pos++)!='|')return (sg_op_t){SG_BAD,0};
        return (sg_op_t){SG_DELAY,(uint16_t)ms};
    }
    return (sg_op_t){SG_BAD,0};
}
