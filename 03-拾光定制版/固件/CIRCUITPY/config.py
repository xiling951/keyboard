"""拾光 12+4 · 改键后保存为 UTF-8，等待 CIRCUITPY 自动重载。"""

# 第一次焊接可改为 True。此时只向 USB 串口打印事件，不向电脑发送按键。
DIAGNOSTIC = False

# 四个旋钮从左到右。若实际转向相反，只改对应项为 -1。
DIRECTION = (1, 1, 1, 1)
# 每一格的正交跳变数。整周期用 4，半周期用 2。
DIVISOR = (4, 4, 4, 4)

# 取值是操作名称。键盘组合键用英文大写，修饰键放在前面。
# 可选 CTRL SHIFT ALT WIN，后接 A 到 Z、0 到 9 或 shiguang.py 内的特殊键。
# 留空字符串 "" 可停用。不要把快捷键改成要直接输入的文本。
PRESS = (
    "MUTE",       "HOME",       "CTRL+0",      "CTRL+T",     # 旋钮按压
    "CTRL+Z",     "CTRL+Y",     "CTRL+C",      "CTRL+V",
    "CTRL+S",     "CTRL+F",     "WIN+SHIFT+S", "WIN+D",
    "PREVIOUS",   "PLAY_PAUSE", "NEXT",        "CTRL+ALT+J",  # 右下角的心意键
)

# 每项依次为逆时针、顺时针。EQUAL 是英文布局的 = / + 键。
TURN = (
    ("VOLUME_DOWN",    "VOLUME_UP"),
    ("WHEEL_UP",       "WHEEL_DOWN"),
    ("CTRL+MINUS",     "CTRL+EQUAL"),
    ("CTRL+SHIFT+TAB", "CTRL+TAB"),
)
