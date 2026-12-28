---
name: lceda-board-workflow
description: Operate the local 嘉立创 EDA 专业版 (JLCEDA Pro) design and engineering review workflow for 拾光 L12 / SG12L. Use for editing this board, running its native MCP, comparing R5/G4, checking PCB, DRC, CAM, schematics, firmware, enclosure or ENIG quotes. Produces local engineering artifacts only.
---

# 拾光 L12 的嘉立创工作流

先定位同时包含 06-拾光L蓝牙版 与 07-嘉立创Agent 的项目根目录。详细命令见 07-嘉立创Agent/README.md。若无法从当前会话加载 lceda-board-workflow 的 MCP，使用项目内的 agent.py 作为同一 stdio 服务的客户端。绝不把可导入文件等同于编辑器实跑。

## 识别版本

1. 用 inspect_scope 和 editor_status 读取需求、布局摘要、签名客户端的运行状态和本地模式。未启动时先运行 07-嘉立创Agent/start-eda.ps1。只用本地工程，遇到在线模式、工程标识不符或界面有未保存工作时保留原窗口。
2. 先看 06-拾光L蓝牙版/工程入口.html、下单审查.md 与 设计/requirements.json。C 是全板，S 要在壳内手焊左侧一列。R5 为双层 C5 丝印。G4 为四层 7628。四层和双层的同字母版本共用外层电路。两种壳内结构不可混配。
3. 查看现有工程用 publish_local 的 verify_only=true 核查签收记录。run_editor 的 present 只打开已发布工程的窗口，核对原生走线与 DRC，缩放到板框。勿在用户正编辑的窗口执行绘图或自动关闭。

## 新建和复核

- 在新的隔离目录重建。使用 build.py 的 rebuild 入口，指定 full 或 compact、two 或 7628、未使用的字母数字标签。要改电路时先建立副本，核对主控引脚、安装面、天线、外接接口和物料，再调用同一流水线。不要覆盖已签收的制板包。
- 了解专业版格式时读 _work/sgl/docs/easyeda-format-skill/skill_zh-cn/SKILL.md 和相应图元定义。每条记录、完整文档以及原生 format.validate 均需验证。勿跳过无网焊盘、定位孔、槽或多针脚号。
- 生成顺序为 calibrate → generate → route → finish → verify → make_project。再调用 run_editor 的 design → snapshot → reopen → reclose → illustrate → reclose。每步等待并检查结果。只有第一次 design 进行实际批量画线、打孔与铺铜。重开后的表格、DRC 与 CAM 决定是否可用。illustrate 使用独立临时会话，以避免专业版 SVG 导出停滞。
- 运行 audit_cam 和 render_docs。比较保存前后光绘、原生文件夹与 epro2 的逐线端点及过孔。四层另查相邻内地连续性、叠层和非地孔避空。运行 pin_check、firmware_check、supply、budget、enclosure。只有校验通过后才可 publish_local 并用 verify_only=true 验证副本。
- 写入命令超时后先核对会话和文件，禁止对部分写入的板再画一次。需要停用时仅用 close / reclose 关闭属于该工作副本的隐藏会话。保留错误记录并用新标签再建。
- 报告按布线回读、原生 DRC、原理图、电气/工艺复核、首板实测和板厂审核分别写。预算按制作一套实际采购的整批金额核算。200 元为目标值，优惠只在有依据时计算。报价可比较参数，不填用户信息，不向外上传，不提交订单，不付款。不得代填实测。
