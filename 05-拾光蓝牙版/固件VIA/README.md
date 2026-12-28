# 拾光 12+4 · 双模 VIA 试验版

本目录是 ESP32-S3 SuperMini 的独立固件分支，限定 ESP32-S3FH4R2、4 MB Flash、原生 USB、PCF8574 和 20 颗灯的拾光蓝牙板。**未连接样机。** 已做的软件检查列在[验证日志](tests/验证日志.txt)。是否能在 Windows 真实枚举、经浏览器授权、读写后掉电保存并正常回连，需要用实板验证。先试一片，勿直接批量烧录。

| 用途 | 文件 |
|---|---|
| 首刷空白模块 | [整合镜像，写入 0x0](bin/shiguang-via-full-0x0.bin) |
| 已使用拾光蓝牙版相同分区表，仅更新程序 | [应用镜像，写入 0x10000](bin/shiguang-via-app-0x10000.bin) |
| 如何刷写、BLE 配对、查引脚、调色 | [操作步骤与硬件核对](SG01说明.md) |
| VIA 导入设备布局 | [Shiguang-VIA-v2.json](Shiguang-VIA-v2.json) |
| 本地改键、20 灯配色、编码器调向与测试 | [拾光改键台](拾光改键台.html) · [初始配置](默认键位.json) |
| 源码 | [USB 接口](src/via_usb.cpp) · [VIA 命令及键码](src/via.h) · [双模应用](src/main.cpp) · [数据结构](src/profile.h) |

不要将任一镜像用于原作者的 ATmega32U4 或拾光有线版 Pico。两种 JSON 用途不同，VIA 只导入设备布局，拾光改键台只导入导出的 SG01 配置。完整镜像会覆盖引导区、分区、配置和配对信息，先备份。

## 首次用 VIA 改键

1. 按[刷写说明](SG01说明.md)将本分支固件写入合适的样机。用数据线连 Windows 电脑，先用本目录的拾光改键台读取当前配置、导出备份，再断开串口并关闭改键台页面。
2. 用桌面 Chrome 或 Edge 打开 [VIA](https://usevia.app/)，从设置开启 **Show Design tab**。进入 Design，打开 **Use V2 definitions**，载入本目录的 **Shiguang-VIA-v2.json**。本定义需要本地导入，未提交到官方设备库。
3. 在 Configure 中点 **Authorize device**，只授权 **Shiguang 12+4 VIA**。原型沿用乐鑫开发板的通用 USB 标识 303A:0002，其他开发板可能也有相同标识。先拔掉无关的同型号开发板，并核对显示名称。此标识没有申请为独立量产编号。
4. 选第 0 层，先把左侧键区第一行第 3 键从 Ctrl+C 暂改成 F8，再重新连接读回。先在不发送快捷键的测试模式检查位置，退出测试后再核验按键。改回时可在 VIA 的 Any 中填入 `LCTL(KC_C)` 或用拾光改键台选择 Ctrl+C。每次 VIA 改键直接写入，测试前先备份。
5. 调整旋钮时，在右侧找对应三格。以 E2 为例，将两边分别设为滚轮上、滚轮下，中心设为 Home。如仅需反向，交换两边即可。若每转两格才动作一次，改用拾光改键台修改该编码器每格跳变数。
6. 经 USB 保存后用移动电源供电，BLE 会复用同一份配置。更换工具时先读取，避免旧页面覆盖较新的键位。单独 BLE 连接不开放配置通道。

### VIA 页面如何对应实物

| VIA 区域 | 左侧 4 列 | 右侧第一组三格 | 右侧第二组三格 |
|---|---|---|---|
| 第 1 排 | K1 至 K4 | E1 左转、按下、右转 | E2 左转、按下、右转 |
| 第 2 排 | K5 至 K8 | E3 左转、按下、右转 | E4 左转、按下、右转 |
| 第 3 排 | K9 至 K12 | 空 | 空 |

实板的 4 只旋钮从左到右依次为 E1 至 E4。PCF8574 扫描 4×4 物理矩阵，行 0 为四个旋钮的按压，行 1 至 3 为十二个机械键。VIA 定义将八个转动方向放在虚拟行 4 和 5，形成 6×4。这样老版 VIA 可直接改每个方向，无需插件。矩阵测试的转动指示维持约 90 ms。

同时按住 E1+E4 达 0.9 秒切换 USB 与 BLE，E2+E3 达 0.9 秒循环切层。两个组合保留。单个旋钮按压在松开时触发，普通键在按下时触发。VIA 页面选择编辑层不会更改当前工作层。

## 兼容范围

- **传输。** 主键盘、鼠标、媒体 HID 与 CDC 串口保留，另增加独立 Raw HID 接口。厂商页 0xFF60、用途 0x61，输入与输出各 32 字节，不带 Report ID。协议版本 0x000A，使用 V2 设备定义和第 10 版键码表。底层为 ESP32 Arduino 与 TinyUSB 自定义类驱动。
- **按键。** 4 层 × 24 位置，支持单点和分块读写、恢复出厂键位、矩阵状态、运行时间及单独的编码器方向命令。支持普通键 HID 0x04–0x65、0x68–0x73 和左 Ctrl、Shift、Alt、Win 组合，禁用、透传到第 0 层、静音、音量、上一曲、下一曲、播放暂停、滚轮上下、TO(0) 至 TO(3)、宏 0–15、灯效循环及亮度增减。按键按一次发送一次并释放。没有持续按住、单独修饰键、右修饰键、MO、MT、LT 或全套 QMK 功能。
- **宏。** 16 个槽，每槽最多 8 个快捷键步骤。VIA 的宏 0 对应本地改键台的宏 1，默认是 Ctrl+A 再 Ctrl+C。兼容第 10 版的 Tap、Down、Up 简短组合以及可转换成美式键盘短按的 ASCII。组合键会换算为离散的快捷键步骤。没有延时、长文本、动作重叠或嵌套。写入采用 VIA 的重置暂存区、开始标记、分块传输、提交标记，最后校验通过才替换已有宏。仅重置暂存区不会单独清空已保存的宏。
- **灯光。** 本地改键台提供 20 颗灯逐灯调色、四种灯效、亮度和四只旋钮的方向与分辨率。VIA 定义关闭灯光菜单，在 VIA 中可分配 RGB_MOD、RGB_VAI 和 RGB_VAD 三个运行时动作。
- **不支持的请求。** 例如启动引导程序、擦除 EEPROM 或映射表以外的键码，会回复 0xFF。若 VIA 界面显示异常或读回不一致，先重新连接并读取。多包键表按包提交，出错前已经保存的包仍可能保留。用本目录的改键台导入备份可以恢复。回退到早期 SG01 固件前请将“透传”改为明确键位，早期版本无法识别该扩展。
- **验证边界。** `@the-via/reader` 校验定义和桌面 C++ 测试仅覆盖文件与协议。实机仍需核对 Windows 是否同时出现 HID 和串口、VIA 初次授权、4 层读写、16 个宏、重启后保存、USB 与 BLE 切换、蓝牙掉线重连、整机电流及灯光。建议先在空白测试模块上验枚举，再焊键盘。

## 开发者复核

在短英文路径中运行 `pio run -e shiguang_s3`，构建参数见 [platformio.ini](platformio.ini)。分区偏移见[操作说明](SG01说明.md)。本分支的自定义 USB 驱动依赖固定版本的 Arduino-ESP32 与 TinyUSB 内部接口，升级框架前需重新核对。以下命令在本目录执行，C++ 测试可用 GCC、Clang 或 Zig 的 C++ 驱动。

```powershell
node tests/test-editor.cjs
npm install --no-save --ignore-scripts @the-via/reader@1.14.5
node tests/test-definition.cjs
zig c++ -std=c++11 -nostdlib++ -O0 -o test-protocol.exe tests/test-protocol.cpp
.\test-protocol.exe
python tests/check_binary.py
```

如果使用本次构建的原始 ELF 和 BIN，可安装 pyelftools 后把构建输出目录作为最后一个参数传给 check_binary.py。重新构建的时间戳等字段可能不同，附带的 SHA-256 仅用于核对本次分发文件。

参考 [QMK Raw HID](https://docs.qmk.fm/features/rawhid)、[旧版 VIA 命令编号](https://github.com/qmk/qmk_firmware/blob/0.18.17/quantum/via.h)、[VIA 设备布局](https://www.caniusevia.com/docs/layouts/)、[WebHID 接口](https://github.com/the-via/app/blob/master/src/shims/node-hid.ts)、[VIA 命令与分包](https://github.com/the-via/app/blob/master/src/utils/keyboard-api.ts)及[第 10 版键码表](https://github.com/the-via/app/blob/master/src/utils/key-to-byte/v10.ts)。
