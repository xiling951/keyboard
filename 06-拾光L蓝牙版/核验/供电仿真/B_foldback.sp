* C5 U5 port ramp and filtered overcurrent report. Host response not fed back.
.option post=0 nomod ingold=2 numdgt=7 measdgt=8 nopage method=gear
.option reltol=0.0001 vntol=1u abstol=10p delmax=10u
.width out=240
.param ff=0.54 load=0 cport=400.1u knee=0 cfilter=1u tdflag=4m vup=1.8
.param iset=.240964
V5 src 0 5
V33 h33 0 3.3
Ven go 0 dc 0 pwl(0 0 1m 0 1.010m 1)
Vtd rt 0 dc 0 pwl(0 0 '1m+tdflag' 0 '1.01m+tdflag' 1)
Gu5 src port cur='v(go)*max(0,min((v(src)-v(port))/.07,iset*(ff+(1-ff)*min(1,max(0,v(port)/5)))))'
Ceq port 0 'cport'
Rbleed port 0 100k
* Severe CC load at 100 mV or delayed activation starting at knee.
Gload port 0 cur='load*min(1,max(0,(v(port)-knee)/.1))'
* Sustained inrush proxy, detects switch drop over 25mV after blanking.
Efault fault 0 vol='v(rt)*min(1,max(0,(v(src)-v(port)-.020)/.010))'
Rft fault 0 1g
R33 h33 oc 47k
C34 oc 0 'cfilter'
Gdis oc 0 cur='v(oc)*(1-v(fault))/335'
* Report crossing marker, no falling-edge Schmitt hysteresis model.
Ealarm trip 0 vol='min(1,max(0,(v(oc)-vup+.010)/.020))'
Ralarm trip 0 1g
Eim im 0 vol='v(go)*max(0,min((v(src)-v(port))/.07,iset*(ff+(1-ff)*min(1,max(0,v(port)/5)))))'
Rim im 0 1g
.tran 20u 90m
.print tran v(port) v(im) v(fault) v(oc) v(trip)
.measure tran vend find v(port) at=89m
.measure tran vmax max v(oc) from=1m to=90m
.measure tran alarm max v(trip) from=1m to=90m
.measure tran ipk max v(im) from=1m to=90m

.alter B2
.param ff=0.54 load=100m cport=400.1u knee=0 cfilter=1u tdflag=4m vup=1.8
.alter B3
.param ff=0.4 load=100m cport=400.1u knee=0 cfilter=1u tdflag=4m vup=1.8
.alter B4
.param ff=0.4 load=100m cport=400.1u knee=3.8 cfilter=1u tdflag=4m vup=1.8
.alter B5
.param ff=0.54 load=120m cport=400.1u knee=0 cfilter=1u tdflag=4m vup=1.8
.alter B6
.param ff=0.54 load=120m cport=200u knee=0 cfilter=1u tdflag=4m vup=1.8
.alter B7
.param ff=0.54 load=100m cport=400.1u knee=0 cfilter=0.6u tdflag=4m vup=1.65
.alter B8
.param ff=0.54 load=100m cport=400.1u knee=0 cfilter=0.6u tdflag=11m vup=2
.alter B9
.param ff=0.4 load=200m cport=400.1u knee=3.8 cfilter=1u tdflag=4m vup=1.8
.end
