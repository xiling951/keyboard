"""Analytical checks only. No SPICE, device access, or compliance measurement.
All current values are in mA. The CH217A foldback interpolation is a sensitivity
exercise, not a substitute for the manufacturer's transient curve or a scope.
"""
import math
supply=3.6
pair=4*supply/(2.4*.99)
cols=4*supply/(3.3*.99)
chip=27.2+.345
group=chip+2*pair+cols
print(f"MODEL - STM32 + two phase rails + four columns: {chip:.3f} + {2*pair:.3f} + {cols:.3f} = {group:.3f} mA")
assert pair<8 and cols<8 and group<45
assert (3.0-.4)/(2.4*1.01)>1
for mode,budget in [('wired',144),('USB+BLE',96),('5 V only',240)]:
    currents=[]
    for n in range(24,33):
        clamp=budget//n
        currents.append(n*36*clamp/255)
        assert n*clamp<=budget
    print(f"MODEL - LED {mode}: 24-pixel full white mean {currents[0]:.2f} mA; max across 24..32 = {max(currents):.2f} mA")
# Two switches are cascaded. Both external connectors share one U5.
imax=60/120*1000;ext=60/249*1000
assert imax==500 and 240<ext<242
print(f"MODEL - common nominal limits {imax:.1f} mA at J1, {ext:.2f} mA over J2 and J3 together")
print(f"MODEL - deliberately mixed estimates with 2x100 mA loads and high-speed hub typical: {group+200+85+24*36*4/255:.1f} mA before ESP and auxiliary loads")
def rise(v0,vth,source,rc_ms):
    return rc_ms*math.log((source-v0)/(source-vth))
gate=(47*470/(47+470))*.47
dv=5*470/(470+47)
print("MODEL - Q1 delay at 5 V for 1 / 2.5 V gate =",*[round(rise(0,v,dv,gate),2) for v in (1,2.5)],"ms")
v0=3*.33/(.33+47)
rtime=[rise(v0,v,3,47) for v in (1.5,1.87)]
print("MODEL - U9 fault delay at 3.0 V, nominal RC and VT+ endpoints =",*[round(t,2) for t in rtime],"ms")
assert rtime[0]>30 and rtime[1]<50
def charging(cap_uf=400,rail=5,limit=ext,alpha=.4,external=0):
    # I = I_limit * (alpha + (1-alpha) * V / rail); I_load held constant.
    if external>=limit*alpha:return math.inf
    if alpha==1:return cap_uf*rail/(limit-external)
    return cap_uf*rail/(limit*(1-alpha))*math.log((limit-external)/(limit*alpha-external))
for a in [1,.65,.54,.4]:
    print(f"MODEL - U5 zero extra load, nominal 400 uF, short/limit {a:.2f}: {charging(alpha=a):.2f} ms")
print(f"MODEL - example only, 480 uF, 5.25 V, 85% limit, alpha 0.4: {charging(480,5.25,ext*.85,.4):.2f} ms")
print("CHECK - load must be below available start current; 100 mA constant load vs 40% limit gives",charging(external=100))
# Check the integer divisions used in ws2812_pwm.c against V6 timing.
clock=24000000
period=clock//(1000000000//1300)
t0=clock//(1000000000//340)
t1=clock//(1000000000//665)
rst=340000//1300*period/clock*1e6
timing=[n/clock*1e9 for n in (t0,period-t0,t1,period-t1)]
assert 220<=timing[0]<=380 and all(580<=t<=1000 for t in timing[1:])
assert period/clock*1e9>=1250 and rst>280
print("MODEL - WS2812B-2020-V6 high0 low0 high1 low1 ns",*[round(t,2) for t in timing],"reset us",round(rst,2))
