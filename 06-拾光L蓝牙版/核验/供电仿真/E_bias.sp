* C5 actual capacitor bias sensitivity. Four 1210 values + C21 0.1u.
.option post=0 nomod ingold=2 numdgt=7 measdgt=8 nopage method=gear
.option reltol=0.0001 vntol=1u abstol=10p delmax=.5u
.width out=240
.param iradio=262m ihub=85m cv33=46.3u cv5=30.8u
.param vm=5 store=185.8u rw=0.25 iset=0.5 pulsew=2m iload=0m
V5 src 0 'vm'
Rwire src vin 'rw'
C16 vin 0 10u ic='vm-.10'
Gu4 vin v5 cur='max(0,min((v(vin)-v(v5))/.07,iset*(.54+.46*min(1,max(0,v(v5)/vm)))))'
C5eq v5 0 'cv5' ic='vm-.15'
* Explicit numerical DC paths for behavioral sources and UIC.
Rdc5 v5 0 1g
Rdc3 v33 0 1g
Gu5 v5 port cur='max(0,min((v(v5)-v(port))/.07,.240964*(.54+.46*min(1,max(0,v(port)/vm)))))'
Cp port 0 'store' ic='vm-.17'
Rbleed port 0 100k
Gload port 0 cur='iload*min(1,max(0,v(port)/3))'
* Hub, LED average and additional allowance.
Gbase v5 0 cur='(ihub+.01355+.010)*min(1,max(0,v(v5)/3))'
* Idealized U7 pass element. 0.6 A ceiling, .42 ohm dropout slope.
Gu7 v5 v33 cur='max(0,min(.6,min((3.30-v(v33))/.05,(v(v5)-v(v33))/.42)))'
C33eq v33 0 'cv33' ic=3.294
Vp pulse 0 dc 0 pwl(0 0 3m 0 3.010m 1 '3.01m+pulsew' 1 '3.020m+pulsew' 0)
Glogic v33 0 cur='(.04407+.080+(iradio-.080)*v(pulse))*min(1,max(0,v(v33)/2.70))'
* Independent sense node: v(im) in V is input current in A.
Gim 0 im cur='(v(src)-v(vin))/rw'
Rim im 0 1
.tran 2u 8m UIC
.print tran v(vin) v(v5) v(v33) v(port) v(im) v(pulse)
.measure tran vmin5 min v(v5) from=2.9m to=8m
.measure tran vmin3 min v(v33) from=2.9m to=8m
.measure tran pmin min v(port) from=2.9m to=8m
.measure tran maxcurr max v(im) from=2.9m to=8m
.measure tran head find v(v5) at=2.9m
.measure tran tail find v(v5) at=7.99m

.alter E2
.param vm=5 store=185.8u rw=0.25 iset=0.5 pulsew=2m iload=50m
.alter E3
.param vm=5 store=185.8u rw=0.25 iset=0.5 pulsew=2m iload=100m
.alter E4
.param vm=5 store=185.8u rw=0.25 iset=0.5 pulsew=2m iload=200m
.alter E5
.param vm=5.25 store=141.8u rw=0.25 iset=0.5 pulsew=2m iload=50m
.alter E6
.param vm=5.25 store=141.8u rw=0.25 iset=0.5 pulsew=2m iload=100m
.alter E7
.param vm=5.25 store=141.8u rw=0.25 iset=0.5 pulsew=2m iload=200m
.alter E8
.param vm=5 store=141.8u rw=0.25 iset=0.5 pulsew=2m iload=100m
.alter E9
.param vm=5 store=141.8u rw=0.25 iset=0.5 pulsew=2m iload=200m
.alter E10
.param vm=5 store=141.8u rw=0.25 iset=0.425 pulsew=2m iload=0m
.alter E11
.param vm=5 store=141.8u rw=0.25 iset=0.425 pulsew=2m iload=50m
.alter E12
.param vm=5 store=141.8u rw=0.25 iset=0.425 pulsew=2m iload=100m
.alter E13
.param vm=5 store=141.8u rw=0.8 iset=0.5 pulsew=2m iload=50m
.alter E14
.param vm=5 store=141.8u rw=0.8 iset=0.5 pulsew=2m iload=100m
.alter E15
.param vm=4.75 store=194.4u rw=0.25 iset=0.5 pulsew=2m iload=0m
.alter E16
.param vm=4.75 store=194.4u rw=0.25 iset=0.5 pulsew=2m iload=50m
.alter E17
.param vm=4.75 store=194.4u rw=0.25 iset=0.5 pulsew=2m iload=100m
.alter E18
.param vm=5 store=185.7u rw=0.25 iset=0.5 pulsew=2m iload=100m
.alter E19
.param vm=5 store=185.8u rw=0.25 iset=0.5 pulsew=1m iload=200m
.alter E20
.param vm=5 store=141.8u rw=0.25 iset=0.5 pulsew=1m iload=200m
.end
