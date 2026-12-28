# 在嘉立创专业版中重建拾光 L12

**本机已用这个工作流实际绘制、保存和重开了四种组合，并各用新工程名从头复跑一次。** 见[四组图层比较](../06-拾光L蓝牙版/核验/重建记录.md)和[正常窗口读回](../06-拾光L蓝牙版/核验/C/native/SG12L-projectR5/reopen/status-present.json)。只看成品可以直接开[工程入口](../06-拾光L蓝牙版/工程入口.html)。使用本流程无需提供账号凭据。工具没有下单、付款或上传能力。

## 先知道操作对象

| 选择 | 命令参数 | 已归档工程 | 外观和用途 |
|---|---|---|---|
| C 双层 | `--variant full --stack two` | SG12L-projectR5 | 125.7 × 93.8 mm，推荐整板 |
| C 四层 | `--variant full --stack 7628` | SG12L-projectG4 | 同布局，内层为两片地 |
| S 双层 | `--variant compact --stack two` | SG12L-S-projectR5 | 99.9 × 93.8 mm，左列手焊 |
| S 四层 | `--variant compact --stack 7628` | SG12L-S-projectG4 | 同 S，内层为两片地 |

[项目技能](skill/lceda-board-workflow/SKILL.md)说明了选择和复核步骤。主机上的代码代理通过项目级 `lceda-board-workflow` 服务调用九个工具。也可用 [agent.py](agent.py) 或 [build.py](build.py) 当客户端。两者均走 MCP 标准输入输出。实际开图、画线、铺铜、DRC、原理图检查和导出由 [native.py](native.py) 连接签名的专业版程序 `--mcp stdio` 完成。此工作流专用于拾光 L12，有固定的网表和机构约束。

## 在这台电脑复核

从包含 01、06、07 的根目录打开 PowerShell。可执行下列命令检查环境和本地交付记录。最后一行需要专业版已开在本地工作模式。以下命令不会重画板子。

```powershell
$agent = Join-Path (Get-Location).Path '07-嘉立创Agent'
$py = Join-Path (Get-Location).Path '_work\sgl\toolpy\Scripts\python.exe'
& "$agent\bootstrap.ps1" -CheckOnly
& $py -X utf8 -B "$agent\build.py" check --variant full --stack two
& $py -X utf8 -B "$agent\agent.py" editor_status
```

1. `check` 通过高层 MCP 核实已存工程、原理图 PDF 和对应的工厂文件摘要。这个命令不连接画板窗口，也不会生成一份新 DRC。
2. `editor_status` 检查厂商服务、版本和模式。若没有启动，执行 `& "$agent\start-eda.ps1"`。保留其他正在编辑的工程，不对它们做保存、关闭或切换模式操作。只接受 OFFLINE 或 HALF_OFFLINE。
3. 若该设计尚未打开，可用 `& $py -X utf8 -B "$agent\build.py" show --variant full --stack two` 打开发布目录副本，读取图元和 DRC，并把视图缩放到板框。已有未保存编辑时不要重复打开。打开工程也可能刷新本机的窗口核验记录，建议先在原封不动的解压目录做文件校验。
4. 想查工具列表，运行 `& $py -X utf8 -B "$agent\agent.py" tools`。在已加载项目配置的 Codex 会话可直接使用同名服务。若本轮客户端尚未重载配置，使用上述命令即可。

## 换目录或另一台 Windows 电脑

完整解压到较短的本地路径。只浏览 HTML、PDF、STEP 或用专业版打开现有板无需安装 Python。校验归档清单的 [verify_delivery.py](verify_delivery.py) 只用 Python 3.11 标准库。新机需要重建时，先准备 x64 Windows、uv、Node.js 和 npm、Edge 或 Chrome。实测环境为 Python 3.11.9、Node 24.13.0、uv 0.12.24、Zig 0.13.0、嘉立创 EDA 专业版 4.1.128。可用下列命令配置工程。

```powershell
$agent = Join-Path (Get-Location).Path '07-嘉立创Agent'
$py = Join-Path (Get-Location).Path '_work\sgl\toolpy\Scripts\python.exe'
& "$agent\bootstrap.ps1" -GetEditor -Register
& "$agent\start-eda.ps1"
& $py -X utf8 -B "$agent\agent.py" inspect_scope
```

- [bootstrap.ps1](bootstrap.ps1) 用 uv 和 [requirements.lock](requirements.lock) 在工程下创建 `_work\sgl\toolpy`。在项目内解压附带的官方格式技能，并按锁文件安装验证器。首次准备需要联网下载缺少的运行时和依赖。Zig 和独立的专业版程序位于 `%LOCALAPPDATA%\SG12L-build`。无需替换原系统安装。
- `-GetEditor` 只在缺失时取官方安装文件和 [innoextract 1.9](https://github.com/dscharrer/innoextract/releases/tag/1.9)，检查文件摘要和厂商签名再解包。已有同版本时可用环境变量 `LCEDA_PRO_EXE` 指向经过验证的可执行文件。其他版本须另做兼容验证。
- `-Register` 将当前目录的 Python、服务路径写入项目下的 `.codex/config.toml`，复制技能到 `.agents/skills/lceda-board-workflow`。已有不同配置时保留原文件并报告冲突。若使用独立客户端，可省略此开关。分发包不含绑定原电脑路径的用户配置。
- 环境准备只覆盖 PCB 绘制和复核。重编固件、重画机构、复跑 HSPICE 另按[固件说明](../06-拾光L蓝牙版/固件/README.md)、[结构说明](../06-拾光L蓝牙版/结构/README.md)、[仿真说明](../06-拾光L蓝牙版/核验/供电仿真/README.md)准备工具。无需这些工具也能打开既有成果。

## 从布局开始走一遍

先保存自己的更改，并在专业版中关闭自己打开的**同一设计**。源文件会复用内部文档标识，原生编辑阶段一次只跑一个作业。下例使用未用过的标签 Lab01。第一次先跑到布局比对。确认专业版已就绪后，第二条续跑到重新导出和本地发布。

```powershell
& $py -X utf8 -B "$agent\build.py" rebuild --tag Lab01 --variant full --stack two --through layout
& $py -X utf8 -B "$agent\build.py" resume --tag Lab01
& $py -X utf8 -B "$agent\reprocheck.py" Lab01 --one
```

- `rebuild` 未指定 `--through` 时一次跑完。新标签为 2–10 位英文字母或数字，须以字母开头，不可占用 R5、G4、Windows 保留名或原有目录。每次另建 `_work/rebuild/<标签>`。复制参考图、机构、采购、固件与设计源。原版 R5 的两包光绘只供机械脚本核对引文。重新生成所选版的器件坐标、走线和固件接口。
- 依次可停在 `checks / layout / make / draw / reopen / illustrate / review / docs / publish`。在工作副本看 `job.json` 和 `comparison.json`。校验通过的副本在该作业自己的 06 目录内。成品总入口、采购说明及首板记录仍以交付区为准，副本中的可视入口只指向本次工程。
- 若发生中断，先看最后完成阶段。普通未完成阶段可以用 `resume` 接续。已存在 `native-write-started.txt` 且 draw 未完成时禁止向同一个板重复写入。先核实本作业的会话和导出，保留现场，换新标签再跑。切勿批量关闭用户窗口。
- 本程序验证原版复现，位置、走线和接口必须与交付基准一致。要开发新方案，先用 `prepare` 代替 `rebuild`，在副本内更改 [设计源文件](../06-拾光L蓝牙版/设计/requirements.json)和相应校验基准，经副本自己的 agent.py 分阶段执行。新的几何、固件、壳体及报价须重新确认。不要借用本版核验结论。

## 九个 MCP 工具

| 工具 | 用途 |
|---|---|
| inspect_scope | 确认需求、工作区、依赖与输入摘要 |
| editor_status | 连接专业版原生 MCP 并确认本地模式 |
| run_stage | 标定、建板、布线、整理和几何检查。复核引脚、镜像、供电、成本和机构 |
| make_project | 生成各页原理图和 PCB 初始工程，验证逐条图元及整份文件 |
| run_editor | 按工程标识操作本地专业版。读写、铺铜、检查、保存、重开和导出 |
| audit_cam | 对照设计、原生文件夹、便携工程、网表、光绘、钻孔与实际连接 |
| render_docs | 生成原理图 PDF、光绘视图和交互查板 |
| publish_local | 有条件地签收本地副本。传 verify_only=true 时只查既有记录 |
| compare_costs | 按批量制板、整套物料与运费计算总额。200 元是目标 |

[server.py](server.py) 固定工作区和可用动作。生成和覆盖检查保护已发布基线。每次调用留下时间、输入参数、状态和文件摘要，日志位于对应工作区 `06-拾光L蓝牙版/核验/agent.jsonl`。原生会话的暂存文件另在 `_work/sgl`。所有输出均为本地资料。

### 从原生编辑到生产文件

1. 布局阶段依次调用 calibrate、generate、route、finish、verify。检查引脚、固件、电源、成本及外壳。基准一致才进入 make_project。
2. [eda.py](eda.py) 在本次作业的隐藏会话中执行 design。保存前读取真实焊盘、线段、过孔、飞线、原理图和 DRC。专业版该版本曾在保存时漏写 T 接自动分段。[snapshot.py](snapshot.py) 在独立副本中依据原生标识及精确端点恢复这些段。缺少可靠依据就停止。
3. 另开副本运行 reopen，重读、再查 DRC 和导出。reclose 后另开 illustrate 渲染各页，避免与光绘导出共享编辑状态。再次 reclose。只关闭本作业自己打开的隐藏会话。
4. [review.py](review.py) 与 [camcheck.py](../06-拾光L蓝牙版/设计/camcheck.py) 比较原生源、epro2、原理图引脚、布线以及光绘的实际连通性。四层还检查内地和避空。复核后 render_docs，最后 publish_local 并只读查验一次。
5. [tests.py](tests.py) 含正反例。可在不打开窗口的情况下运行。交付文件摘要、打包路径及离线页面可再用 [verify_delivery.py](verify_delivery.py) 与 [check_portal.py](check_portal.py) 核查。设计检查与实际加工、首板测试是不同的验收环节。

## 交付与复核

完整分发包的根目录有 `00-完整性核对.sha256`。刚解压时按下列第一条命令核对。检查不需要安装三方依赖。请在自己另存或编辑前进行。平时在原工作区开发时去掉 `--require-manifest` 即可检查已有交付、报价、各分项摘要、图纸和文档引用。

```powershell
python -X utf8 -B "$agent\verify_delivery.py" --require-manifest
& $py -X utf8 -B "$agent\tests.py"
& $py -X utf8 -B "$agent\check_portal.py" --files 390 1440
```

首次使用时 `python` 需为 3.11 或更新版本。后两条使用本工程的环境。[页面自检](check_portal.py) 在临时文件中测试本项目的离线页面。加 `--files` 会在本机浏览器内逐个读取四包真实 Gerber，检查匹配、选错版、损坏、过大和重新选择文件等情况，全程不上传。另有 [A3 审稿图生成程序](proofsheet.py)、[采购与审查汇总](handbook.py)、[随盒使用卡](gift.py)和[入口生成程序](portal.py)。重生成文件会改变分发摘要。建议保留原包并在副本上进行。

[package.py](package.py) 使用 `--tag` 另建打包工作目录，压缩后重新解包并核对。仅在同一标签加 `--promote` 时复制到项目根目录，已有同名文件时停止。既有 01 资料中的旧项目跳转只在分发副本内改为回到本版入口。包内不包含工具运行时、动态调用日志、其他旧版项目及用户配置。

本机已重新加载项目级技能和 MCP，并通过当前 Codex 会话直接检查连接，重开 C 双层、读回焊盘及走线、执行 DRC 和核准四份工程摘要。在独立解压副本内安装依赖、注册 MCP、复算 C 布局、生成新工程并复核原有光绘。完整原生绘制与重开记录见[重建记录](../06-拾光L蓝牙版/核验/重建记录.md)。QMK 与蓝牙固件的构建、模拟及摘要另见[固件复现](../06-拾光L蓝牙版/固件/复现与测试.md)。

[镜像自检](check-images.ps1) 对照三份烧录文件、编译的键表、分区与两套板上连接。本机已有单独的 esptool 4.11.0 环境。首次在解压副本上使用加 `-Prepare`，需 uv 与联网。脚本不扫描串口、不写设备，详见[烧录指南](../06-拾光L蓝牙版/固件/README.md)。

## 学习参考

- [嘉立创专业版 CLI 文档](https://prodocs.lceda.cn/cn/api/guide/cli.html)用于确认原生服务和本地编辑模式。[官方格式技能](https://github.com/easyeda/easyeda-format-skill/tree/c0ffeb4bcc03047bb32d88db9faed24e5ebcad30)与 [eprj3 格式](https://github.com/easyeda/easyeda-eprj3-format/tree/211ebee8cb269a7c7b05950e4f9f1d443b293859)用于建立图元校验和目录结构。随附格式技能归其原作者，许可见压缩包内的许可文件。
- 对照过 [easyeda-agent](https://github.com/zhoushoujianwork/easyeda-agent)、[EasyEDAMcp](https://github.com/BlackMesaTech/EasyEDAMcp) 和 [jlcmcp](https://github.com/hyl64/jlcmcp) 的接入思路。本项目使用厂商现成的本地服务，另写项目内的九个工具。无需安装这些第三方桥接程序。

[回工程入口](../06-拾光L蓝牙版/工程入口.html)　[查阅核验记录](../06-拾光L蓝牙版/核验/README.md)　[下单审查](../06-拾光L蓝牙版/下单审查.html)
