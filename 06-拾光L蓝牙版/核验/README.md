# 工程核验索引

**四份工程都已在嘉立创 EDA 专业版 4.1.128 中完成原生绘制、保存、重开和导出。** 原理图严格检查无问题，DRC 违规 0、飞线 0，按光绘重建的网络未发现开路、短路或孤立铜。还没有板厂审稿、实物或 USB 合规测试。只用[制板目录](../制板/README.md)中与板型、层数匹配的文件准备打样。

## 先核对项目名

| 工程 | 丝印 | 原生走线和焊盘 | 原生 DRC | 光绘回读 | 复核数据 |
|---|---|---|---|---|---|
| SG12L-projectR5 | SG12L C5 | [C 双层](C/native/SG12L-projectR5/reopen/compare.json) | [0 / 0](C/native/SG12L-projectR5/reopen/drc.json) | [109 网](C/native/SG12L-projectR5/reopen/CAM回读.txt) | [重开](C/native/SG12L-projectR5/reopen/replay.json) |
| SG12L-projectG4 | SG12L G4 | [C 四层](C/native/SG12L-projectG4/reopen/compare.json) | [0 / 0](C/native/SG12L-projectG4/reopen/drc.json) | [109 网](C/native/SG12L-projectG4/reopen/CAM回读.txt) | [重开](C/native/SG12L-projectG4/reopen/replay.json) |
| SG12L-S-projectR5 | SG12L-S C5 | [S 双层](S/native/SG12L-S-projectR5/reopen/compare.json) | [0 / 0](S/native/SG12L-S-projectR5/reopen/drc.json) | [107 网](S/native/SG12L-S-projectR5/reopen/CAM回读.txt) | [重开](S/native/SG12L-S-projectR5/reopen/replay.json) |
| SG12L-S-projectG4 | SG12L-S G4 | [S 四层](S/native/SG12L-S-projectG4/reopen/compare.json) | [0 / 0](S/native/SG12L-S-projectG4/reopen/drc.json) | [107 网](S/native/SG12L-S-projectG4/reopen/CAM回读.txt) | [重开](S/native/SG12L-S-projectG4/reopen/replay.json) |

另在正常可见窗口打开了交付目录内的 C 双层工程，现场复读 159 个位号、548 个电气焊盘、2,366 段线、181 个过孔，状态见[可见窗口复查](C/native/SG12L-projectR5/reopen/status-present.json)及[现场 DRC](C/native/SG12L-projectR5/reopen/visible-drc.json)。V4.1.128 窗口中的 SG12L-C5 为 PCB 图页，工程名中的 R5 是归档版本。界面中铜层红蓝为编辑器图层颜色，白色阻焊和沉金在下单工艺中选择。

## 如何理解证据

1. [轴心标定](轴心基准.txt)从原定位板图和原 PCB 图提取 16 个中心。点坐标见[标定表](轴心基准.csv)。标定属于像素级对照，实体公差另验。
2. [C 几何检查](C/geometry.json)和 [S 几何检查](S/geometry.json)用于核实源布局。工程代号下的 manifest、原生图元格式记录、首轮读回、DRC 与 export 保存首次编辑结果。**它们不是另一组制板候选。**
3. 这版客户端在批量布线保存后，磁盘文件相对原生内存结果缺少部分自动拆分的 T 接线段，C 为 162 段，S 为 165 段。工具只在独立副本按原生标识、端点、线宽、网络和层号补齐，同时规范分组和可视属性类型。禁止猜测路径。详见 [C 归一化记录](C/native/SG12L-projectR5/reopen/normalization.json)和[处理脚本](../../07-嘉立创Agent/snapshot.py)。原始工作副本不会用于交付。
4. reopen 内的十份格式验证、[原理图引脚](C/native/SG12L-projectR5/reopen/原理图引脚回读.csv)、[实体焊盘](C/native/SG12L-projectR5/reopen/焊盘回读.csv)、[图纸比对](C/native/SG12L-projectR5/reopen/sch-compare.json)、DRC、CAM、epro2 与原生源文件对照，才是重开后的判断依据。相同脚号可以对应多个实体焊盘。无铜孔按钻孔图单独核对。
5. [C 双层交付摘要](C/native/SG12L-projectR5/reopen/publication.json)及其余三个项目的同名文件各登记 20 份交付文件和 5 份证据摘要。原理图、制板包、原生目录和便携副本属于同一版本。自己编辑或另存后应重新回读和导出。
6. [全流程重建记录](重建记录.md)来自四个独立作业。原生工程每次有不同的时间戳与标识，制板几何逐层比对。原始作业目录保留在本机工作区，分发包附核验结果和[重建程序](../../07-嘉立创Agent/README.md)。

## 制造与电气审查

| 关心的部分 | 复核内容 |
|---|---|
| 工艺 | [两层工艺](工艺对照/工艺合规说明.md) · [四层工艺](工艺对照/四层工艺复核.md) · [最小线宽与间距](工艺对照/两板工艺能力对照.csv) |
| 审稿图 | [C 双层钻孔图及局部放大](../制板/审稿图/SG12L-projectR5.pdf) · [其余版本](../制板/README.md) · [审稿图程序](../../07-嘉立创Agent/proofsheet.py) |
| 临界开孔 | [HRO 和 MX 二次核验](二次复核/孔位/孔距二次核验.md) · [替代件调查](二次复核/孔位/替代件查证.md) · [孔位列表](工艺对照/待确认孔位.csv) |
| USB 与供电 | [走线及回流](USB与电源/README.md) · [四层截面假设](USB与电源/四层对比.md) · [实际导出内地](USB与电源/四层实板/README.md) |
| 采购 | [四份板的 35 组装板件与 36 项采购对应](二次复核/采购/README.md) · [网表及用量复核](二次复核/采购/回读结果.txt) |
| 冷启动 | [60 个器件、291 个引脚二次检查](二次复核/上电/结论.md) · [检查输出](二次复核/上电/check.txt) · [固件电气复核](../固件/独立电气复核.md) |
| 负载与偏压 | [HSPICE 行为模型](供电仿真/README.md) · [偏压波形](供电仿真/E_bias.svg) · [电容选型](../采购/直流偏压核算.md) |
| 供电边界 | [四版网表、39 个仿真工况、电压和挂起](二次复核/USB边界/README.md) · [近端测点](二次复核/USB边界/近端测点.csv) |
| 试装与焊点 | [键帽、套筒、螺钉配合](二次复核/试装/README.md) · [识别电阻与编码器接地耳](二次复核/试装/J1焊接放大图.svg) |
| 首板 | [装配与试件](../结构/装配说明.html) · [测试点位置](../首板验收/实物测点.svg) · [逐项验收](../首板验收/首板验收.html) |

首轮测试从 J2、J3、J4 全部留空开始。配置前整机电流和配置后两下游口的测试总电流是两个不同指标。U4 限流、U5 折返、U6 故障脚、蓝牙峰值和挂起功耗均须在实物上验证。R5 或 G4 的 DRC 通过均不等于量产放行。

[回工程入口](../工程入口.html)　[查看下单审查](../下单审查.html)
