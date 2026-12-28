from pathlib import Path
BASE=Path(__file__).resolve().parent.parent
BOARD=BASE/'电路'
AUDIT=BASE/'审查'
W,H=90,98
X=[16.425+19.05*j for j in range(4)]
Y=[30,49.75,68.8,87.85]
FIX=[(3.5,24.5),(86.5,24.5),(3.5,94),(86.5,94)]
LID=[(35,4),(85,14)]
ENC=[(1,2),(4,5),(6,7),(10,11)]

