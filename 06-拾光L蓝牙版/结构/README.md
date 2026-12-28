# 拾光 12L 结构包

先读[装配手册](装配说明.html)。只想看看键盘，可以打开[离线装配透视](装配透视.html)、[原图对照](原图对照.html)和[姓名纸样](铭牌与描字纸.html)。准备打印时看[首件与打印检查](打印试装核对.html)，按[分色排版](分色排版/材料与打印费.html)取一套 29 件。建议先做 C 整板。S 的 K1、K5、K9 需要手焊左架。

原作没有公开外壳设计源档。这里的外形、键帽、旋钮和字牌依据原作图片与轴位重新建模。偏心指窝、握持纹、铭牌、装饰线和颜色都是重建设计。实拍图和模型对照见[标点与误差](照片选件/选件说明.html)。尚未实物打印、插装或验收。

## 在机械 CAD 中使用

| 板型 | 实际装配 | 仅查钢网位置 |
|---|---|---|
| C 一体板 | [SG12L-projectR5-Assembly.step](MCAD/SG12L-projectR5-Assembly.step) · [分件明细](MCAD/SG12L-projectR5-Assembly.csv) | [SG12L-projectR5-StencilCheck.step](MCAD/SG12L-projectR5-StencilCheck.step) |
| S 小板和左列手焊架 | [SG12L-S-projectR5-Assembly.step](MCAD/SG12L-S-projectR5-Assembly.step) · [分件明细](MCAD/SG12L-S-projectR5-Assembly.csv) | [SG12L-S-projectR5-StencilCheck.step](MCAD/SG12L-S-projectR5-StencilCheck.step) |

1. 按 **STEP AP214、毫米、保留装配树和颜色** 导入对应的 Assembly。建议保留实体间的独立边界。外接尺寸应为 **134.30 × 102.40 × 42.68 mm**，其中包含脚垫和最高的 E3。C 版用粉壳 F 帽，S 版用蓝绿壳数字帽，机械轴心完全相同，两套外观均可配两种主板。
2. 原点在 C 板框外接矩形的左上角，板顶 Z0，底 Z−1.60。沿用 Gerber 和右手坐标，X 向右，Y 正向朝远端进线口，Z 正向朝键帽。与本工程 placement.json、装配手册的正面坐标比较，**Y 取负**。S 板沿 X=22.5 起，保留整机基准，导入时不要单独居中。
3. 在 00_PCB 中找含实际钻孔和长槽的主板。01_Enclosure 有底盒、面壳、定位板、铭牌和 S 版左架。02_Fasteners 下为螺丝、套筒和足垫。03_Keys 与 04_Dials 可检查按键、字槽、D 轴和指窝。05_USB 中为插座壳、舌片和引脚，06_Population 按位号列出其他器件。S 另有 07_Wire_routes 表示手焊线通道。
4. 以十字轴和 D 轴中心检查配合，按键向下 4.0，旋钮按 0.8 下压并转满一圈。STEP 为松开位置的静态实体，未附约束或运动副。可直接打开[行程校核](核验/行程间隙.csv)、[接口进出校核](核验/接口路径.txt)、[装配间隙](核验/装配间隙.txt)。旋钮转动占位使用最大外径，J1、J2 优先选 12 × 7.53 以内直头，J3 已按 17.5 × 10 复算。外接线头属于校核工具，不随整机常驻。J1、J2 按实物图采用口沿伸出 0.48，口心 Z−3.23。J3 口心 Z−5.65，局部槽底 Z−11.40，装配模型外伸按板图 2.00。接口路径另对插座外伸至 3.50 的包络进行检查。
5. 双色标记与主件分开，E4 下环与握持段分开。采购件按图纸重建外形、关键机械脚和安装面，简化内部结构、焊锡、螺纹、镀层、白油文字及非机械接点。机螺钉和自攻螺钉的公称牙径进入底孔，属于预期设计咬合。S 线束按折线路径展示，A3 的 16 条连接关系供查端子。只按 [A6 单尾分支图](预览/A6-S版分支裁线.svg)初裁 22 段，含 6 根短尾，共 754 mm。静态 MCAD 模型只用于空间和安装核对，不能直接当作供应商零件生产图。
6. **打印或切割仍取加工文件。** STEP 由同一组参数重新拉伸、回转、放样和布尔切削，孔、圆柱与部分倒角采用解析曲面。E4 菱纹握持区在 STEP 中按最大直径 34 的圆柱建模，保守包络使整只钮的体积比精细 STL 大 4.31%。其余每台 28 件与 STL 的体积差均在 0.17% 内。纹路印刷细节、装饰和 D 孔尺寸以对应的 STL、3MF 与定位板 DXF 为加工依据。

### 叠看钢网与板框

单独打开同版 StencilCheck。00_PCB 为钻好孔的基板，另两组是 GTP 和 GBP **开口的正实体**。顶面从 Z0 到 +0.125，底面从 Z−1.725 到 −1.60。隐藏任一组可查看另一面，不要合并到整机。它们表示要开孔的位置，未建模钢片边框、实物焊膏塌落和回流后高度。由此文件直接下料会反转开窗含义。实际制作请用[同版钢网 ZIP](../钢网/README.md)。

本次基准为双层 R5。C、S 分别从[整板制板包](../制板/C/SG12L-projectR5/Gerber.zip)和[小板制板包](../制板/S/SG12L-S-projectR5/Gerber.zip)读取 GKO、PTH、NPTH、锡膏源图摘要。孔表按已包含过孔的 PTH 主文件统计，不重复叠加单独的 Via 钻孔层。C 共 296 孔，含 181 个过孔，S 共 288 孔，含 190 个过孔。各含 16 个腰形孔，另有 2 条长槽。对位模型用同工程手工钢网两面实际开窗。C 为 153 + 313，S 为 141 + 313。四层选项若沿用相同 1.60 mm 厚度、外形、器件及固定点，可沿用机壳。STEP 板上的过孔仍以双层 R5 为准。

### 回读结果

| 文件 | 分件实例 | 回读实体 | 无效实体 | 回读外接尺寸 mm |
|---|---:|---:|---:|---|
| C 整机 | 267 | 304 | 0 | 134.30 × 102.40 × 42.68 |
| S 整机 | 302 | 337 | 0 | 134.30 × 102.40 × 42.68 |
| C 钢网对位 | 467 | 467 | 0 | 125.70 × 93.80 × 1.85 |
| S 钢网对位 | 455 | 455 | 0 | 99.90 × 93.80 × 1.85 |

各文件在单独进程中用 OCCT 的 STEPControl_Reader 读回。对每个实体运行 BRepCheck_Analyzer，核对实例树、尺寸、体积、文件结尾和哈希。共 1,563 个实体，四文件中导出前后加总体积最大相对差为 3.98 × 10⁻¹⁰。体积是分件求和，不能用于整机称重。检查器和导出器使用同一几何内核，尚未验证其他 CAD 软件导入。若软件把子装配展开成平级实体，可查同名 CSV 的分组、名称、位置和体积。

[按位号查整机](核验/位号与STEP实例.csv)覆盖 C 板 159、S 板 153 个板图位号，合计 312 项，列出对应 STEP 组名、实例及右手坐标。[S 线束实例](核验/S版线束与STEP实例.csv)按 A6 裁线 CSV 的行序编为 W01–W22。前六根是从单点到同网分支的短尾。例 T-L9_2 表示 T-L9.2，分支按含绝缘 Ø0.90 的球体留位，导线外径按 0.54 模拟。为便于逐件查看，分支附近约 1.10 mm 内将线头渐缩，J5、J6 的八个线端由 A6 预留的焊点延伸至 Z−1.635 的焊盘表面。该处形状用于显示接合关系，剥线长度、线芯直径与堆锡量由实际材料决定。U3 由模块基板与屏蔽罩两部分组成，TP 和 J4–J6 按裸焊盘表示。

[STEP 回读汇总](核验/STEP回读.csv) · [逐件体积对照](核验/打印件与STEP体积.csv) · [C 开窗表](MCAD/SG12L-projectR5-StencilCheck.csv) · [S 开窗表](MCAD/SG12L-S-projectR5-StencilCheck.csv)。[按位号定位 920 个钢网开口](核验/钢网开口与STEP实例.csv)。在表中查板型和位号，再在 StencilCheck 中选择对应的 GTP 或 GBP 实例。U6.13 分作两窗，C 为 GTP_152、GTP_153，S 为 GTP_140、GTP_141。每份 STEP 旁的 JSON 记录版图、制板包、钢网与模型摘要、导入尺寸和体积误差。时间戳会随重建变化，重新导出后须重新回读。

## 在项目根目录核验

下面的 PowerShell 命令从 F:\键盘小礼物 运行。改名或移动项目时，保留 01-原作资料、06-拾光L蓝牙版、_work 的相对层级。仅做只读核验时，使用 Python 3.10 以上版本即可，无需安装 CAD 或 Blender。

~~~powershell
$src = '06-拾光L蓝牙版\结构\源文件'
python -B -X utf8 "$src\audit.py"
~~~

该命令复核双层制板包和钢网来源、布局摘要、STEP 摘要及开口坐标、STL 闭合边、3MF 结构、已存的装配及截面记录和本地链接。请不要以 python -O 运行，几何脚本使用 assert 作为失败门限。只读模式不会重跑 CAD 几何或三维干涉，不会安装软件或联网。

## 重建方法与版本

工作环境为 Windows x64、CPython 3.11.9。工程目录有原先的 _work/deps 和 _work/sgl/mech 时会优先使用它们。可另建项目内独立环境安装固定版本，保留现有系统环境。如原工作站保留本轮构建归档，cad_kernel.py 在当前 Python 无 OCP 时，会自动尝试 _work/sgl/mech/step-run-R5/ocp。无需修改系统 PATH。移交其他电脑时按下列命令从 PyPI 安装，归档不能跨 Python 版本或操作系统复用。所有重建命令会改写结构下的同名输出，改参数前保留副本。

~~~powershell
$src = '06-拾光L蓝牙版\结构\源文件'
$mech = '_work\sgl\mech'
python -m venv "$mech\venv-model"
$py = "$mech\venv-model\Scripts\python.exe"
& $py -m pip install --index-url https://pypi.org/simple -r "$src\requirements-mech.txt"
& $py -B -X utf8 "$src\rebuild.py" read-step
~~~

| 阶段 | 工作内容 |
|---|---|
| audit | 只读核对当前文件，默认阶段 |
| read-step | 从已有 4 个 STEP 回读所有实体，更新回读摘要和 58 项打印件对照 |
| cad | 从 parts.py、设计和 R5 CAM 源重建四份 STEP，再回读 |
| print | 重建 STL、3MF、DXF、首件、照片选件、逐层检查和分色材料表 |
| fit | 重算整体干涉、接口进出、线束、轴耳、天线距离和相关图纸 |
| viewer | 重建 GLB、装配透视和多视角可见率、照片标定数据。离屏渲染需可用 OpenGL |
| docs | 根据说明文档、模型字槽与 VIA 键位重建手册、描字纸和图像对照页 |
| models | 依次执行 print、fit、cad、viewer、docs，最后只读复核。静态 Cycles 图单独运行 |

~~~powershell
& $py -B -X utf8 "$src\rebuild.py" cad
& $py -B -X utf8 "$src\rebuild.py" fit
& $py -B -X utf8 "$src\rebuild.py" audit
~~~

S 线束从 [A6 裁线数据](核验/S版分支裁线.csv)读取，若改了轴位、焊盘或接线，先执行 fit 刷新该表，再执行 cad。左架上的三个轴座、三颗灯和 H1、H2 随结构装入，S 的 PCB 位号表中没有这些手装件。H5 在 S 版只保留空孔。H4 默认使用金属螺钉。改用尼龙时，先按[选件说明](打印试装核对.html)准备螺纹，再在模型树内替换 H4_screw，保留套筒。

修改机械尺寸时，编辑[几何源文件](源文件/parts.py)，查看[操作入口](源文件/rebuild.py)，再按需运行 models。各阶段按单进程逐项启动，Windows 中建模最多用 3 个逻辑核心，渲染最多用 4 个，工作集约每 0.2 秒采样一次。默认 1,340 MiB 为脚本保护值，超过时会停止本轮子进程并报错。单次采样不等于系统保证的内存硬上限。本机分开运行四份导出作业的最大采样值约 481 MiB，单独回读最大约 413 MiB。CAD 正文在[三维内核桥接](源文件/cad_kernel.py)、[CAM 读取](源文件/cad_sources.py)、[分件导出](源文件/cad_export.py)、[实体回读](源文件/cad_check.py)及[摘要对照](源文件/cad_summary.py)。钢网解析针对项目内的 R5 Gerber 语法和开孔策略。

### 依赖及来源

- [NumPy 2.2.6](https://pypi.org/project/numpy/2.2.6/)、[SciPy 1.15.2](https://pypi.org/project/scipy/1.15.2/) 用于数据与相机拟合，[Shapely 2.1.2](https://pypi.org/project/shapely/2.1.2/) 处理二维轮廓。
- [manifold3d 4.0.0](https://pypi.org/project/manifold3d/4.0.0/)、[mapbox-earcut 2.1.0](https://pypi.org/project/mapbox-earcut/2.1.0/)、[trimesh 5.2.6](https://pypi.org/project/trimesh/5.2.6/) 生成、切割和验证制造网格，[lxml 6.1.0](https://pypi.org/project/lxml/6.1.0/) 与 [NetworkX 3.5](https://pypi.org/project/networkx/3.5/) 读取 3MF 及组装关系，[ezdxf 1.4.2](https://pypi.org/project/ezdxf/1.4.2/) 复读定位板。
- [cadquery-ocp-novtk 7.8.1.1.post1](https://pypi.org/project/cadquery-ocp-novtk/7.8.1.1.post1/) 提供 Open CASCADE 7.8.1 的 Python 绑定，MCAD 直接调用 OCP，不需要额外安装 CadQuery GUI 或 VTK。
- [Matplotlib 3.10.1](https://pypi.org/project/matplotlib/3.10.1/) 用于 DejaVu Sans Bold 字槽，[Pillow 11.1.0](https://pypi.org/project/pillow/11.1.0/) 输出离屏图，[Markdown 3.8.2](https://pypi.org/project/Markdown/3.8.2/) 生成手册，[psutil 7.2.2](https://pypi.org/project/psutil/7.2.2/) 记录工作集。
- [ModernGL 5.12.0](https://pypi.org/project/moderngl/5.12.0/)、[glcontext 3.0.0](https://pypi.org/project/glcontext/3.0.0/) 做离屏颜色和投影像素统计。查看装配透视页仅需要支持 WebGL 2 和 gzip 解压的浏览器。
- [固定版本清单](源文件/requirements-mech.txt)与[可选静态图环境](源文件/requirements-still.txt)。Blender Python 使用 [bpy 4.5.4](https://pypi.org/project/bpy/4.5.4/) 和单独的 [NumPy 1.26.4](https://pypi.org/project/numpy/1.26.4/)，不要与建模环境混装。

### 可选静态成品图

先运行 viewer，让 scene.py 和 photo_scene.py 写出 _work/sgl/mech/visual 的各版本数据。然后用独立环境无窗口渲染。可按编号指定局部图，也可重建所有视角。不同硬件、采样和降噪引起的像素差异不影响制造件。

~~~powershell
& $py -B -X utf8 "$src\rebuild.py" viewer
python -m venv "$mech\venv-still"
$still = "$mech\venv-still\Scripts\python.exe"
& $still -m pip install --index-url https://pypi.org/simple -r "$src\requirements-still.txt"
& $py -B -X utf8 "$src\rebuild.py" stills --blender-python $still --views 03 04 08 10
~~~

内置 stills 命令使用 CPU 低负载路径。每张图保持原尺寸，以 36 次为采样上限并启用自适应采样。渲染时切成四块，接缝两侧各多算 48 像素。每一块由 Open Image Denoise 降噪，按 AgX 映射色彩，再由 Pillow 裁去重叠带并拼合，防止全帧降噪短时占用过高。以 04 为例，工作站用 4 个逻辑核心约 4 分钟，最大采样工作集约 1,168 MiB。若重建时资源吃紧，逐张指定编号，并关闭并行启动的其他渲染任务。

照片选件对应的 ref00、ref02、ref03、ref04 是原作对照图，和通常编号 03、04 的整机接口视角不同。要重出全组，把末尾四个编号替换为 01 02 03 04 05 06 07 08 09 10 11 12 13 ref00 ref02 ref03 ref04。每个视角独立运行，上一张的灯光和隐藏状态不会带入下一张。

