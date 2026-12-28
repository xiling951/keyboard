#pragma once
#include <stdint.h>
#include <string.h>

// Wire format SG01. All 16-bit actions are little-endian. 0 disables a slot.
struct Profile {
    char magic[4];
    uint16_t keys[4][24];  // E1..4 push, K1..12, then E1 CCW/CW ... E4 CCW/CW
    uint16_t macros[16][8];
    uint8_t rgb[20][3];    // RGB logical order, encoded as GRB on the wire
    int8_t step[4];        // sign selects direction, magnitude is edges per detent
    uint8_t level;
    uint8_t effect;        // 0 off, 1 static, 2 breathe, 3 react
};
static_assert(sizeof(Profile)==518,"Unexpected alignment");
inline bool ordinary(uint16_t a) {
    unsigned k=a&255;
    if (!a) return true;
    if (a<0x1000) return (k>=4 && k<=101) || (k>=104 && k<=115);
    switch(a) {
    case 0x10b5: case 0x10b6: case 0x10cd: case 0x10e2:
    case 0x10e9: case 0x10ea: case 0x2001: case 0x2002: return true;
    default: return false;
    }
}
inline bool valid(const Profile &p) {
    if(memcmp(p.magic,"SG01",4) || p.level>16 || p.effect>3) return false;
    for(int v:p.step) if(v!=1 && v!=2 && v!=4 && v!=-1 && v!=-2 && v!=-4) return false;
    for(auto &row:p.keys) for(auto a:row) {
        if(!ordinary(a) && !(a>=0x3000 && a<0x3010) && !(a>=0x4000 && a<=0x4004)
           && !(a>=0x5000 && a<=0x5002)) return false;
    }
    for(auto &row:p.macros) for(auto a:row) if(!ordinary(a)) return false;
    return true;
}
inline void defaults(Profile &p) {
    memset(&p,0,sizeof p);
    memcpy(p.magic,"SG01",4);
    static const uint16_t base[] = {
        0x10e2,74,0x0127,0x0117, 0x011d,0x011c,0x0106,0x0119,
        0x0116,0x0109,0x0a16,0x0807, 0x10b6,0x10cd,0x10b5,0x050d,
        0x10ea,0x10e9,0x2001,0x2002,0x012d,0x012e,0x032b,0x012b
    };
    for(auto &row:p.keys) memcpy(row,base,sizeof base);
    static const uint16_t presets[3][12] = {
        {0x0104,0x0106,0x0119,0x011b,0x0105,0x010c,0x0118,0x0116,0x011d,0x031d,0x3000,0x4000},
        {62,0x023e,41,0x010f,74,75,78,77,80,44,79,0x4000},
        {41,82,74,75,80,81,79,78,43,40,77,0x4000}
    };
    for(int i=0;i<3;i++) memcpy(p.keys[i+1]+4,presets[i],sizeof presets[0]);
    p.macros[0][0]=0x0104; p.macros[0][1]=0x0106; // select all + copy
    const uint8_t colors[4][3]={{255,212,144},{91,221,164},{255,63,74},{59,134,120}};
    for(int i=0;i<20;i++) memcpy(p.rgb[i], colors[i==11?2:i==9?1:i>=12?3:0],3);
    for(auto &v:p.step) v=4;
    p.level=6; p.effect=1;
}
inline int hexDigit(char c){
    if(c>='0'&&c<='9')return c-'0';
    if(c>='a'&&c<='f')return c-'a'+10;
    if(c>='A'&&c<='F')return c-'A'+10;
    return -1;
}
inline bool decode(const char *s,Profile &dst) {
    if(strlen(s)!=2*sizeof(Profile)) return false;
    auto b=reinterpret_cast<uint8_t*>(&dst);
    for(unsigned i=0;i<sizeof(Profile);i++) {
        int h=hexDigit(s[2*i]),l=hexDigit(s[2*i+1]);
        if(h<0||l<0)return false;
        b[i]=16*h+l;
    }
    return valid(dst);
}
