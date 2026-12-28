"""按拾光 B 的嘉立创 EDA 标准版 JSON 估算正反面裸露面积，结果仅供询价前筛查。"""
from pathlib import Path
from collections import Counter
import json

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / '电路' / 'SG12B.json'
data = json.loads(DESIGN.read_text(encoding='utf-8-sig'))
# 嘉立创 EDA 标准版坐标每单位 10 mil。将圆形也按外接矩形计算。
def size(token):
    return float(token) * 0.254 + 0.20

layers = Counter()
areas = Counter()
for shape in data['shape']:
    for item in shape.split('#@$'):
        field = item.split('~')
        kind = field[0]
        if kind == 'PAD':
            side = field[6]
            assert side in ('1', '2', '11'), side
            layers['pad'] += 1
            areas['pad'] += size(field[4]) * size(field[5]) * (2 if side == '11' else 1)
        if kind == 'VIA':
            layers['via'] += 1
            areas['via'] += 2 * size(field[3]) ** 2
        if kind == 'HOLE':
            layers['hole'] += 1
assert layers['pad'] > 0
a = sum(areas.values())
print('SG12B · 双层沉金面积预估（按 90 × 98 mm 外形）')
print(f"焊盘 {layers['pad']} 处，外接矩形和约 {areas['pad']:.2f} mm²")
print(f"过孔 {layers['via']} 处，外接矩形和约 {areas['via']:.2f} mm²")
print(f"非镀孔 {layers['hole']} 处，不作为裸铜计入")
print(f"合计 {a:.2f} mm²，占顶底两面名义面积 {100*a/(2*90*98):.2f}%，按单面分母为 {100*a/(90*98):.2f}%")
print('每边额外预留 0.10 mm，通孔与所有过孔按双面露铜，不扣钻孔及重叠。')
print('本检查只覆盖 PAD 与 VIA，不解析自定义阻焊窗、孔壁、外形挖空及工厂补偿。')
print('不代表嘉立创工程审核、实付报价或沉金券资格。')
