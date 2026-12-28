"""Render the original project key map as an SVG data chart and CSV from the verified VIA layout."""
from pathlib import Path
from html import escape
import csv,json
root=Path(__file__).resolve().parents[1]
via=root/"VIA"
data=json.loads((via/"Factory.layout.json").read_text("utf8"))
layers=data["layers"];enc=data['encoders'];mac=data['macros']
alias={"KC_MUTE":"静音","KC_MPLY":"播放 / 暂停","KC_MSEL":"媒体选择","KC_DEL":"Delete",
       "KC_VOLD":"音量 −","KC_VOLU":"音量 +","KC_MPRV":"上一曲","KC_MNXT":"下一曲",
       "KC_MRWD":"倒退","KC_MFFD":"快进","KC_MS_WH_UP":"上滚","KC_MS_WH_DOWN":"下滚",
       "KC_BSPC":"退格","KC_DOT":"小数点","KC_ENT":"Enter","KC_HOME":"Home",
       "LCTL(KC_MINS)":"Ctrl + −","LCTL(KC_EQL)":"Ctrl + =","LCTL(KC_0)":"Ctrl + 0",
       "LCTL(LSFT(KC_TAB))":"上一标签","LCTL(KC_TAB)":"下一标签","LCTL(KC_T)":"新标签",
       "LCTL(KC_Z)":"撤销","LCTL(KC_Y)":"重做","LCTL(KC_C)":"复制","LCTL(KC_V)":"粘贴",
       "LCTL(KC_S)":"保存","LCTL(KC_F)":"查找","LGUI(LSFT(KC_S))":"区域截图",
       "LGUI(KC_D)":"显示桌面","LCTL(LALT(KC_J))":"心形键","TO(0)":"回到 L0"}
short={"KC_MPRV":"媒体","KC_MNXT":"媒体","KC_MPLY":"媒体","LCTL(KC_Z)":"Ctrl+Z",
       "LCTL(KC_Y)":"Ctrl+Y","LCTL(KC_C)":"Ctrl+C","LCTL(KC_V)":"Ctrl+V",
       "LCTL(KC_S)":"Ctrl+S","LCTL(KC_F)":"Ctrl+F","LGUI(LSFT(KC_S))":"Win+Shift+S",
       "LGUI(KC_D)":"Win+D","LCTL(LALT(KC_J))":"Ctrl+Alt+J","TO(0)":"TO(0)"}
new_mac={
    "{KC_LCTL,KC_C}":("复制","Ctrl+C"),"{KC_LCTL,KC_A}":("全选","Ctrl+A"),
    "{KC_LCTL,KC_F}":("查找","Ctrl+F"),"{KC_F3}":("下一处","F3"),
    "{KC_LCTL,KC_LEFT}":("前一词","Ctrl+←"),"{KC_LCTL,KC_RGHT}":("后一词","Ctrl+→"),
    "{KC_HOME}":("行首","Home"),"{KC_END}":("行尾","End"),
    "{KC_LCTL,KC_HOME}":("文首","Ctrl+Home"),"{KC_LCTL,KC_END}":("文末","Ctrl+End"),
    "{KC_LSFT,KC_F3}":("上一处","Shift+F3")}
def legend(code):
    if code.startswith("MACRO("):
        i=int(code[6:-1]);action,combo=new_mac[mac[i]]
        return f"M{i}  {action}",combo
    if code in alias:return alias[code],short.get(code,'')
    assert code.startswith("KC_") and code[3:].removeprefix("F").isdigit(),code
    return code[3:],""
# All captions and button legends are ordinary Unicode text.
mint="#C7EADD";cream="#FFFDF7";pine="#153E35";teal="#246A58";gray="#41655B";coral="#F8B5A3"
title=["阅读与编辑","功能键","数字与退格","Windows 常用"]
sub=["沿用公开槽位，宏动作重新设计","按键帽编号排列","使用主键区数字，无需 Num Lock","心形键只发组合键"]
out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1520 1648" width="1520" height="1648" role="img" aria-label="拾光 L12 四层键位表">',
     '<title>拾光 L12 · VIA 出厂布局</title>',
     '<style>text{font-family:"Microsoft YaHei","Noto Sans CJK SC","PingFang SC",sans-serif}</style>']
def rect(x,y,w,h,c,r=0):out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')
def txt(x,y,s,size=21,c=pine,weight=500,anchor="start"):
    out.append(f'<text x="{x}" y="{y}" fill="{c}" text-anchor="{anchor}" font-size="{size}" font-weight="{weight}">{escape(s)}</text>')
rect(0,0,1520,1648,"#F1EFE6")
rect(0,0,1520,190,pine)
txt(58,62,"拾光 L12   /   VIA 出厂键位",41,cream,700)
txt(58,108,"E2 + E3   按住 1.1 秒切层，L3 再切回 L0",24,mint)
txt(58,147,"E1 + E4   按住 1.1 秒切换 USB 与蓝牙",24,mint)
txt(790,58,"面对键盘时的编号",24,cream,600)
txt(790,100,"上排左 E1、右 E2",21,mint)
txt(790,138,"中间大旋钮 E3，最下方 E4",21,mint)
for x,y,idx,r in [(1256,43,1,20),(1342,43,2,20),(1299,101,3,26),(1299,159,4,25)]:
    out.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{coral if idx==4 else mint}"/>')
    txt(x,y+6,f"E{idx}",17,pine,700,"middle")
rows=[]
for l,layer in enumerate(layers):
    y=208+l*333
    rect(35,y,1450,316,cream,20)
    rect(58,y+18,65,40,pine,11);txt(90,y+46,f"L{l}",23,cream,700,"middle")
    txt(141,y+47,title[l],26,pine,700)
    txt(383,y+45,sub[l],18,gray)
    for j,code in enumerate(layer[:12]):
        a,h=legend(code)
        x=58+j%4*168; yy=y+72+j//4*78
        rect(x,yy,158,69,coral if j==11 and l in [0,3] else mint if l==0 else "#E1F0E9",11)
        txt(x+79,yy+(30 if h else 44),a,21 if len(a)<8 else 19,pine,650,"middle")
        if h:txt(x+79,yy+55,h,16,gray,500,"middle")
        rows.append([f"L{l}",f"K{j+1}",j//4,j%4,"按下",code,a,h,mac[j] if l==0 and j<11 else "",
                     "原图槽位，动作由本项目重建" if l==0 and j<11 else "原图可见" if l==0 else "本项目布局"])
    rect(758,y+25,2,265,"#DEE8DF")
    xs=[852,1006,1180,1360]
    for x,k in zip(xs,["旋钮","逆时针","按下","顺时针"]):txt(x,y+48,k,19,gray,550,"middle")
    for i in range(4):
        cy=y+97+i*56
        if not i%2:rect(786,cy-29,670,46,"#F0F5F0",8)
        txt(xs[0],cy+1,f"E{i+1}",20,teal,700,"middle")
        for n,(action,code) in enumerate(zip(["逆时针","按下","顺时针"],(enc[i][l][0],layer[i+12],enc[i][l][1]))):
            a,h=legend(code);txt(xs[n+1],cy+1,a,20,pine,500,"middle")
            rows.append([f"L{l}",f"E{i+1}",3 if n==1 else "",i if n==1 else "",action,code,a,h,"",
                        "原图功能组，机械动作由本项目定义" if not l else "本项目布局"])
txt(59,1579,"两旋钮在 150 毫秒内同时按稳。切换连接时建议先触 E1，E4 单独按压可能发出 Delete。",21,pine,600)
txt(59,1617,"此图由 Factory.layout.json 生成。宏 M11–M15 留空。L0 原宏内容未公开，其他层和物理动作分配均由本项目设计。",18,gray)
out.append("</svg>")
assert len(rows)==96
(via/"四层键位.svg").write_text("\n".join(out)+"\n",encoding="utf8")
with (via/"四层键位.csv").open('w',encoding="utf-8-sig",newline="") as stream:
    w=csv.writer(stream)
    w.writerow(["层","实体位置","矩阵行","矩阵列","动作","VIA 代码","说明","快捷键或类别","出厂宏表达式","依据"])
    w.writerows(rows)
print("PASS - 96 VIA actions exported from Factory.layout.json, 64 presses and 32 turns")
