#pragma once
#include "profile.h"

// Host and device share this implementation. VIA v2, version 10 keycodes.
// Rows 0..3 are the physical matrix; 4..5 are eight encoder directions.
namespace sgvia {
static const uint16_t actions[][2]={
    {0x00a8,0x10e2},{0x00a9,0x10e9},{0x00aa,0x10ea},{0x00ab,0x10b5},
    {0x00ac,0x10b6},{0x00ae,0x10cd},{0x00f9,0x2001},{0x00fa,0x2002},
    {0x5cc3,0x5000},{0x5cc9,0x5001},{0x5cca,0x5002},{0x0001,0x4004}
};
inline uint16_t toVia(uint16_t a){
    if(a<0x1000)return a;
    if(a>=0x3000&&a<=0x300f)return 0x5f12+(a&15);
    if(a>=0x4000&&a<=0x4003)return 0x5000+(a&3);
    for(const auto &pair:actions)if(a==pair[1])return pair[0];
    return 0xffff;
}
inline uint16_t fromVia(uint16_t k){
    if(k<0x1000 && ordinary(k))return k;
    if(k>=0x5f12&&k<=0x5f21)return 0x3000+(k-0x5f12);
    if(k>=0x5000&&k<=0x5003)return 0x4000+(k&3);
    for(const auto &pair:actions)if(k==pair[0])return pair[1];
    return 0xffff;
}
inline uint16_t big(const uint8_t *b){return (uint16_t(b[0])<<8)|b[1];}
inline void put(uint8_t *b,uint16_t v){b[0]=v>>8;b[1]=v&255;}

// Old VIA uses one-byte Tap/Down/Up opcodes and a terminating zero per macro.
// Convert to a bounded list of physical shortcuts, the same model used by SG01.
struct Via {
    static constexpr unsigned capacity=2352; // multiple of 28, >=16*(8*18+1)+1
    uint8_t buf[capacity]={};
    bool writing=false;
    void exportMacros(const Profile &p){
        memset(buf,0,sizeof buf);
        unsigned n=0;
        for(const auto &row:p.macros){
            for(uint16_t a:row)if(a){
                uint16_t k=toVia(a);
                for(int j=0;j<4;j++)if(k&(256<<j)){buf[n++]=2;buf[n++]=0xe0+j;}
                buf[n++]=1;buf[n++]=k&255;
                for(int j=3;j>=0;j--)if(k&(256<<j)){buf[n++]=3;buf[n++]=0xe0+j;}
            }
            n++;
        }
    }
    static uint16_t ascii(uint8_t c){
        if(c>='a'&&c<='z')return c-'a'+4;
        if(c>='A'&&c<='Z')return 0x204+(c-'A');
        if(c>='1'&&c<='9')return c-'1'+30;
        if(c=='0')return 39;
        if(c==' ')return 44;
        if(c=='\n'||c=='\r')return 40;
        if(c=='\t')return 43;
        const char *punct="-=[]\\;'x,./";
        const char *alt="_+{}|:\"~<>?";
        const char *digits="!@#$%^&*()";
        const uint8_t codes[]={45,46,47,48,49,51,52,53,54,55,56};
        if(c==96)return 53;
        for(unsigned i=0;i<sizeof codes;i++){
            if(i!=7 && c==punct[i])return codes[i];
            if(c==alt[i])return 0x200+codes[i];
        }
        for(int i=0;i<10;i++)if(c==digits[i])return 0x200+30+i;
        return 0xffff;
    }
    bool importMacros(Profile &p){
        uint16_t decoded[16][8]={};
        unsigned pos=0;
        for(auto &row:decoded){
            uint16_t mods=0;unsigned n=0;
            uint8_t depressed=0;
            while(pos<capacity&&buf[pos]){
                uint8_t op=buf[pos++]; uint16_t action;
                if(op<=3){
                    if(pos>=capacity||!buf[pos])return false;
                    uint8_t k=buf[pos++];
                    if(k>=0xe0&&k<=0xe3){
                        uint16_t bit=256<<(k-0xe0);
                        if(op==2){if(mods&bit)return false;mods|=bit;}
                        else if(op==3){if(!(mods&bit))return false;mods&=~bit;}
                        else return false;
                        continue;
                    }
                    if(op==3){if(depressed!=k)return false;depressed=0;continue;}
                    if(depressed)return false;
                    if(op==2)depressed=k;
                    action=fromVia(k);
                    if(action>=0x1000&&mods)return false;
                }else action=ascii(op);
                action|=mods;
                if(!ordinary(action)||!action||n==8)return false;
                row[n++]=action;
            }
            if(pos>=capacity||mods||depressed)return false;
            pos++;
        }
        memcpy(p.macros,decoded,sizeof decoded);
        return true;
    }
    // Returns true only when the caller must persist a validated new profile.
    bool command(Profile &p,uint8_t *b,uint32_t uptime,uint32_t pressed){
        const unsigned offset=big(b+1),size=b[3];
        switch(b[0]){
        case 0x01:put(b+1,10);return false;
        case 0x02:
            if(b[1]==1){put(b+2,uptime>>16);put(b+4,uptime);return false;}
            if(b[1]==2){memset(b+2,0,4);return false;}
            if(b[1]==3){for(int i=0;i<6;i++)b[2+i]=(pressed>>(4*i))&15;return false;}
            break;
        case 0x03:if(b[1]==2)return false;break; // fixed geometry, no layout choices
        case 0x04:case 0x05:case 0x14:case 0x15:{
            bool rotary=b[0]>=0x14;
            if(b[1]>=4 || b[2]>=(rotary?4:6) || b[3]>=(rotary?2:4))break;
            int slot=rotary?16+2*b[2]+b[3]:4*b[2]+b[3];
            uint16_t &a=p.keys[b[1]][slot];
            if(!(b[0]&1)){put(b+4,toVia(a));return false;}
            uint16_t v=fromVia(big(b+4));
            if(v==0xffff)break;
            a=v;return true;
        }
        case 0x06:{
            Profile initial;defaults(initial);
            memcpy(p.keys,initial.keys,sizeof p.keys);return true;
        }
        case 0x0c:b[1]=16;return false;
        case 0x0d:put(b+1,capacity);return false;
        case 0x0e:
            if(size>28||offset+size>capacity)break;
            if(!writing)exportMacros(p);
            memcpy(b+4,buf+offset,size);return false;
        case 0x0f:
            if(size>28||!size||offset+size>capacity)break;
            if(offset==capacity-1&&size==1){
                if(b[4]==255){writing=true;memset(buf,0,sizeof buf);return false;}
                if(b[4]||!writing)break;
                writing=false;
                if(importMacros(p))return true;
                break;
            }
            if(!writing)break;
            memcpy(buf+offset,b+4,size);return false;
        case 0x10:
            // VIA sends reset immediately before its write transaction. Preserve
            // current macros until the final packet passes validation.
            writing=false;memset(buf,0,sizeof buf);return false;
        case 0x11:b[1]=4;return false;
        case 0x12:case 0x13:{
            if(size>28||!size||((offset|size)&1)||offset+size>192)break;
            uint16_t values[14];
            for(unsigned i=0;i<size/2;i++){
                unsigned n=offset/2+i;
                if(b[0]==0x12)put(b+4+2*i,toVia(p.keys[n/24][n%24]));
                else{
                    values[i]=fromVia(big(b+4+2*i));
                    if(values[i]==0xffff){b[0]=0xff;return false;}
                }
            }
            if(b[0]==0x12)return false;
            for(unsigned i=0;i<size/2;i++){
                unsigned n=offset/2+i;p.keys[n/24][n%24]=values[i];
            }
            return true;
        }
        default:break;
        }
        b[0]=0xff;return false;
    }
};
} // namespace sgvia
