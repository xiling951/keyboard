* C5 USB+BLE load overlap. Running rails first, pulse starts at 3 ms.
.option post=0 nomod ingold=2 numdgt=7 measdgt=8 nopage method=gear
.option reltol=0.0001 vntol=1u abstol=10p delmax=.5u
.width out=240
.param iload=0 iradio=262m pulsew=1m iset=0.5 ihub=0.085 rw=0.25 cv33=46.3u
.param store=400.1u cv5=30.8u
V5 src 0 5
Rwire src vin 'rw'
C16 vin 0 10u ic=4.90
Gu4 vin v5 cur='max(0,min((v(vin)-v(v5))/.07,iset*(.54+.46*min(1,max(0,v(v5)/5)))))'
C5eq v5 0 'cv5' ic=4.85
* Explicit numerical DC paths for behavioral sources and UIC.
Rdc5 v5 0 1g
Rdc3 v33 0 1g
Gu5 v5 port cur='max(0,min((v(v5)-v(port))/.07,.240964*(.54+.46*min(1,max(0,v(port)/5)))))'
Cp port 0 'store' ic=4.83
Rbleed port 0 100k
Gload port 0 cur='iload*min(1,max(0,v(port)/3))'
* Hub, LED average and additional allowance.
Gbase v5 0 cur='(ihub+.01355+.010)*min(1,max(0,v(v5)/3))'
* Idealized U7 pass element. 0.6 A ceiling, .42 ohm dropout slope.
Gu7 v5 v33 cur='max(0,min(.6,min((3.30-v(v33))/.05,(v(v5)-v(v33))/.42)))'
C33eq v33 0 'cv33' ic=3.294
Vp pulse 0 dc 0 pwl(0 0 3m 0 3.010m 1 '3.01m+pulsew' 1 '3.020m+pulsew' 0)
Glogic v33 0 cur='(.04407+.080+(iradio-.080)*v(pulse))*min(1,max(0,v(v33)/2.70))'
Eim im 0 vol='(v(src)-v(vin))/rw'
Rim im 0 1g
.tran 2u 8m UIC
.print tran v(vin) v(v5) v(v33) v(port) v(im) v(pulse)
.measure tran vmin5 min v(v5) from=2.9m to=8m
.measure tran vmin3 min v(v33) from=2.9m to=8m
.measure tran pmin min v(port) from=2.9m to=8m
.measure tran maxcurr max v(im) from=2.9m to=8m
.measure tran head find v(v5) at=2.9m
.measure tran tail find v(v5) at=7.99m

.alter D2
.param iload=0.1 iradio=0.262 pulsew=1m iset=0.5 ihub=0.085 rw=0.25 cv33=46.3u
.alter D3
.param iload=0.2 iradio=0.262 pulsew=1m iset=0.5 ihub=0.085 rw=0.25 cv33=46.3u
.alter D4
.param iload=0.2 iradio=0.15 pulsew=1m iset=0.5 ihub=0.085 rw=0.25 cv33=46.3u
.alter D5
.param iload=0.2 iradio=0.262 pulsew=0.10m iset=0.5 ihub=0.085 rw=0.25 cv33=46.3u
.alter D6
.param iload=0.2 iradio=0.262 pulsew=1m iset=0.5 ihub=0.021 rw=0.25 cv33=46.3u
.alter D7
.param iload=0.1 iradio=0.262 pulsew=1m iset=0.425 ihub=0.085 rw=0.25 cv33=46.3u
.alter D8
.param iload=0.2 iradio=0.15 pulsew=1m iset=0.5 ihub=0.085 rw=0.8 cv33=46.3u
.alter D9
.param iload=0.2 iradio=0.262 pulsew=1m iset=0.5 ihub=0.085 rw=0.25 cv33=23u
.alter D10
.param iload=0.2 iradio=0.262 pulsew=1m iset=0.5 ihub=0.085 rw=0.25 cv33=146u
.alter D11
.param iload=0.2 iradio=0.262 pulsew=2m iset=0.5 ihub=0.085 rw=0.25 cv33=46.3u
.alter D12
.param iload=0.2 iradio=0.262 pulsew=4m iset=0.5 ihub=0.085 rw=0.25 cv33=46.3u
.alter D13
.param iload=0.2 iradio=0.262 pulsew=2m iset=0.425 ihub=0.085 rw=0.25 cv33=46.3u
.alter D14
.param iload=0.2 iradio=0.262 pulsew=2m iset=0.5 ihub=0.085 rw=0.25 cv33=146u
.alter D15
.param iload=0 iradio=0.262 pulsew=4m iset=0.5 ihub=0.085 rw=0.25 cv33=46.3u
.alter D16
.param iload=0.2 iradio=0.262 pulsew=1m iset=0.5 ihub=0.085 rw=0.25 cv33=46.3u store=200u cv5=30.8u
.alter D17
.param iload=0.2 iradio=0.262 pulsew=1m iset=0.5 ihub=0.085 rw=0.25 cv33=46.3u store=200u cv5=130.8u
.alter D18
.param iload=0.2 iradio=0.262 pulsew=2m iset=0.5 ihub=0.085 rw=0.25 cv33=46.3u store=200u cv5=30.8u
.alter D19
.param iload=0.1 iradio=0.262 pulsew=2m iset=0.5 ihub=0.085 rw=0.25 cv33=46.3u store=200u cv5=30.8u
.end
