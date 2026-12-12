---
title: "UAV 倾斜摄影测量端到端工程：实景三维、4D 产品自动化 QA/QC 与 1:500 DLG 交付"
date: 2026-12-12
draft: false
description: "以 782 张 DJI Phantom 4 RTK 影像为输入，完成空三平差（重投影 RMS 0.57 px）→ ContextCapture OSGB 实景三维 → 2.8 cm DOM/DSM 与 0.5 m CSF 裸地 DEM → Python 自动化质检与 CAD 轻量化交付 → 1:500 DLG 数字线划图的完整生产链。"
summary: "782 张 RTK 影像 · 空三重投影 RMS 0.57 px · 2.8 cm DOM/DSM · 9,684 万点 CSF 滤波 · nDSM 自动质检 PASS · 面向南方 CASS 的高程点抽稀与 1:500 DLG 成图闭环。"
tags: ["Photogrammetry", "UAV", "ContextCapture", "OSGB", "4D Products", "DEM", "Point Cloud", "CSF", "Python", "QA/QC", "南方 CASS", "DLG"]
categories: ["Photogrammetry", "Case Study"]
ShowToc: true
TocOpen: true
cover:
  image: "/images/posts/uav-photogrammetry-4d-qaqc/01-osgb-overview.webp"
  alt: "GreenIsland 测区 ContextCapture OSGB 实景三维模型全景斜俯视"
  caption: "GreenIsland 测区实景三维模型（ContextCapture OSGB，782 张正射 + 倾斜影像联合重建）"
  relative: false
---

> **一句话概括**：以一台 DJI Phantom 4 RTK 采集的 **782 张**影像为唯一输入，在 **CGCS2000 / 3° 高斯-克吕格（EPSG:4548）** 基准下，打通 **空三平差 → OSGB 实景三维 → DOM / DSM / DEM → 自动化 QA/QC → 1:500 DLG** 的全链路，并用 Python 把大幅面栅格镶嵌、点云地面滤波、质检统计、专题制图与 CAD 端轻量化交付全部脚本化、可复跑。

## 1. 项目概览与核心技术指标

测区为一处约 **0.68 km²** 的校园型城市场景（项目代号 **GreenIsland**），地物以多层/高层教学楼、环形道路、田径场、景观水体和密集乔木为主——高差大、遮挡多、地面可见率低，是检验倾斜摄影与地面滤波算法的典型"硬场景"。

### 1.1 航摄设计与数据完整性

外业采用 **"正射 + 倾斜"双架次**组合：下视架次保证 DOM 几何精度，-60° 倾斜架次补足建筑立面纹理，二者共用同一相机组参与联合平差。

| 参数项 | 架次 A：正射航摄 | 架次 B：倾斜补充 | 汇总 |
| :--- | :--- | :--- | :--- |
| 影像数量 | 326 张 | 456 张 | **782 张 / 6.38 GB** |
| 云台俯仰角 | -90° | -60° | 正射 + 倾斜 |
| 相对航高 | ≈ 80 m | ≈ 100 m | 均值 91.67 m |
| 估算 GSD | 2.18 cm/px | 2.73 cm/px | 均值 **2.50 cm/px** |
| 相机 | DJI FC6310R，5472 × 3648，8.8 mm（等效 24 mm） | 同左 | 共用相机组自标定 |
| RTK 解算状态 | 固定解 100% | 固定解 100% | **782 / 782 Fixed** |
| POS 标准差均值（经 / 纬 / 高） | 1.30 / 1.27 / 2.67 cm | 1.51 / 1.20 / 2.92 cm | **1.42 / 1.23 / 2.81 cm** |

数据入库前先跑了一遍自动化完整性校验（**CRC32 + JPEG SOI/EOI 标记 + Pillow verify** 三重检查），782 张影像 **0 损坏 / 0 空文件**；同时解析 EXIF/XMP 中的 RTK 标志位、标定焦距（3666.667 px）与 `DewarpFlag=0`（未去畸变原片），据此决定在空三中开启径向 + 切向畸变自标定。

### 1.2 坐标系基准自动判定

测区中心经度 117.9936°E，按 3° 分带公式 `zone = floor((λ + 1.5°) / 3°)` 计算为 **第 39 带，中央子午线 117°E**。全链路统一采用：

- **建模与 4D 产品**：`EPSG:4548` — CGCS2000 / 3-degree Gauss-Kruger CM 117E（不带带号，便于 ContextCapture 与工程建模）；
- **国标成图备选**：`EPSG:4527` — CGCS2000 / 3-degree Gauss-Kruger zone 39（带带号）。

### 1.3 空中三角测量（AT）精度

| 质量指标 | 结果 |
| :--- | :--- |
| 影像定向成功率 | **781 / 782**（99.9%） |
| 每张影像特征点（中位数） | 36,520 个 |
| 连接点（Tie Points） | **133,091 个**，每张影像中位数 782 个，每点中位数 4 张影像观测 |
| 重投影误差 | **RMS 0.57 px**，中位数 0.36 px，最大 1.86 px |
| 光线交会距离 RMS | 0.1245 m |
| 相机位置不确定度（均值 X / Y / Z） | **5.3 / 5.7 / 3.7 mm** |
| 平差位置 vs. RTK POS 偏移 | 中位数 **5 mm**，最大 2.73 cm |
| 连接点三维位置不确定度（中位数） | 7.25 cm |
| 平均地面分辨率 | 28.36 mm/px |
| 平差耗时 | 34 min 32 s |

相机自检校结果稳定：两个架次独立优化后的焦距分别为 8.531 mm 与 8.527 mm，主点相对初值修正约 +10.7 px（X）/ -22 ~ -25 px（Y），径向畸变 K1 ≈ -0.264，两组参数高度一致，说明联合平差中相机模型没有出现发散或架次间的系统性冲突。

> **注**：本项目采用 **RTK POS 直接地理参考（无像控点）** 方案。上表反映的是**内符合精度**；外符合精度（独立检查点中误差）需另行布设 RTK 检查点评定，详见文末"局限与改进"。

## 2. 实景三维建模与 4D 产品生产链

```mermaid
flowchart LR
    A["外业航飞<br/>782 张 RTK 影像"] --> B["数据校验<br/>CRC32 / EXIF / XMP"]
    B --> C["ContextCapture 空三<br/>RMS 0.57 px"]
    C --> D["实景三维 OSGB<br/>78 瓦片 / 11,606 文件"]
    C --> E["DOM / DSM 分块<br/>42 + 42 tiles"]
    C --> F["密集点云 LAS<br/>78 块 / 9,684 万点"]
    E --> G["Python 窗口化镶嵌<br/>BigTIFF + 金字塔"]
    F --> H["CSF 地面滤波<br/>0.5 m 裸地 DEM"]
    G --> I["nDSM 自动质检<br/>PASS"]
    H --> I
    I --> J["专题制图 300 DPI"]
    D --> K["EPS 三维测图<br/>地物采集"]
    G --> L["轻量化 DOM<br/>JPG + JGW + PRJ"]
    H --> M["高程点抽稀<br/>CASS .dat"]
    L --> K
    M --> N["CAD / 南方 CASS<br/>1:500 DLG"]
    K --> N
```

### 2.1 ContextCapture 实景三维（OSGB）

两个架次分文件夹导入同一 Block，按 RTK 精度加权参与平差后，输出 **OSGB 分层 LOD 实景三维模型**：**78 个瓦片目录、11,606 个 `.osgb` 文件**，`metadata.xml` 中记录空间参考 `EPSG:4548` 与模型原点 `(588662, 4075897, 0)`。

{{< figure src="/images/posts/uav-photogrammetry-4d-qaqc/01-osgb-overview.webp" alt="OSGB 实景三维模型全景" caption="图 1　测区实景三维模型全景斜俯视：环形主干道、中轴教学楼群、田径场与景观水体整体结构完整，纹理连续" >}}

{{< figure src="/images/posts/uav-photogrammetry-4d-qaqc/02-osgb-detail.webp" alt="OSGB 实景三维模型建筑细节" caption="图 2　核心建筑群局部细节：-60° 倾斜影像补足立面纹理，窗格、檐口与建筑转角线清晰，为三维测图中房角点量测提供可靠依据" >}}

### 2.2 DOM / DSM：大幅面栅格的窗口化镶嵌

ContextCapture 按格网输出 42 块正射与 42 块 DSM 分块。直接在 GIS 软件中拼接 20+ 亿像元的数据既慢又容易爆内存，因此我用 `rasterio` 写了**流式窗口化镶嵌**：先严格校验 DSM / Ortho 分块的格网后缀一一对应、分辨率一致且为方形像元，再逐块计算 `Window` 偏移写入同一 BigTIFF，单块读写、内存恒定。

| 产品 | 分辨率 | 尺寸（像元） | 编码 / 压缩 | 有效覆盖 | 高程 Min / Mean / Max |
| :--- | :---: | :---: | :--- | :---: | :---: |
| **DOM** | 0.028 m | 22,143 × 26,786 | RGB uint8 · LZW (predictor=2) · 内部掩膜 | 92.26%（42.90 ha） | — |
| **DSM** | 0.028 m | 22,143 × 26,786 | float32 · DEFLATE (predictor=3) | 92.26%（42.90 ha） | 21.20 / 35.76 / 84.54 m |
| **DEM** | 0.5 m | 1,240 × 1,500 | float32 · DEFLATE (predictor=3) | 92.49%（43.01 ha） | 22.27 / 30.24 / 34.52 m |

工程细节上：DOM 以**同源 DSM 的有效值掩膜**生成内部 mask，确保 DOM 与 DSM 像元级严格对齐、无效区不出现黑边伪影；所有产品均构建 2× ~ 64× 平均重采样金字塔，GIS 端秒开浏览。

{{< figure src="/images/posts/uav-photogrammetry-4d-qaqc/03-dom-map.webp" alt="数字正射影像专题图 DOM" caption="图 3　数字正射影像专题图（DOM，0.028 m/px，EPSG:4548）：100 m 公里格网、双色比例尺与指北针由脚本自动绘制，300 DPI 出图" >}}

{{< figure src="/images/posts/uav-photogrammetry-4d-qaqc/04-dsm-map.webp" alt="数字表面模型专题图 DSM" caption="图 4　数字表面模型专题图（DSM，山体阴影 + 分层设色）：高程 21.2 ~ 84.5 m，高层建筑与行道树冠层清晰可辨" >}}

### 2.3 DEM：9,684 万点的流式 CSF 地面滤波

校园场景地面点稀少、建筑屋顶面积大，是 DEM 生产中最容易"翻车"的环节。我设计了一个**两遍流式**（two-pass streaming）滤波方案，在不把近亿点云一次性载入内存的前提下完成分类：

1. **Pass 1 · 稳健最低点提取**：以 0.5 m 格网分块流式读取 78 个 LAS（每次 200 万点），每格取第 5 百分位低点而非绝对最低点，抑制匹配产生的"向下飞点"；
2. **低点噪声剔除**：以 5.5 m 窗口中值滤波为参考，剔除低于局部中值 2 m 以上的异常格（15,606 格）；
3. **CSF 布料模拟滤波**：`cloth_resolution=1.5 m`、`rigidness=3`、`class_threshold=0.5 m`、500 次迭代；
4. **残留屋顶二次剔除**：在 8× 粗格网上做 10% 分位数滤波构建"宏观地形参考面"，高于参考面 5 m 的地面格判为残留屋顶并剔除（3,530 格）；若剔除量超过阈值，则自动以更大布料分辨率（2.5 m）重跑 CSF——**参数自适应而非人工反复试错**；
5. **DEM 内插与平滑**：Delaunay TIN 线性内插填补建筑/树冠空洞，再以 σ = 8 → 4 → 2 px 的多尺度归一化高斯松弛**只作用于空洞区**，消除大面积 TIN 三角面折痕，同时保持实测地面格高程不变；
6. **Pass 2 · 全量回标**：将所有原始点与最终 DEM 双线性插值面比较，±0.5 m 内判为地面点。

| 点云统计 | 数值 |
| :--- | :--- |
| LAS 分块 / 总点数 | 78 块 / **96,844,503 点** |
| 地面点 / 非地面点 | 27,468,149 / 69,376,354 |
| 地面点占比 | **28.36%** |
| 最终参与 DEM 内插的地面格网 | 969,856 格 |

{{< figure src="/images/posts/uav-photogrammetry-4d-qaqc/05-dem-map.webp" alt="数字高程模型专题图 DEM" caption="图 5　0.5 m 裸地数字高程模型（DEM，CSF 滤波）：建筑与植被被完整剥离，高程 22.27 ~ 34.52 m，景观水体与下沉广场呈现为局部低洼" >}}

## 3. Python 自动化质检与面向 CAD 的轻量化交付

整个后处理阶段由一个主控脚本串联 5 个步骤，**一条命令复跑全部产品与统计**，每步计时、末尾自动校验所有产物非空，并输出 JSON + Markdown 双格式质检摘要：

```text
run_phase3_pipeline.py
├── step1_mosaic_dom_dsm.py   # 42+42 分块 → BigTIFF DOM / DSM（窗口化写入 + 金字塔）
├── step2_las_csf_dem.py      # 两遍流式 CSF → 0.5 m DEM + nDSM 质检
├── step3_render_maps.py      # 300 DPI 专题图：格网 / 比例尺 / 指北针 / 色带
├── step4_eps_prep.py         # OSGB 结构质检 + 轻量化地理参考 DOM 导出
└── step5_export_summary.py   # 统计汇总 → Summary.json / Summary.md
export_cass_gcd.py            # DEM → 南方 CASS 高程点 .dat
```

### 3.1 nDSM 一致性自动质检

DEM 好不好，不能只靠"看起来平滑"。脚本自动计算归一化表面模型：

$$\mathrm{nDSM} = \mathrm{DSM} - \mathrm{DEM}$$

（DSM 先以平均重采样对齐到 0.5 m DEM 格网），并以分位数和区间占比给出量化判据：

| 核验指标 | 统计值 | 判读 |
| :--- | :---: | :--- |
| nDSM 范围 / 均值 | -7.24 ~ 53.64 m / 5.52 m | 最大值对应高层建筑顶部，无离谱粗差 |
| 分位数 P1 / P50 / P99 | -0.05 / 0.94 / 42.27 m | 地面贴合良好，高层主体完整保留 |
| 地面贴合区（偏差绝对值 ≤ 0.5 m） | **46.34%** | 裸地区域 DEM 与 DSM 高度一致 |
| 地物高度 > 2 m / > 10 m | 45.18% / 23.36% | 建筑、行道树与构筑物有效分离 |
| 异常负偏差（nDSM < -2 m） | **0.001%** | 无大面积塌陷或"穿洞" |
| **自动判定** | **PASS** | — |

判定规则直接写在代码里，避免主观判断：

```python
sanity_passed = (
    pct_below_neg2 < 0.5        # 异常负偏差占比 < 0.5%：DEM 未"高过"地表
    and dem_max < 42.0          # DEM 最高点低于屋顶量级：无残留屋顶
    and ndsm_p99 > 20.0         # nDSM P99 > 20 m：高层建筑被完整剥离
)
```

### 3.2 OSGB 模型交付前置检查

三维测图软件对 OSGB 目录结构和**中文路径**非常敏感，问题往往到加载时才暴露。脚本在交付前自动检查：`metadata.xml` 是否存在及空间参考是否正确、78 个瓦片目录的根节点 `.osgb` 是否齐全、是否存在 0 字节文件、全部路径是否为纯 ASCII。结果：**缺失根节点 0、空文件 0、非 ASCII 路径 0 → PASS**。

### 3.3 面向 CAD 的 DOM 轻量化

1.1 GB 的 BigTIFF DOM 无法直接在 CAD / 三维测图环境中流畅加载。脚本按 3× 平均重采样（0.028 → 0.084 m）生成长边 8,929 px（< 10,000 px 上限）的 JPEG，并同步写出 **`.jgw` 世界文件**（注意取左上角**像元中心**坐标）与 **`.prj` 投影定义**，最后用 Pillow 与 rasterio 双重回读校验尺寸与地理参考：

| 交付物 | 体积 | 压缩比 |
| :--- | :---: | :---: |
| 原始 DOM GeoTIFF（0.028 m） | 1,102.6 MB | — |
| 轻量化 DOM JPG + JGW + PRJ（0.084 m） | **23.56 MB** | **≈ 47 : 1** |

### 3.4 高程点抽稀：DEM → 南方 CASS `.dat`

1:500 地形图需要的是分布均匀、位置可靠的**高程注记点**，而不是 172 万个 DEM 格网值。`export_cass_gcd.py` 的核心逻辑：

```python
# 1) 有效值掩膜：排除 NaN / NoData / 非正值
valid = np.isfinite(dem) & (dem != NODATA) & (dem > 0)

# 2) 掩膜向内腐蚀 2 px（1 m），规避测区边缘的插值伪影
valid = binary_erosion(valid, structure=np.ones((3, 3)), iterations=2)

# 3) 20 m 规则格网抽稀（0.5 m 像元 → 40 px 步距）
step = round(20.0 / res)
rr, cc = np.meshgrid(np.arange(0, h, step), np.arange(0, w, step), indexing="ij")
keep = valid[rr, cc]

# 4) 取像元中心坐标，按 CASS 格式写出：点号,编码,东坐标X,北坐标Y,高程H（纯 ASCII + CRLF）
x, y = rasterio.transform.xy(transform, rr[keep], cc[keep], offset="center")
lines = [f"P{i:04d},,{e:.3f},{n:.3f},{z:.3f}\r\n" for i, (e, n, z) in enumerate(zip(x, y, dem[rr[keep], cc[keep]]), 1)]
```

几个容易踩坑的细节都被显式处理：**东坐标在前**（CASS 的 X 为 Easting，与测量坐标系 X 北向的习惯相反）、**像元中心而非左上角**、**纯 ASCII + CRLF** 换行（避免 CASS 展点时编码/换行解析失败）。最终将 172 万个有效 DEM 格网值压缩到 **1,028 个**规则高程点，数据量缩减三个数量级以上，可直接在南方 CASS 中"展高程点"使用。

## 4. 下游 1:500 DLG 数字线划图采集与成图闭环

上游的三类交付物在这里汇合：

- **OSGB 实景三维模型** → 在 EPS 三维测图系统中转换为倾斜模型，作为三维采集底图；
- **轻量化 DOM（JPG + JGW）** → 作为二维窗口的正射参考影像；
- **CASS 格式高程点（.dat）** → 用于高程注记与地形表达。

采集采用**二维影像窗口 + 三维模型窗口联动**：在三维窗口中直接贴合建筑转角量测房屋轮廓，要素自带高程；道路边线、水体、运动场等在正射影像上辅助判读。采集成果导出 DWG 后，在 CAD / 南方 CASS 环境中完成图层归类、注记与整饰，形成 1:500 数字线划图。

{{< figure src="/images/posts/uav-photogrammetry-4d-qaqc/06-dlg-overview.webp" alt="1:500 DLG 全景总图" caption="图 6　1:500 DLG 全景：房屋（品红）、道路边线（青）、运动场与水体分层表达，红色为 20 m 规则格网高程点" >}}

{{< figure src="/images/posts/uav-photogrammetry-4d-qaqc/07-dlg-detail.webp" alt="1:500 DLG 局部放大" caption="图 7　核心建筑群局部：房屋轮廓贴合三维模型转角量测，建筑名称注记与高程点分布均匀，道路弧段平滑连续" >}}

至此形成完整的成果包：**OSGB 实景三维 + DOM / DSM / DEM GeoTIFF + 300 DPI 专题图 + 高程点 .dat + 1:500 DLG（DWG）+ JSON/Markdown 质检报告**。

## 5. 局限与改进方向

一个诚实的工程复盘比漂亮的数字更重要：

1. **缺少外符合精度**：本项目依赖 RTK POS 直接地理参考，未布设像控点与独立检查点。AT 的毫米级位置不确定度只能说明**内部一致性**，POS 的系统性高程偏移无法被空三自身发现。下一步应按规范均匀布设 RTK 像控点 / 检查点，给出平面与高程中误差。
2. **DLG 精度检定待补**：应选取房角点、井盖、电杆、路灯等明显地物点进行 RTK 实测比对，按大比例尺成图规范统计平面与高程中误差，才能正式声明满足 1:500 限差。
3. **地面可见率低**：地面点仅占 28.36%，建筑与林下区域的 DEM 依赖内插，精度低于开阔裸地；可引入 Cloth 参数分区自适应或语义分割辅助的地面提取。
4. **跨架次差异**：两个架次拍摄于不同日期、航高与云台角不同，光照差异增加了匹配难度，未来可统一时段飞行或增加交叉航线。

## 6. 技术栈

| 环节 | 工具 |
| :--- | :--- |
| 外业采集 | DJI Phantom 4 RTK（正射 + 倾斜双架次） |
| 空三与实景三维 | Bentley ContextCapture（AT、OSGB、DOM/DSM、LAS） |
| 自动化后处理 | Python 3.12 · rasterio · laspy · CSF · NumPy · SciPy · pyproj · Matplotlib · Pillow |
| 三维测图与成图 | EPS 三维测图系统 · CAD / 南方 CASS |
| 坐标基准 | CGCS2000 / 3° Gauss-Kruger CM 117°E（EPSG:4548） |
