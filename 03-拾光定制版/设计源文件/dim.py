"""拾光 12+4 rev A | mm, PCB upper left, y downward, top surface z=0"""
from pathlib import Path
BASE = Path(__file__).resolve().parent.parent
BOARD=BASE/'电路'
CASE=BASE/'外壳'
for d in (BOARD,CASE):d.mkdir(exist_ok=True)
W,H=87.2,108
X=[15.025+19.05*i for i in range(4)]
Y=[37.3,57.35,76.4,95.45]
PICO=(25.9,13)
FIX=[(3.5,30.2),(83.7,30.2),(3.5,104.3),(83.7,104.3)]
LID=[(56,5),(81,20)]
ROWS=[13,11,7,3]
COLS=[0,4,8,12]
ENC=[(1,2),(5,6),(9,10),(14,15)]
