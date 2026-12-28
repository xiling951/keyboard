# 拾光 12+4 · 把小键盘装进 Pico

适用 **Raspberry Pi Pico 第一代，RP2040，Micro USB**，默认面向 Windows。请勿把这里的 UF2 刷到链接中作者的 ATmega32U4、Pico 2 或其他主控。这个定制版采用 CircuitPython，支持 12 只按键、4 只可按旋钮和一个离线心意键。改键直接编辑配置文件，未实现 VIA、RGB 或 USB 扩展坞。

## 先看键位

从使用者一侧看，顶部为四只旋钮。按下时各触发一次，长按不会连续执行。

| 从左到右 | 逆时针 | 顺时针 | 按下 |
|---|---|---|---|
| E1 音量 | 音量减 | 音量加 | 静音切换 |
| E2 滚动 | 滚轮向上 | 滚轮向下 | Home，浏览网页时通常回到页首 |
| E3 缩放 | Ctrl + - | Ctrl + = | Ctrl + 0，浏览器恢复默认缩放 |
| E4 标签 | Ctrl + Shift + Tab，上一页签 | Ctrl + Tab，下一页签 | Ctrl + T，新建页签 |

| 键区 | 左一 | 左二 | 右二 | 右一 |
|---|---|---|---|---|
| 上排 | 撤销 Ctrl + Z | 重做 Ctrl + Y | 复制 Ctrl + C | 粘贴 Ctrl + V |
| 中排 | 保存 Ctrl + S | 查找 Ctrl + F | 截图 Win + Shift + S | 桌面 Win + D |
| 下排 | 上一曲 | 播放 / 暂停 | 下一曲 | ♥ 心意 Ctrl + Alt + J |

快捷键的效果由前台应用和键盘布局决定。桌面键会隐藏或恢复窗口，媒体键需要程序支持，重做在部分编辑器中用 Ctrl + Shift + Z。可对照[微软的 Windows 快捷键说明](https://support.microsoft.com/zh-cn/accessibility/windows/keyboard-shortcuts-in-windows)和[Edge 快捷键说明](https://support.microsoft.com/zh-cn/edge/keyboard-shortcuts-in-microsoft-edge)。

## 第一次上电

1. **先检查接线。** 断电测量电源、地及相邻引脚间有无意外短路。核对二极管黑环与 Pico 朝向。旧板先备份原数据。使用能传数据的 USB 线。
2. **装运行环境。** 按住 Pico 板上的 BOOTSEL 再插 USB，看到 `RPI-RP2` 盘后松开。把[官方运行环境中的 UF2](官方运行环境/adafruit-circuitpython-raspberry_pi_pico-en_US-11.0.1.uf2)复制到该盘。写入后会自动重启并出现 `CIRCUITPY` 盘。这一步只安装了 CircuitPython。
3. **装键盘程序。** 把 [CIRCUITPY](CIRCUITPY/) 目录里的 `config.py`、`shiguang.py` 先拷到同名盘的根目录，最后拷 `code.py`。不用复制外层文件夹，也不用另装库。若旧盘有自定义 `boot.py`，请先确认仍启用默认的键盘、鼠标和消费控制 HID。保存并等待自动重载，写入期间不要拔线。
4. **先做无输出检查。** 新焊的板子建议在第 3 步复制前把配置第一项 `DIAGNOSTIC` 改为 `True`，在串口终端打开 Pico 的 USB 串口，可选 115200 波特。逐个按压与转动，只打印事件，不发送键盘或鼠标动作。每个按键应有一次 DOWN 和一次 UP，慢转一格应见一个 ±1。完成后把盘上 `config.py` 的值改回 `False`。
5. **测试实际输出。** 等待程序启动约 1 秒，再在临时文档内测试复制、粘贴及撤销，在浏览器测试旋钮。最后测试媒体键和下方心意卡。开机阶段的动作会被丢弃，卡住的按键需松开再按。若长时间无响应，检查 `CIRCUITPY/boot_out.txt` 和串口报错、数据线、配置语法及焊点。

## 让右下角的 ♥ 打开一封信

![心意卡预览](心意卡/预览.png)

1. 双击 [写一张卡.html](心意卡/写一张卡.html)，改称呼、正文和落款，点击“另存为「给你的信」”。保存的副本是无脚本的静态网页，可离线打开。也可直接用[给你的信.html](心意卡/给你的信.html)。不需要姓名、网络或账号。
2. 将成品 HTML 放在收礼人电脑的固定位置，例如“文档”中的“拾光”文件夹。请先征得对方同意。若文件被移动，快捷方式需重建。
3. 在该文件上点右键，必要时选“显示更多选项”，然后选“发送到 → 桌面快捷方式”。右键桌面上的快捷方式，选“属性 → 快捷方式”，在“快捷键”框按下 **Ctrl + Alt + J**，点击“应用”。保留桌面快捷方式。可参考[微软桌面快捷方式说明](https://support.microsoft.com/zh-cn/windows/experience/personalization/customize-the-desktop-icons-in-windows)。
4. 先在普通键盘按这个组合，确认能打开卡片，再按 ♥。若快捷键已被其他程序占用，可更换快捷方式的组合键，并同步修改 `config.py` 中 `PRESS` 的最后一项。想撤销绑定，可以将快捷键设为“无”。

♥ 只发送一个组合键，不会打开命令行、输入文字或安装软件。装到另一台电脑需在当地重新绑定。未绑定时，前台程序可能响应这个组合键。想停用可将该项写成 `""`。

## 接线和调校

把 Pico 的 Micro USB 口朝上、元件面朝自己看，[官方针脚图](https://datasheets.raspberrypi.com/pico/Pico-R3-A4-Pinout.pdf)左上角是物理 1 脚。下表中的 GP 为逻辑 GPIO 编号，括号内为 Pico 物理针脚。

| 矩阵 | C0 · GP0 (1) | C1 · GP4 (6) | C2 · GP8 (11) | C3 · GP12 (16) |
|---|---|---|---|---|
| R0 · GP13 (17) | E1 按下 | E2 按下 | E3 按下 | E4 按下 |
| R1 · GP11 (15) | 撤销 | 重做 | 复制 | 粘贴 |
| R2 · GP7 (10) | 保存 | 查找 | 截图 | 桌面 |
| R3 · GP3 (5) | 上一曲 | 播放 / 暂停 | 下一曲 | 心意 |

按压回路为 **列 → 开关 → 1N4148 阳极 → 阴极黑环 → 行**，16 路各有一只二极管。内置 [KeyMatrix](https://docs.circuitpython.org/en/latest/shared-bindings/keypad/index.html#keypad.KeyMatrix) 使用 `columns_to_anodes=True`，逐行拉低并读取上拉列。每约 3 ms 扫一次，消抖阈值为 3。旋钮的按压开关与旋转触点独立。

| 旋钮 | A | B | 公共端 C |
|---|---|---|---|
| E1 | GP1 (2) | GP2 (4) | GND |
| E2 | GP5 (7) | GP6 (9) | GND |
| E3 | GP9 (12) | GP10 (14) | GND |
| E4 | GP14 (19) | GP15 (20) | GND |

Pico 物理 3、8、13、18 脚都是 GND。A/B 使用内部上拉，公共端接地，不给触点接 5 V。Pico 的 GPIO 按 3.3 V 工作。按压脚需接入矩阵，不能拿公共端替代。

- **转向反了**。打开 [config.py](CIRCUITPY/config.py)，将 `DIRECTION` 中对应旋钮的 `1` 改为 `-1`。例如仅第二只反转时写 `(1, -1, 1, 1)`。
- **转两格才触发一次**。将该旋钮的 `DIVISOR` 从 4 改为 2。每完整正交周期一格设 4，两格设 2，四格设 1。若格数不稳，检查触点和共地。机械型号不同，需逐只实测。程序按单轮读取每只最多 4 步处理，防止通信暂停后积压大量动作。
- **修改按键**。`PRESS` 共 16 项，先列旋钮按压，再列三排键。`TURN` 四组分别是逆时针和顺时针。例子是将第二项 `"HOME"` 改为 `"CTRL+HOME"`，或将 `"CTRL+Y"` 改为 `"CTRL+SHIFT+Z"`。保留英文引号、逗号和括号，保存 UTF-8。所有动作名见 [shiguang.py](CIRCUITPY/shiguang.py)。
- **额外的磁盘和串口**。官方默认环境会保留 `CIRCUITPY` 盘和 USB 串口，方便改键和维修。请勿在该盘存放私密资料。

## 验证范围与来源

在本目录执行 `python -B 测试/test_pad.py` 可用桌面 Python 重跑 [10 项测试](测试/test-results.txt)，不连接真实 USB 设备。检查包含全部 16 个按压位置、8 个旋转方向、并发输入、启动时忽略残留输入及队列溢出处理、异常释放、调向、诊断模式、引脚分配、UF2 结构和本地散列。测试使用模拟输入与 HID 接收器，未验证实板焊接、Pico 实际启动、USB 枚举、旋钮触感或 Windows 全局快捷方式。卡片已用 Chrome 离线渲染，另存逻辑已检查正文转义及去除编辑脚本。

Pico 的 [rotaryio 实现](https://github.com/adafruit/circuitpython/blob/11.0.1/ports/raspberrypi/common-hal/rotaryio/IncrementalEncoder.c)要求 A/B 两个 GPIO 编号连续，物理针脚之间可能隔一个 GND。四只旋钮各占一个 PIO 状态机，Pico 共 8 个，这份程序未另启 PIO 外设。实际旋转由 [rotaryio](https://docs.circuitpython.org/en/latest/shared-bindings/rotaryio/index.html) 读取。按键、滚轮和媒体控制走 [usb_hid](https://docs.circuitpython.org/en/latest/shared-bindings/usb_hid/index.html) 的默认设备。

随附运行环境来自 [CircuitPython 官方 Pico 页面](https://circuitpython.org/board/raspberry_pi_pico/)，版本为 [11.0.1 en_US 官方 UF2](https://downloads.circuitpython.org/bin/raspberry_pi_pico/en_US/adafruit-circuitpython-raspberry_pi_pico-en_US-11.0.1.uf2)，大小 1,828,864 字节，包含 3,572 个 UF2 块。可查看[发行说明](https://github.com/adafruit/circuitpython/releases/tag/11.0.1)和[上游许可](官方运行环境/LICENSE.txt)。下方 SHA-256 是下载后本地计算值，供检查拷贝完整性。

```text
ce8943f41f8e04aee73f86dc36ffe707f2886f83a80959442b1c24a09fae2765
```
