* C5 U6 off-state leakage thought experiment. Behavioral host interlock.
.option post=0 nomod ingold=2 numdgt=7 measdgt=8 nopage method=gear
.option reltol=0.0001 vntol=1u abstol=10p delmax=10u
.width out=240
.param ileak=0 vth=1.8 tallow=120m rp=10k clamp=0
V33 h33 0 3.3
V5 src 0 5
Vcmd cmd 0 dc 0 pwl(0 0 'tallow' 0 'tallow+20u' 1)
R4 h33 raw 'rp'
* Hypothesis only. Leakage fades on power-up. Separate clamp case to PORT5.
Gleak raw 0 cur='ileak*min(1,max(0,v(raw)/.05))*min(1,max(0,1-v(port)/4.5))'
Gclamp raw port cur='clamp*max(0,(v(raw)-v(port)-.65)/1000)'
R33 h33 oc 47k
C34 oc 0 1u ic=0
Gq2 oc 0 cur='v(oc)*min(1,max(0,(v(raw)-vth+.05)/.10))/335'
Eok ok 0 vol='min(1,max(0,(1.81-v(oc))/.020))'
Rok ok 0 1g
* Prohibit port power when filtered overcurrent active. Not a CH334U state model.
Gu5 src port cur='v(cmd)*v(ok)*max(0,min((v(src)-v(port))/.07,.240964*(.54+.46*min(1,max(0,v(port)/5)))))'
Ceq port 0 400.1u ic=0
Rload port 0 100k
Gdis port 0 cur='v(port)*(1-v(cmd)*v(ok))/100'
.tran 25u 160m UIC
.print tran v(raw) v(oc) v(ok) v(cmd) v(port)
.measure tran rawpre find v(raw) at='tallow-1m'
.measure tran ocpre find v(oc) at='tallow-1m'
.measure tran portend find v(port) at=159m
.measure tran mxoc max v(oc) from=1m to=160m

.alter C2
.param ileak=1u vth=1.8 tallow=120m rp=10k clamp=0
.alter C3
.param ileak=80u vth=1.8 tallow=120m rp=10k clamp=0
.alter C4
.param ileak=140u vth=1.8 tallow=120m rp=10k clamp=0
.alter C5
.param ileak=160u vth=1.8 tallow=120m rp=10k clamp=0
.alter C6
.param ileak=160u vth=1.8 tallow=15m rp=10k clamp=0
.alter C7
.param ileak=160u vth=1.8 tallow=120m rp=4.7k clamp=0
.alter C8
.param ileak=100u vth=2.5 tallow=120m rp=10k clamp=0
.alter C9
.param ileak=0 vth=1.8 tallow=120m rp=10k clamp=1
.end
