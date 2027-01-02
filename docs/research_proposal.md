# M2S-Compress: 多变量相关性感知与流式自适应编码选择研究方案

> **目标定位**：面向边缘-云端（Edge-to-Cloud）与时序数据库（TSDB）场景的轻量级、纯 CPU、严格 IEEE-754 无损浮点数时序压缩框架。  
> **适配刊会**：VLDB / SIGMOD / ICDE（数据库存储与系统视角）、TKDE / TPDS / IEEE IoT-J（边缘流式协同与在线调度视角）。

---

## 1. 研究动机与现有痛点（Gap Analysis）

近年数据库顶会涌现出一系列极具代表性的无损浮点数压缩算法：
- **XOR 流式编码家族**：Gorilla (VLDB'15)、Chimp / Chimp128 (VLDB'22)、Elf / Elf+ (VLDB'23) —— 依赖相邻浮点数的按位异或（XOR）前导/尾随零长度。
- **十进制/整数映射家族**：ALP / ALP-RD (SIGMOD'24)、Camel (SIGMOD'25) —— 将带有有限小数位的 IEEE-754 浮点数无损映射为定标整数（Pseudo-Decimals）或拆分为整数/小数段后做 Frame-of-Reference (FOR) 位打包。
- **通用字节流/列式编码**：Zstd、LZ4 及其配合 **Byte-Shuffle（字节转置）** 的变体。

然而，在真实边缘网关、工业 SCADA、电网变电站与气象站场景中，现有工作存在两个结构性短板：

1. **单变量编码盲区（Univariate Blindness）**：
   同一边缘采集节点通常同步采集数十至上百路强相关测点（例如变压器油温与各相负荷、室内多房间温湿度、气象站气压/温度/露点/饱和水汽压等）。现有明星算法均按单列独立编码，同一物理过程引发的趋势变化在 $M$ 个通道上被重复编码 $M$ 次，造成显著的跨通道信息冗余。
2. **单一编码器的分布敏感性与端边资源脱节（Regime & Resource Mismatch）**：
   - **数据形态差异**：短小数位工业读数上 ALP/Camel 极具优势；高精度平滑物理量上 Chimp128/Elf 表现突出；高频振动/高噪/多模态离散跳变数据上，ALP 与 XOR 编码均容易退化，反而 Byte-Shuffle + Zstd/LZ4 更具优势。
   - **系统目标错配**：边缘端不仅关心压缩率（CR），更关心**端到端传输延迟** $T_{\text{e2e}} = T_{\text{enc}} + S_{\text{comp}} / B_{\text{net}}$。在窄带 NB-IoT ($1\,\text{Mbps}$) 下应优先压榨压缩率，而在局域网/Wi-Fi ($100\,\text{Mbps}$) 下过慢的高压缩比编码器会成为 CPU 瓶颈。

---

## 2. 核心方法设计（M2S-Compress 架构）

M2S-Compress 以微批次 **Chunk**（如 $N=1024$ 行 $\times M$ 通道）为基本调度与压缩单元，由两个正交、轻量、纯 CPU 模块组成：

```text
Incoming Multivariate Chunk X (N x M float64)
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│ Module 1: Lightweight Online Correlation Graph & Transform  │
│  1. Strided sketch (S=64 rows) -> O(S·M²) fast correlation  │
│  2. Max Spanning Forest (|r| >= τ, max depth <= 2)          │
│  3. Exact Reversible Residual Coding:                       │
│     • Strategy A: Exact Scaled-Integer Affine Residual      │
│     • Strategy B: Monotonic-Int64 Modular Residual (IEEE754)│
│  4. Hysteresis Drift Guard -> Auto Fallback to Univariate   │
└─────────────────────────────────────────────────────────────┘
        │  Per-channel Anchor Stream / Residual Stream
        ▼
┌─────────────────────────────────────────────────────────────┐
│ Module 2: Distribution + Network Dual-Aware Codec Router    │
│  1. O(S) Micro-features: decimal_fit, repeat_rate,          │
│     xor_lz, diff_bitwidth, byte_entropy                     │
│  2. Candidate Pool: {ALP, Chimp128, Patas, Elf, Gorilla,    │
│     Zstd, LZ4, Shuffle+LZ4, Shuffle+Zstd} + Constant/RLE    │
│  3. Decoupled Dual-Predictor (s_a(x), t_a(x)) + ColumnCache │
│     + Chunk-Level Dual-Cost MV Bypass Gate (E2E mode)       │
└─────────────────────────────────────────────────────────────┘
        │
        ▼
Self-Describing Lossless Bitstream (Chunk Header + Channel Payloads)
```

---

### 2.1 模块一：轻量在线多变量参考编码与严格无损残差变换

#### (1) 在线通道相关性分组（Streaming Anchor Forest）
- **低开销草图估计**：对每个 Chunk $X \in \mathbb{R}^{N \times M}$，仅均匀抽样 $S \ll N$ 个点（例如 $S=64$）计算列间 Pearson 相关系数矩阵 $R \in [-1, 1]^{M \times M}$，避免全量扫描。
- **有界深度最大生成森林（Bounded-Depth MSF）**：
  - 仅保留 $|r_{ij}| \ge \tau_{\text{corr}}$（默认 $\tau_{\text{corr}}=0.75$）的边。
  - 在每个连通分量中选取加权度最高（或预测总残差方差最小）的通道作为**主通道（Anchor）**，其余作为**从通道（Dependent）**，强制树深度 $\le 1$（星型分组）或 $\le 2$。
  - **系统优势**：限制树深度 $\le 1$ 使解码端在恢复主通道后，所有从通道可**完全并行解码**，同时配合 `M2S\x04` $O(1)$ 列偏移目录支持时序数据库的**选择性单列解码**（每块最多解码 $D+1$ 个列 payload，当 $D=1$ 时严格 $\le 2$ 个列 payload；注意这是解码列数上界而非无条件物理字节 $\le 2\times$ 保证）。

#### (2) 关键难点攻克：IEEE-754 严格按位无损的跨通道残差编码
直接在浮点数域计算 $r_t = y_t - (\hat{\alpha} x_t + \hat{\beta})$ 并不能保证按位无损，因为 IEEE-754 浮点加减存在舍入误差，往往出现 $\text{fl}(\text{fl}(\hat{\alpha} x_t + \hat{\beta}) + r_t) \ne y_t$。为此，M2S-Compress 提出双路径**严格双射（Bijective）无损残差变换**：

1. **路径 A：定标整数域仿射残差（Scaled-Integer Affine Residual，适配 ALP/Camel 类工业十进制数据）**
   - 若主通道 $x$ 与从通道 $y$ 均能以十进制缩放因子 $10^{e_x}, 10^{e_y}$ 无损表示为 64 位整数 $X_t, Y_t$（异常值按 ALP 方式记录少量索引-原值表），则将最小二乘斜率量化为定点数 $\hat{\alpha} \approx p / 2^q$（如 $q=12$），截距取整 $\hat{\beta} \in \mathbb{Z}$：
     $$R_t = Y_t - \left\lfloor \frac{p \cdot X_t}{2^q} \right\rfloor - \hat{\beta}$$
   - 解码端执行完全相同的整数移位加减 $Y_t = R_t + \lfloor (p \cdot X_t) / 2^q \rfloor + \hat{\beta}$，仿射残差的还原在整数域内完成。十进制定标和逆定标使用 IEEE-754 浮点运算，按位恢复依赖一致的浮点语义与异常值补丁。

2. **路径 B：保序整数模减残差（Order-Preserving Bitwise Modular Residual，通用 IEEE-754 任意浮点兜底）**
   - 定义 IEEE-754 64 位双精度浮点到有序 64 位无符号整数的双射映射 $\phi: \{0,1\}^{64} \to \{0,1\}^{64}$：
     $$\phi(b) = \begin{cases} b \oplus \text{0x8000\_0000\_0000\_0000}, & \text{if sign bit of } b = 0 \\ \sim b, & \text{if sign bit of } b = 1 \end{cases}$$
   - $\phi$ 对所有有限浮点数严格单调保序，且逆映射 $\phi^{-1}$ 仅需 2 条位指令（可精确还原 `-0.0`、次正规数、Inf、NaN 的原始比特）。
   - 用量化后的线性预测器计算浮点预测值 $\hat{y}_t = \text{fl}(\hat{\alpha} x_t + \hat{\beta})$（要求预测器参数 $\hat{\alpha}, \hat{\beta}$ 按原始 IEEE-754 位模式写入 Chunk Header，确保编解码端计算同一 $\hat{y}_t$），再在模 $2^{64}$ 整数环上计算残差：
     $$R_t = (\phi(\text{bits}(y_t)) - \phi(\text{bits}(\hat{y}_t))) \bmod 2^{64}$$
   - 解码只需 $\text{bits}(y_t) = \phi^{-1}((\phi(\text{bits}(\hat{y}_t)) + R_t) \bmod 2^{64})$（编译期强制 `-fno-fast-math -ffp-contract=off` 保证严格 IEEE-754 顺序乘加一致）。针对高精度物理场，残差后端支持 **5 种无损打包模式（Modes 0–4：`FOR`、`128-MiniBlock-FOR`、`Delta+MiniBlock-FOR`、`Byte-Shuffle+Zstd`、`2D Spatio-Temporal Delta+Byte-Shuffle+Zstd`）**。真实 Argonne National Lab `SDRBench` 原生 `float64` 的 Path B 激活率和编解码校验结果见 README。

#### (3) 工况漂移检测与自动退化机制（Drift-Aware Hysteresis Fallback）
边缘设备常发生传感器故障、切换运行工况或突发阶跃导致通道失相关。M2S-Compress 在 Chunk 级执行两层门控：
- **第一层（相关性门控）**：抽样 $|r_{p,c}| < \tau_{\text{corr}}$ 时直接跳过该候选的残差计算。相关性门控和抽样仍有计算开销。
- **第二层（残差增益滞回门控）**：仅在抽样残差的预计净节省字节显著高于单通道草图基线（带滞回阈值 $\delta$ 并计入预测器元数据开销）时才启用跨通道模式；否则自动回退为单通道（负收益边按原生 v4 同封装 Oracle 统计，见发布结果）。

---

### 2.2 模块二：数据分布 + 网络状态双感知的流式编码路由

#### (1) 微批次超轻量特征提取（$O(S)$ Sketch Features）
在 $S=64$ 的草图上提取 6 维低开销统计特征 $\mathbf{f}_k \in \mathbb{R}^6$：
1. `decimal_fit_rate`：可被 $10^e (e \in [0, 15])$ 无损还原的样本比例（识别 ALP/Camel 黄金区间）。
2. `est_decimal_exp`：最优十进制小数位数 $e^*$（归一化至 $[0,1]$）。
3. `repeat_rate`：相邻相等比例 $\frac{1}{S-1}\sum \mathbb{I}(x_t = x_{t-1})$（识别 Gorilla/Chimp/RLE 优势区间）。
4. `xor_leading_zeros`：相邻样本 XOR 平均前导零占比（识别平滑浮点序列，指向 Chimp128/Elf）。
5. `diff_bitwidth`：一阶保序差分有效位宽占比（衡量局部波动剧烈度与阶跃噪声）。
6. `byte_entropy`：字节转置后的低熵/重复模式估计（识别 Byte-Shuffle + LZ4/Zstd 优势区间）。

#### (2) 端边协同优化目标（End-to-End Cost Function）
给定当前实时观测（或配置）的上行网络有效带宽 $B$（Bytes/s），每个候选编码器 $a \in \mathcal{A}$ 在当前 Chunk 上的端到端综合代价定义为：
$$\mathcal{L}(a \mid \mathbf{f}_k, B) = T_{\text{enc}}(a) + \frac{S_{\text{comp}}(a)}{B}$$
等价于最小化**每原始字节的端到端延迟**（单位：$\mu\text{s/KB}$）。
- 当 $B$ 很小（如 NB-IoT $1\,\text{Mbps} \approx 0.125\,\text{MB/s}$），$\frac{S_{\text{comp}}}{B}$ 占绝对主导，路由器自动偏好高压缩率算法（如 MV-Residual + ALP / Shuffle+Zstd）。
- 当 $B$ 很大（如局域网 $100\,\text{Mbps} \approx 12.5\,\text{MB/s}$），编码 CPU 耗时 $T_{\text{enc}}$ 权重上升，路由器自动切换至高吞吐算法（如 MV-Residual + ALP / Chimp128 / Shuffle+LZ4）。

#### (3) 解耦双预测器 + 列级缓存 + 块级 MV Bypass 门控
- **解耦大小/时延线性预测器（Decoupled Dual-Predictor）**：为每个候选编码器 $a$ 共享 $8\times 8$ 逆协方差阵并分别在线拟合压缩率预测器 $\hat{s}_a(\mathbf{x})$ 与编码时延预测器 $\hat{t}_a(\mathbf{x})$（按 Chunk 粒度遗忘 $\gamma = 0.99$，配合 `ColumnCache` 减少原生 C++ 路由开销）；带宽跳变时无需遗忘历史压缩率，直接按 $\hat{s}_a(\mathbf{x}) + (B/8)\cdot\hat{t}_a(\mathbf{x})$ 实时重定价（无带宽饱和项）。
- **块级双代价 `MV Bypass` 门控（E2E 模式）**：在线跟踪包含建图与残差自开销的 `MV-Active` 与 `MV-Bypass` 两种块级真实成本，高带宽宽表场景自动跳过相关性建图与残差编码，带宽回落或分布漂移时自动恢复 MV 编码。

---

## 3. 实验设计与消融验证规划（面向顶会审稿标准）

### 3.1 测试数据集覆盖矩阵
| 数据集 | 领域 | 通道数 $M$ | 典型数据形态与挑战 |
| :--- | :--- | :---: | :--- |
| **ETTh1 / ETTm1** | 工业电力变压器 | 7 | 负载与油温强相关、2~3 位小数、周期 + 趋势 |
| **AppliancesEnergy** | 智能家居 IoT 传感网 | 28 | 多房间温湿度极强跨通道相关、混合整型功率脉冲 |
| **AirQualityUCI** | 化学气体多传感器阵列 | 13 | 传感器漂移、缺失填充值（-200 阶跃）、混合精度 |
| **BeijingAirQuality** | 城市大气监测站 | 11 | 污染物突峰、气象平滑序列与风向跳变共存 |
| **JenaClimate** | 气象物理观测站 | 14 | 物理方程耦合（温度/露点/水汽压）+ 高噪风向通道 |
| **SyntheticDrift** | 合成工况漂移基准 | 16 | 明确划分 4 个阶段：强相关平滑 $\to$ 相关性断裂/阶跃 $\to$ 高噪白噪声 $\to$ 周期回归，用于量化漂移退化与路由响应 |

### 3.2 对比基线（Baselines）
- **专用浮点流式压缩（原生 C/C++ 上游实现）**：Gorilla、Chimp、Chimp128、Patas（DuckDB/ALP 官方内核）、Elf（VLDB'23 1:1 C++17 移植）、ALP（cwida/ALP 官方完整实现）、FPZIP（LLNL 官方实现）。
- **通用压缩及其列式增强**：LZ4、Zstd、Byte-Shuffle + LZ4、Byte-Shuffle + Zstd、Delta + Byte-Shuffle + Zstd。
- **路由与跨列对照基线（显式标注复现口径）**：`OfflineTree-Balanced-GroupLODO`（家族留出离线决策树）、`OfflineTree-Standard-LODO`（数据集留出离线决策树）、`Sample-and-Select`（草图试编码）、`AdaEdge-inspired UCB`、`Static-CrossColumn-ALP`（静态首块冻结跨列编码）。
- **M2S-Compress 变体（消融对照）**：
  - `M2S-Uni-Router`：关闭多变量参考编码，仅开启分布+网络自适应路由。
  - `M2S-MV-Fixed(ALP / ShuffleZstd)`：开启多变量残差编码，但后端固定单一编码器。
  - `M2S-MV-NoFallback`：关闭漂移退化门控，验证工况漂移时的性能保护作用。
  - `M2S-Full (CR-opt / E2E-opt)`：完整多变量相关性感知 + 自适应路由（分别在 1 / 10 / 100 Mbps 网络配置下评测）。

### 3.3 核心评测指标
1. **压缩率（Compression Ratio, CR）** = $\text{Raw Size} / \text{Compressed Size}$ 及 **每值比特数（Bits Per Value, bpv）**。
2. **吞吐量（Throughput）**：编码吞吐（MB/s）与解码吞吐（MB/s）。
3. **端到端时延（End-to-End Latency）**：不同上行带宽（1 / 10 / 100 Mbps）下的总耗时对比。
4. **按位无损严格校验**：所有数据集、所有算法均通过 `np.array_equal(raw.view(np.uint64), decoded.view(np.uint64))` 严格校验。
5. **消融与开销拆解**：特征提取、相关性建图、残差变换、编码路由各阶段耗时占比。

---

## 4. 顶会/顶刊差异化投稿策略

- **投 VLDB / SIGMOD / ICDE（数据库系统向）**：
  - 强调与列存/TSDB（如 Apache IoTDB、DuckDB、Parquet）的 Chunk/RowGroup 布局融合；
  - 重点突出 **Bounded-Depth Anchor Forest** 带来的**有界单列解码列数（$\le D+1$，配合 `M2S\x04` $O(1)$ 列偏移目录支持整列选择性扫描与 `Q1–Q7` 算子级评测）**、**1–16 核无 GIL 并发扩展**以及在 **18 个多变量基准 + 36 个单变量 Chimp/Elf/ALP 集合 + 4 个真实 `SDRBench` 双精度数据集** 上的全量压测。
- **投 IEEE IoT-J / TPDS / TKDE（边缘计算与数据挖掘向）**：
  - 强调真实边缘异构硬件（如 Raspberry Pi / ARM Cortex-A / Jetson CPU）上的能耗（Joules/MB）与实时带宽波动（4G/5G/LoRa trace）下的在线 Bandit 路由收敛性证明（Regret Bound）。


## 发布结果

<!-- wave3-results:start -->

18 个未截断数据集（760.21 MB）的主基准采用 1 次预热和 5 次随机顺序计时。
所有主基准轮次均按 IEEE-754 uint64 比较。静态 1、10、100 Mbps 的 E2E 使用每轮编码耗时与该轮发送耗时之和的中位数。
M2S-CR achieved **4.4523× Macro CR**, **4.4542× Pooled CR**, **17.1087 mean bpv**, **253.49 MB/s equal-weight encode**, **261.12 MB/s pooled encode**, **2236.66 MB/s equal-weight decode** and **1577.79 MB/s pooled decode**. Native routing took **0.190 μs/routed-column** across univariate codec routes, excluding MV and Constant/RLE frames. Traffic encoded at **193.86 MB/s** with graph construction at **37.29%** of median encode time.
The [Sprint diagnostic](../results/sprint_batch_2.md) found 900 negative-gain MV edges out of 25,768 (3.49%) against the native v4 oracle, wasting 316,338 bytes.
15 种文件格式涵盖 Parquet、Blosc2、FPZIP-2D、整文件压缩以及 M2S/单变量列式布局。
五个真实数据集的每集 20 个固定随机 Q5 谓词覆盖九种原生布局，并核验冷读前文件页驻留为零。带宽交叉点基于串行 I/O 和 CPU 模型。
同输入消融覆盖 Top-8/16/32/Full、森林复用、原生路由和 24,576 行 Electricity 上不同块长的 warm-start。ElectricityLD 的森林复用命中率为 84/137（61.31%）。
M2S 与 Parquet 的粒度比较覆盖 1,024、2,048、4,096、16,384、65,536 行。Parquet 查询预载元数据并由 Arrow C++ 执行计算。[粒度实验](../results/granularity_tradeoff_report.md)
ElectricityLD M2S-CR bytes at 1,024 / 2,048 / 4,096 / 16,384 / 65,536 rows are 95,266,578 / 80,005,740 / 70,590,899 / 64,534,124 / 59,521,066.
Full Traffic (17,544 × 862) measured 306.29× single-column scan speedup over decoding its stream and 13.48 MiB peak traced Python allocations. [Query and memory report](../results/query_memory_report.md)
The mean univariate M2S-CR gap to the same-framing fixed oracle was 2.215 bpv in Suite 1 and 2.939 bpv in Suite 2.
复现步骤包括第三方依赖获取、主数据及 SDRBench 获取、22 个规范化数组的哈希校验。详见 [环境清单](../configs/environment_manifest.json) 和 [数据集清单](../configs/dataset_manifest.json)。
M2S-CR 的原生路由耗时为 0.190 μs/实际路由列，汇总编码吞吐为 261.12 MB/s。
统一 N=1024 时，Electricity 的 1T→16T 编码压缩率变化为 -0.204%。
Q1–Q7 的无界对照使用 max_depth=0。SCAN、Point、Slice 与 Decode 进行按位校验，SUM 和 FilterSUM 使用 allclose(atol=1e-9, rtol=1e-11, equal_nan=True)。TSC ticks 来自校准后的 __rdtsc()。M2S v5 的 Zone-Map 支持整块裁剪，v4 的过滤聚合可在计算谓词后跳过目标列。完整数据及复现入口见 [README](../README.md)。

<!-- wave3-results:end -->
