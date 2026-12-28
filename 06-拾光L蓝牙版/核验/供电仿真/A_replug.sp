* C5 rapid replug. Source at J1 forced to zero between pulses.
.option post=0 nomod ingold=2 numdgt=7 measdgt=8 nopage method=gear
.option reltol=0.0001 vntol=1u abstol=10p delmax=5u
.width out=240
.param gap=1m vgate=1.8
.param tr2='101.2m+gap'
Vplug j1 0 dc 0 pwl(0 0 1m 0 1.2m 5 101m 5 101.2m 0 'tr2' 0 'tr2+200u' 5)
Rwire j1 vin 0.35
C16 vin 0 10u
R12 vin gate 47k
R32 gate 0 470k
C17 gate 0 470n
R31 vin en 47k
* Q1 surrogate. Conductance increases smoothly at an assumed gate level.
Gq1 en 0 cur='v(en)*(1n+0.01*min(1,max(0,(v(gate)-vgate+0.05)/0.10)))'
* 2.35 V typical rising UVLO. Model omits falling-edge hysteresis.
Ereq onx 0 vol='min(1,max(0,(v(vin)-2.30)/.10))*min(1,max(0,(.72-v(en))/.04))'
* U4 nominal. Foldback interpolated linearly between 54% and 100%.
Gu4 vin vo cur='v(onx)*max(0,min((v(vin)-v(vo))/.07,.50*(.54+.46*min(1,max(0,v(vo)/5)))))'
* Equivalent cap from rail charge, discharge surrogate for load plus bleeder.
Ceq vo 0 62.744u
Rload vo 0 71.43
Eiin im 0 vol='(v(j1)-v(vin))/.35'
Ronx onx 0 1g
Rim im 0 1g
.tran 20u 190m
.print tran v(vin) v(gate) v(en) v(onx) v(vo) v(im)
.measure tran tfirst when v(onx)=.5 rise=1
.measure tran tsecond when v(onx)=.5 rise=2
.measure tran traw when v(vin)=2.35 rise=2
.measure tran vres find v(gate) at='tr2'
.measure tran maxcurr max v(im) from='tr2' to='tr2+25m'

.alter A2
.param gap=5m vgate=1.8
.alter A3
.param gap=15m vgate=1.8
.alter A4
.param gap=20m vgate=1.8
.alter A5
.param gap=30m vgate=1.8
.alter A6
.param gap=50m vgate=1.8
.alter A7
.param gap=15m vgate=1
.alter A8
.param gap=15m vgate=2.5
.end
