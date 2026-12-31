> **Archived Verbatim Review** — Model: `gpt-6.3-astra` | Reasoning: `high` | Sandbox: `read-only` | Thread: `01a2cd06-e40e-77c1-b3af-773214271868` | Target Commit: `f2b1f19`

# M2S-Compress 第四轮终审报告

**评审视角　VLDB / SIGMOD / ICDE Senior Systems Reviewer**

| 项目 | Round 4 终审结论 |
|---|---|
| 审阅版本 | `f2b1f19bdf09956011839198a0a4a8b3a4fa3941` |
| 审阅范围 | `e926211..f2b1f19`，3 个提交，66 个文件 |
| 五维评分 | **3 / 4 / 4 / 4 / 3** |
| Total | **18/25** |
| Overall Decision | **Borderline，较 Round 3 更接近 Weak Accept** |
| Confidence | **High，4/5** |
| 正式撰写论文 | **GO** |
| 当前版本直接投稿 | **NO-GO** |
| 是否跨过 Weak Accept | **尚未跨过** |

本轮工作确实解决了多个实质性的三审问题。主基准扩大到了完整的 760.21 MB，配对 E2E、同封装 Oracle、Q5 祖先计数、Top-K 消融及真实输入文件查询均获得了可信的独立验证。

但本轮独立补测也发现了三个直接影响接收判断的新事实。

1. **Parquet-Zstd 的压缩竞争力被固定 1,024 行 Row Group 明显低估。** 我在全部 18 个数据集上重新编码，仅改变 Row Group 大小，保留字典、Zstd level 3 和统计信息。65,536 行时 Parquet 达到 **4.8590× Macro CR、4.4656× Pooled CR**，均超过默认 M2S-CR。
2. **Forest-Reuse 消融遗漏了唯一实际发生复用的主基准数据集。** 五集消融确实是零命中，但 ElectricityLD 在主基准中有 **44/137** 次复用。我已独立复现。
3. **公平索引下的查询结果支持容量与延迟权衡，但仍无法支持普遍查询领先。** 100 个随机 Q5 谓词中，Star-ZM 热缓存对 ALP-ZM 为 **0/100 胜**，冷缓存为 **40/100 胜**。90 个全扫描带宽模型工作点中，普通 Star 和 Star-ZM 各仅获得一次全局第一。

上述结果并未推翻论文核心机制，但要求进一步收紧贡献定位和实验方法。

---

# 一、审计范围与独立验证

## 1.1 Git 与源码审计

已核对 Round 3 原始评审报告、三次提交记录和指定范围的源码、脚本、配置、报告与 CSV。

| Commit | 主要内容 |
|---|---|
| `14e5141` | FPZIP-2D、Q5 计数、原生消融开关、完整数据配置 |
| `795d8e6` | 文件格式、存储查询、因果消融、数据下载与验证 |
| `f2b1f19` | 全量结果、文档、图表与 Round 3 报告 |

净变更为 21,744 行新增、6,700 行删除。

审计开始及结束时 Git 工作区均保持干净。未修改、创建或删除任何仓库文件。补充实验使用已有原生 `.so`、内存缓冲区及匿名内存文件描述符完成。

## 1.2 实际运行结果

| 核验项目 | 实际结果 | 判定 |
|---|---|---|
| `conda run -n compress` | 只读沙箱禁止 Conda 创建启动临时文件 | 环境受限 |
| `compress` 环境 Python | 直接使用该环境的 Python 3.12.16，设置 `PYTHONPATH=src` | PASS |
| `pytest -q` | 520 passed，16 个 `tmp_path` setup errors | PARTIAL |
| 排除上述临时文件测试 | **520 passed，16 deselected** | PASS |
| `verify_datasets.py --verify` | **22/22 PASS** | PASS |
| `verify_readme_numbers.py` | **24 份 CSV、两份文档及 fig1–fig11 PASS** | PASS |
| SDRBench `--verify-only` | 4/4 NPZ 哈希通过 | PASS |
| 第三方源码 | ALP、FPZIP、Elf、Chimp 的 HEAD 全部匹配 | PASS |
| M2S-CR 全量重编码 | 18/18 字节数与发布结果完全一致，解码按位一致 | PASS |
| FPZIP-2D 全量重编码 | 18/18 字节数完全一致，解码按位一致 | PASS |
| Native Q5 补测 | 五数据集、五种原生布局、v4/v5 文件与内存路径计数一致 | PASS |
| Electricity 固定输入并行补测 | 四种块长、1T/16T、两种启动模式的 CR 全部复现 | PASS |
| 同封装负收益 Oracle | 25,768 条实际 MV 边全部重新核算 | PASS |
| Clean-room 重新下载、编译、冷盘复跑 | 受只读与网络环境限制，未执行 | 未验证 |

16 个 pytest errors 均发生在临时目录创建阶段，没有观察到断言失败。文件路径的关键逻辑另以匿名内存文件进行验证，但不能把本轮结果写成 `536 passed`。

以下明确区分仓库发布结果、独立 CSV 重算与本轮额外实测。

---

# 二、Round 3 遗留问题闭环评分卡

## 2.1 P0 总体验收

| 验收项目 | Round 4 | 核验结论 |
|---|---|---|
| P0-1 等价 Zone-Map | **PASS** | 五种原生布局使用统一的 8 B/列/块索引 |
| P0-1 无索引与有索引双层对照 | **PASS** | 核心 Q1/Q3/Q5 包含两层布局 |
| P0-1 随机 Q5 | **PARTIAL** | 100 个可复现随机谓词，缺少 Zstd-ZM 和随机无索引对照 |
| P0-1 Q5 祖先解码计数 | **PASS** | 数学关系及内存、文件路径均验证 |
| P0-1 原始 trial 与随机化 | **PASS** | 7,920 条记录，含预热 |
| P0-1 全局带宽最优与 Pareto | **PASS** | 1,170 个模型点、780 个两两比较、390 个 Pareto 标记 |
| P0-1 真实受限带宽设备 | **FAIL** | 仍无设备级交叉点验证 |
| P0-2 Top-K | **PASS** | 同输入、同引擎、固定重建策略 |
| P0-2 Forest-Reuse | **PARTIAL** | 开关正确，但遗漏实际命中复用的 ElectricityLD |
| P0-2 固定输入 Warm-Start | **PASS** | CR 因果关系成立，负结果完整保留 |
| P0-2 原生路由消融 | **PASS** | 三种策略同引擎，五次正式重复 |
| P0-3 数据准备覆盖 | **PASS** | 18 个主基准及 4 个 SDRBench 均有准备路径 |
| P0-3 本地输入等价性 | **PASS** | 22/22 规范化数组哈希一致 |
| P0-3 环境与版本锁定 | **PARTIAL** | 环境基本匹配，项目 commit 仍为旧版本 |
| P0-3 自动验证器 | **PARTIAL** | 覆盖显著增强，仍有范围与语义盲区 |
| P0-3 独立干净环境复现 | **FAIL** | 没有可审计的独立重建记录 |
| 18 集 Full-Scale 主基准 | **PASS** | 760,210,408 B，全部重新编码成功 |
| 15-Format 文件格式完整性 | **PASS** | 270 个数据集与格式组合 |
| 15-Format 强基线公平性 | **PARTIAL** | Parquet 粒度敏感性足以改变结论 |

**综合裁决为 P0-1 基本闭环，P0-2 基本闭环，P0-3 部分闭环。**

## 2.2 Round 3 三项 minor caveats

| 三审遗留项 | Round 4 验收 | 证据 |
|---|---|---|
| 同封装负收益边 Oracle | **PASS** | 900/25,768，316,338 B |
| 静态 E2E 的逐 trial 配对 | **PASS** | 三种带宽全部独立重算一致 |
| Fig. 7(a) 同封装 bpv | **PASS，附带一项残留问题** | 绘图已使用 `same_framing_bpv`，旧 gap 字段仍混用口径 |

---

# 三、Full-Scale 主基准独立定量核验

## 3.1 输入规模与统计完整性

配置中的 `max_rows_per_dataset` 和 `max_cells_per_dataset` 均已设为 `null`。

本轮主基准包含 17 个真实数据集和 1 个 SyntheticDrift 数据集。

| 项目 | 独立核验结果 |
|---|---:|
| 数据集 | 18 |
| 原始字节 | 760,210,408 B |
| binary64 数值 | 95,026,301 |
| 每个方法的 Chunk 总数 | 1,696 |
| 独立执行方法 | 26 |
| 每组正式 trial | 5 |
| 原始 trial | 2,340 |
| 独立方法与数据集组合 | 468 |
| 方法汇总标签 | 27 |

第 27 个标签 `M2S-Full-CR` 复用 M2S-CR 的原始测量，不能再统计一次独立实验。

我独立重算了全部 468 组的编码和解码中位数、压缩字节中位数、IQR、编码 P95，以及全部 27 个方法标签的 2,000 次 bootstrap CI、Macro/Pooled、bpv、吞吐和 W/T/L。均在浮点精度允许范围内一致。

## 3.2 主结果

| 方法 | Macro CR | Pooled CR | Pooled Encode MB/s | 等权 Decode MB/s |
|---|---:|---:|---:|---:|
| **M2S-CR** | **4.4460** | **4.4556** | 184.01 | 940.19 |
| M2S-Uni-Router | 4.0300 | 4.2031 | 209.61 | 1455.73 |
| OfflineTree-Standard-LODO | 4.3341 | 2.6115 | 127.70 | 972.19 |
| Sample-and-Select | 4.0409 | 3.7506 | 67.27 | 559.52 |
| Static-CrossColumn-ALP | 3.6035 | 2.1237 | 218.22 | 1146.48 |
| ALP | 3.2572 | 2.0055 | 185.36 | 2320.33 |
| Zstd | 3.0941 | 2.9801 | 256.00 | 742.58 |

M2S-CR 的其他关键指标如下。

- 总压缩字节为 **170,619,382 B**。
- Mean bpv 为 **17.105555**。
- 等权编码为 **183.3775 MB/s**。
- Pooled 编码为 **184.0074 MB/s**，95% bootstrap CI 为 **[167.90, 191.56] MB/s**。
- Pooled 解码为 **749.5048 MB/s**。
- 原生路由耗时为 **0.30317 μs/实际路由列**。
- Traffic 编码为 **149.22 MB/s**，建图时间占比为 **38.67%**。

这些数字可以作为正式论文主表数据。

## 3.3 最重要的跨列贡献证据

建议论文以同引擎 M2S-Uni 为第一对照。

| 指标 | M2S-CR 相对 M2S-Uni |
|---|---:|
| Macro CR 改善 | **+10.3226%** |
| Pooled CR 改善 | **+6.0078%** |
| 实际压缩字节减少 | **5.6673%** |
| 净节省 | **10,250,389 B** |
| 数据集胜/平/负 | **13/1/4** |
| Pooled 编码变化 | −12.2136% |
| Pooled 解码变化 | −22.4230% |

这是可成立的系统贡献。实际容量收益达到约 10.25 MB，同时付出了编码与解码开销。

但相较 Round 3 的 9.14% 净容量节省，完整数据下只有 5.67%。论文必须使用新数字。

### 收益集中度

| 数据集 | 相对 Uni 节省字节 |
|---|---:|
| Traffic | +4,565,529 |
| JenaClimate | +2,125,866 |
| UCIGasDrift | +1,638,271 |
| UCIHARInertial | +627,788 |
| Electricity | +624,489 |
| ElectricityLD | **−200,421** |

Traffic 贡献净节省的 **44.54%**。ElectricityLD 单独占原始输入的 **54.61%**，却出现容量退化。

我额外重算了去除部分数据集的结果。

| 输入集合 | M2S Pooled CR | Uni Pooled CR | 净容量节省 |
|---|---:|---:|---:|
| 全部 18 集 | 4.4556 | 4.2031 | 5.67% |
| 去除 Traffic | 4.2567 | 4.1014 | 3.65% |
| 去除 SyntheticDrift | 4.4694 | 4.2176 | 5.64% |
| 去除 ElectricityLD | 4.5792 | 4.0215 | 12.18% |
| 去除三张大型宽表 | 3.5464 | 3.1687 | 10.65% |

因此，跨列收益具有真实覆盖面，也高度依赖数据分布。不存在必须依赖合成数据才能得到正收益的问题。

## 3.4 静态 E2E 已正确修复

当前实现采用

\[
T_{d,m}(B)=\operatorname{median}_i\left(t_{d,m,i}+\frac{8S_{d,m,i}}{10^6B}\right).
\]

在 468 个组合中，66 组的压缩字节随 trial 发生变化。若继续使用旧的两个独立中位数相加方式，将分别在 1、10、100 Mbps 下改变 **47、45、40** 组结果。

当前 CSV 的配对统计全部正确。

| 带宽 | README 候选集合第一名 | 独立重算平均归一化 E2E |
|---|---|---:|
| 1 Mbps | M2S-E2E-1Mbps | 1.037590× |
| 10 Mbps | M2S-E2E-1Mbps | 1.038288× |
| 100 Mbps | M2S-E2E-100Mbps | 1.064313× |

需要披露归一化候选集合。README 与 Fig. 2 使用主基准加 Uni。若加入其余消融方法，三个第一名不变，但对应数值变为 1.041735、1.042683、1.068754。

另外，1 Mbps 下第一名与 M2S-CR 仅相差约 0.0092%。没有足够证据宣称显著最优。

---

# 四、新增 15-Format 基线的公平性审计

## 4.1 已发布结果核算

全部 270 行的压缩率、bpv、吞吐及 15 个方法汇总均已独立核算。

| 格式 | Macro CR | Pooled CR | Pooled Encode MB/s | Pooled Decode MB/s |
|---|---:|---:|---:|---:|
| **M2S-CR** | **4.4460** | **4.4556** | 195.99 | 710.48 |
| M2S-Star-ZM | 4.4231 | 4.4361 | 184.03 | 696.92 |
| ALP | 3.2572 | 2.0055 | 265.81 | 1171.08 |
| Zstd | 3.0941 | 2.9801 | 246.14 | 611.76 |
| Parquet-Zstd | 2.9732 | 2.7562 | 130.32 | 428.92 |
| Parquet-BSS-Zstd | 2.2356 | 1.5874 | 200.54 | 474.66 |
| Parquet-Snappy | 2.4825 | 2.4190 | 208.81 | 678.12 |
| FPZIP-2D | 1.3048 | 1.3600 | 124.46 | 84.04 |
| Blosc2-BitShuf-Zstd | 1.9198 | 1.3693 | 399.47 | 1514.61 |
| Blosc2-ByteShuf-LZ4 | 1.5081 | 1.3210 | 1223.29 | 2817.30 |
| WholeFile-Zstd-L3 | 3.0291 | 2.6583 | 252.60 | 993.04 |
| WholeFile-Zstd-L9 | 3.2747 | 3.3700 | 57.91 | 1011.17 |
| WholeFile-LZ4 | 1.9200 | 1.5775 | 544.04 | 1042.65 |
| WholeFile-LZMA | 3.9791 | 4.1848 | 3.53 | 130.59 |
| WholeFile-Brotli | 3.2143 | 3.0067 | 68.84 | 427.84 |

在已发布的配置下，逐数据集最小压缩字节的获胜次数为 M2S-CR 11 次、LZMA 6 次、ALP 1 次。没有并列。

正式计时包含 261 个三次重复组合与 9 个单次组合，共 792 次。README 与报告披露了慢速方法的大数据例外。由于没有发布文件格式逐 trial CSV，无法独立重构所有计时中位数。

文件格式实验中的 M2S-CR 195.99 MB/s 与主基准的 184.01 MB/s 来自两次独立运行。两者大小相同，计时不能混合选优。

## 4.2 Native FPZIP-2D — PASS

检查了 `fpzip_wrapper.hpp`、`codecs_c_api.cpp:125–139`、`native_bridge.py` 及 `eval_file_formats.py:36–56`。

| 维度 | 实际实现 | 判定 |
|---|---|---|
| 输入 | C-contiguous binary64 | 正确 |
| `nx` | 列数，连续变化维度 | 正确 |
| `ny` | 行数，时间维度 | 正确 |
| `nz`,`nf` | 1、1 | 正确 |
| 精度 | `FPZIP_TYPE_DOUBLE`, `prec=0` | 正确 |
| Predictor | `FPZIP_FP_INT` | 正确 |
| Chunk | 最多 1,024 行 | 正确 |
| 封装 | 每块 4 B 长度、模式标志、FPZIP header | 已计入 |
| Shape | 外部提供 | 需披露 |

我对 18 个数据集的全部 1,696 个块执行了 FPZIP-2D 编解码。总大小 **558,981,495 B** 完全复现，未发生 raw fallback。

进一步将每个块转置，令时间成为最快变化维度，保持相同块长。得到 557,039,482 B、Macro CR 1.3054×、Pooled CR 1.3647×。

维度顺序对该批数据影响很小。没有发现 FPZIP 因错误维度或有损精度设置受到实质性不公平待遇。

## 4.3 Parquet — 本轮最重要的新发现

文件格式实验配置为 `row_group_size=1024`，Zstd level 3，普通 Zstd 与 Snappy 启用字典，BSS 禁用字典，开启统计信息。

配置本身合法。问题在于只测试一个 Row Group 大小，无法支持普遍的工业列存压缩优势。

### 独立补测结果

我使用原始 18 集、相同 binary64 输入，并在所有配置上验证解码按位一致。Parquet 始终使用普通字典 Zstd level 3，统计信息开启。M2S 使用默认策略，仅改变 Chunk 大小。

| 行数 | M2S Macro CR | Parquet Macro CR | M2S Pooled CR | Parquet Pooled CR |
|---:|---:|---:|---:|---:|
| 1,024 | **4.4460** | 2.9732 | **4.4556** | 2.7562 |
| 2,048 | **4.6170** | 3.5429 | **4.9219** | 3.2985 |
| 4,096 | **4.5794** | 4.0235 | **4.8322** | 3.7499 |
| 16,384 | 3.9345 | **4.6430** | 2.6724 | **4.2950** |
| 65,536 | 3.7670 | **4.8590** | 2.6667 | **4.4656** |

这是本轮独立实验，尚未纳入仓库。

其中 Parquet 的总字节从 275,817,873 B 下降至 **170,236,947 B**，比默认 M2S 的 170,619,382 B 少 382,435 B。

相反，M2S 固定 2,048 行时达到 **154,453,319 B**，仍显著优于本轮补测中最好的 Parquet 配置。

尤其值得调查的是 ElectricityLD。

| Chunk / Row Group | M2S 字节 | Parquet 字节 |
|---:|---:|---:|
| 1,024 | 95,267,384 | 92,475,996 |
| 2,048 | 80,090,116 | 68,911,709 |
| 4,096 | 82,655,673 | 55,222,654 |
| 16,384 | 205,821,847 | 43,981,349 |
| 65,536 | 206,203,089 | 42,024,373 |

M2S 在大块长下出现了明显的容量退化。原因需要进一步从路由选择、状态更新频率和后端编码器粒度进行分解。

**这是投稿前必须解决的证据问题。**

它同时提供了一个更有价值的论文切入点。M2S 在细粒度访问约束下具有竞争力，而 Parquet 可以通过增大 Row Group 获得更好的容量表现。论文应同时报告压缩、查询和访问粒度，展示各自的有效工作区间。

## 4.4 Parquet 查询执行边界 — PARTIAL

`eval_storage_query_tradeoff.py:81–134,164–175` 中存在明确的执行差异。

- 存储查询实验的两种 Parquet 均禁用字典，普通 Parquet 文件格式实验启用字典。
- 查询实验没有显式指定和文件格式实验相同的 Zstd level。
- Parquet 经 `pa.PythonFile` 和 Python `pread` adapter 读取。
- 每次查询重新解析 Parquet metadata。
- Q5 对 Row Group 的遍历、mask 和逐值累加包含 Python 执行。
- 原生 M2S 的查询内核与聚合均在 C++ 中完成。

例如 Traffic 上两份名为 Parquet-Zstd 的实验结果，文件格式实验压缩字节为 64,893,826 B，冷查询布局对应 CR 约 1.896×。它们不能被当成同一种物理布局的容量与延迟点。

现有报告已经披露部分差异，值得认可。然而，若论文将 Parquet 作为主要系统竞争者，仍需补充 Arrow C++ 或成熟数据库向量化执行路径，并明确 metadata 是否预加载。

## 4.5 Blosc2 与 WholeFile — PASS，有范围限制

| 基线 | 已核验配置 |
|---|---|
| Blosc2-BitShuf-Zstd | typesize 8、BitShuffle、clevel 3、1T |
| Blosc2-ByteShuf-LZ4 | typesize 8、ByteShuffle、clevel 5、1T |
| WholeFile-Zstd | level 3 / 9 |
| WholeFile-LZ4 | `lz4.frame` 默认配置 |
| WholeFile-LZMA | preset 3 |
| WholeFile-Brotli | quality 5 |

它们均以 row-major binary64 整体输入，使用外部形状信息。

作为整矩阵压缩与吞吐参考，这组结果有效。但不能将其解释为每个库在所有布局和参数下的最佳能力。特别是 Blosc2 和 WholeFile 方法没有覆盖 column-major、转置布局及独立列分块调优。

---

# 五、P0-1 公平查询与存储对照

## 5.1 等价 Zone-Map 已经成立

五种原生格式均使用相同的 v5 列目录扩展和保守向外舍入的 binary32 Min/Max。

每个数据集与布局均满足

\[
S_{v5}-S_{v4}=8M\left\lceil R/1024\right\rceil.
\]

所有 25 个原生索引与无索引组合均已验证。

| 格式 | 相对自身 v4 的索引开销范围 |
|---|---:|
| ALP-ZM | 0.495–0.584% |
| Zstd-ZM | 0.216–0.417% |
| M2S-Uni-ZM | 0.496–0.586% |
| M2S-Star-ZM | 0.607–0.725% |
| M2S-MST-ZM | 0.624–0.754% |

README 的 0.61–0.73% 对 Star 正确，需要明确限定为 Star-ZM。

五种原生布局在 High-pruning 谓词上裁剪的块数完全一致。

| 数据集 | 裁剪块数 | 裁剪率 |
|---|---:|---:|
| JenaClimate | 262/411 | 63.75% |
| Weather | 33/52 | 63.46% |
| Electricity | 19/26 | 73.08% |
| Traffic | 11/18 | 61.11% |
| UCIHydraulic | 112/130 | 86.15% |

这已经足以确认 Zone-Map 是通用正交优化。没有证据表明它是 Star 独有的收益来源。

## 5.2 20 个随机 Q5 谓词是否真正无偏

**裁决为条件随机抽样成立，普遍无偏的说法不成立。**

`eval_storage_query_tradeoff.py:147–161` 的逻辑为

- 从每列第 80 至 95 百分位构造候选阈值。
- 仅保留实际行选择率位于 5%–20% 的阈值。
- 从存在合格阈值的列随机抽取 20 列。
- 合格列不足 20 时有放回抽样。
- 随机选择另一列作为目标列。

我独立重建了 seed 42 的随机状态及完整执行顺序。100 个谓词的过滤列、目标列与阈值全部匹配。

| 数据集 | 合格过滤列 | 实际不同过滤列 | 随机裁剪率中位数 | High-pruning |
|---|---:|---:|---:|---:|
| JenaClimate | 14 | 10 | 51.82% | 63.75% |
| Weather | 20 | 20 | 45.19% | 63.46% |
| Electricity | 321 | 20 | 15.38% | 73.08% |
| Traffic | 862 | 20 | **0.00%** | 61.11% |
| UCIHydraulic | 17 | 13 | 65.77% | 86.15% |

实际选择率范围为 5.4339%–19.9665%。

这里没有发现根据 M2S 查询速度挑选随机谓词的证据。但是，随机实验只覆盖了四种索引布局。

```python
RANDOM_FORMATS = (
    'ALP-ZM', 'M2S-Uni-ZM',
    'M2S-Star-ZM', 'M2S-MST-ZM'
)
```

Zstd-ZM 缺席，随机无索引、Parquet 和 Raw 也缺席。

我补测了 Zstd-ZM 在全部 100 个随机谓词上的原生内存查询，裁剪与匹配计数均与其他布局一致。该补测没有覆盖其冷缓存计时。

另一个需要改进的细节是谓词 RNG 与布局顺序 RNG 共用状态。改变 trial 数或前序数据集列表会改变后序数据集的随机谓词。建议为每个数据集固定单独的谓词清单和随机流。

## 5.3 随机 Q5 的真实竞争力

以下是冷缓存查询中，各数据集 20 个谓词对应 P50 延迟的中位数，单位为 ms。

| 数据集 | ALP-ZM | Uni-ZM | Star-ZM | MST-ZM |
|---|---:|---:|---:|---:|
| JenaClimate | 5.737 | **5.682** | 6.059 | 6.758 |
| Weather | 6.921 | 5.891 | 3.031 | **2.489** |
| Electricity | 10.945 | **10.775** | 12.935 | 20.109 |
| Traffic | 9.720 | **9.325** | 13.964 | 39.128 |
| UCIHydraulic | 8.754 | 8.435 | **3.497** | 4.026 |

逐谓词两两比较得到以下结果。

| Star-ZM 对照 | Hot 胜数 | Cold pread 胜数 |
|---|---:|---:|
| ALP-ZM | **0/100** | **40/100** |
| M2S-Uni-ZM | 1/100 | 39/100 |
| M2S-MST-ZM | 96/100 | 77/100 |
| 四种布局全局第一 | 0/100 | 21/100 |

冷缓存全局第一的分布为 Uni-ZM 33 次、ALP-ZM 29 次、Star-ZM 21 次、MST-ZM 17 次。

重要的是，Star-ZM 的 21 次第一中有 11 次来自 UCIHydraulic，Electricity 和 Traffic 两张宽表均为零次。

这是可信且有论文价值的工作负载差异。当前 Fig. 10(b) 使用 High-pruning 谓词，缺少随机分布，也没有展示 Zstd-ZM。建议将随机结果提到正文优先位置。

## 5.4 Q5 祖先计数修复 — PASS

关键实现位于 `query_ops.hpp:153–173,249–295`、`file_query_ops.hpp:175–186` 和 `native_bridge.py:431–448`。

定义

- \(Z\) 为 Zone-Map 提前裁剪的块数。
- \(E\) 为实际解码谓词后零匹配的块数。
- \(A\) 为这些零匹配块中目标已经作为祖先或谓词自身解码的块数。

则当前字段满足

\[
\text{post-filter target payload avoided}=E-A.
\]

对过滤列和目标列不同的普通 Q5，若把整块裁剪也计入，则总目标 payload 避免数为

\[
Z+E-A.
\]

实现使用共享解码器状态检查 `state[col] == 2`，同时显式处理 `predicate == target`。文件与内存路径调用相同的过滤逻辑。

我验证了全部已发布 Q5 trial 的计数恒等式，并用匿名内存文件对五个数据集、五种布局、v4/v5 重新执行了 High-pruning、同列及交换列查询。

| 数据集，v4 Star | Without target request | Already decoded | Actually avoided |
|---|---:|---:|---:|
| JenaClimate | 263 | 161 | **102** |
| Weather | 33 | 0 | 33 |
| Electricity | 19 | 0 | 19 |
| Traffic | 11 | 0 | 11 |
| UCIHydraulic | 112 | 7 | **105** |

三审最重要的计数错误已经修复。

仍需注意旧兼容属性 `chunks_skipped_target` 返回的是 `chunks_without_target_request`。论文和新分析代码应统一使用实际避免字段。

## 5.5 带宽模型、全局胜率与 Pareto

我独立复核了 `storage_query_trials.csv` 全部 7,920 行。

- 1,320 个测量单元，每个包含一次预热和五次正式测量。
- 6,600 条正式 trial。
- 3,570 条 Cold pread 记录，包括预热，初始驻留页数均为零。
- 800 行随机 Q5 汇总。
- 所有 P50/P95/P99、读取计数、执行顺序检查通过。
- 1,170 个带宽模型点全部通过。
- 780 个 crossover 比较中有 299 个正交叉点，数值和方向均通过。
- 390 个容量与延迟 Pareto 标记全部通过。

模型为

\[
T_f(B)=T_{\mathrm{decode},f}+\frac{R_f}{1000B},
\]

其中时间为 ms，带宽为 decimal MB/s，\(R_f\) 为 Q1 的 `pread_bytes`。

### 全局第一次数

| 格式 | 1T，45 个点 | 16T，45 个点 | 合计 |
|---|---:|---:|---:|
| ALP | 17 | 7 | 24 |
| ALP-ZM | 7 | 19 | 26 |
| M2S-Uni | 10 | 6 | 16 |
| M2S-Uni-ZM | 9 | 0 | 9 |
| M2S-MST | 1 | 5 | 6 |
| M2S-MST-ZM | 0 | 6 | 6 |
| M2S-Star | 0 | 1 | **1** |
| M2S-Star-ZM | 0 | 1 | **1** |
| Raw | 1 | 0 | 1 |

其中两次 Star 获胜分别发生在 Traffic 16T 500 MB/s 和 Weather 16T 500 MB/s。

Weather 的最优与次优预测为 3.771361 ms 和 3.774633 ms，差距仅 0.003272 ms。没有足够精度将这种差异解释为稳健领先。

相比之下，普通 Star 在实测的 30 个容量与延迟工作点中，有 **25/30** 位于非支配前沿。Star-ZM 为 **17/30**。

**Pareto 非支配性比全局最快次数更适合作为本论文的系统贡献。**

需要强调 Q1 全扫描不会检查 Zone-Map。在部分工作点 ALP-ZM 的模型结果优于 ALP，可能受到不同测量的 CPU 时间波动影响。不能据此推导索引会加速完整解码。

---

# 六、P0-2 同输入因果消融

## 6.1 Top-K — PASS

`fast_sketch.hpp` 已支持动态候选预算，`native_chunk_engine.hpp` 与 Python 配置正确传递 `top_k`。

Shortlist 实验统一使用 `reuse_forest=0`。因此它可以隔离候选精算预算的影响。

### Traffic 完整 17,544 行、862 列

| 预算 | CR | Encode MB/s | Graph ms | 相对 Full 编码加速 |
|---|---:|---:|---:|---:|
| Full | 5.9031 | 35.02 | 2991.43 | 1.00× |
| Top-32 | 5.9190 | 128.97 | 481.24 | 3.68× |
| Top-16 | 5.9371 | 150.14 | 335.11 | **4.29×** |
| Top-8 | 5.9420 | 166.56 | 254.00 | **4.76×** |

Electricity 的 Top-16 相对 Full 也将编码从 100.00 提升至 208.22 MB/s。

这部分是本轮最扎实的新因果证据。

但有三个限制。

1. Full 仍应用相关性阈值和收益门控，不代表全局最优森林。
2. Top-K 只限制昂贵的残差收益精算，完整相关性重建仍包含 \(O(SM^2)\) 列对遍历。
3. Traffic 的 Top-8 同时获得更高 CR 和吞吐，因此不能宣称 Top-16 为普遍最优。

此外，Traffic Top-16 消融的 5.9371× 与默认方法的 5.9163× 不同，原因是前者关闭了历史父列提示。论文应明确这一控制条件。

## 6.2 Forest-Reuse — PARTIAL

这是当前消融矩阵最明显的选择覆盖问题。

| 模式 | 实际行为 |
|---|---|
| `reuse_forest=0` | 强制重建，不传递历史父列 |
| `reuse_forest=2` | 保留历史父列提示，禁止整森林复用 |
| `reuse_forest=1` | 历史提示与自适应森林复用 |

开关实现合理。三组消融可以分别研究历史提示和森林复用，但要隔离森林复用，应比较模式 1 与模式 2。

已发布的五数据集 Forest-Reuse 结果为 **0/637** 命中。其中 JenaClimate、Weather、UCIHydraulic 的列数不足 32，根本不具备自适应复用资格。Electricity 与 Traffic 合计只有 44 个块，也没有命中。

然而，我检查全部主基准记录发现，M2S-CR 实际出现了 **44 次森林复用，全部来自 ElectricityLD**。

### 本轮独立补测 ElectricityLD

使用完整 140,256 行、370 列，固定 N=1024，一次预热、三次正式随机顺序测量，并逐次验证按位解码。

| 模式 | 压缩字节 | 复用块 | Graph ms | Encode MB/s |
|---|---:|---:|---:|---:|
| Force-Rebuild | 95,297,762 | 0 | 575.96 | 219.21 |
| Prev-Hint-Only | 95,271,421 | 0 | 592.04 | 215.36 |
| Forest-Reuse | **95,267,384** | **44** | **464.03** | **233.52** |

这组补测说明实际复用机制确实生效，命中率为 **32.12%**。相对 Prev-Hint-Only，图构建时间下降约 21.62%，编码吞吐提升约 8.43%，容量仅改善 4,037 B。

补测的计时属于本轮观察，需要正式五次重复确认。它已经足以证明现有五集零命中消融遗漏了最有信息量的工作负载。

建议将 ElectricityLD 加入正式因果矩阵，并报告所有 18 集的复用命中计数。

## 6.3 Electricity 固定 24,576 行的并行归因 — PASS

`codecs_c_api.cpp:450–471` 现在为两种启动模式保留相同的工作区间划分。Warm-Start 从第一个块复制路由、父列、漂移及相关状态，Independent 模式独立初始化。

我重编码验证了以下全部 CR。

| N | 1T CR | 16T Independent | 相对 1T | 16T Warm | 相对 1T | Warm 对 Independent |
|---:|---:|---:|---:|---:|---:|---:|
| 256 | 4.05838 | 3.95336 | −2.5878% | 4.02651 | −0.7853% | +1.8504% |
| 512 | 4.42344 | 3.71846 | **−15.9375%** | 3.88595 | **−12.1510%** | +4.5045% |
| 1024 | 6.30103 | 6.31594 | +0.2366% | 6.29899 | −0.0324% | **−0.2684%** |
| 2048 | 6.43622 左右 | 6.45463 | +0.2861% | 6.43856 | +0.0365% | **−0.2489%** |

结论已经非常清晰。

- N=512 时，Warm-Start 有帮助，但仍保留超过 12% 的 CR 损失。
- N=1024 时，Independent 本身已经没有明显容量损失。
- 在 N=1024、2048 下，Warm-Start 反而轻微降低 CR。
- N=512 到 N=1024 的改善主要与块长及其和状态的交互有关。

同时，N=1024 下 Warm-Start 的编码为 1115.16 MB/s，Independent 达到 1274.41 MB/s。Warm-Start 没有提供普遍吞吐优势。

这里仍有两个技术边界。

第一，24,576 行在 N=2048 时只有 12 个块。扣除预留首块后最多只有 11 个非空后续工作区间。16T 表示请求线程数，不能解释为 16 个持续忙碌的工作线程。

第二，`inherit()` 同时复制多个状态组件，当前实验识别的是整套启动策略的净效果，无法单独归因给 ColumnCache 或历史森林。

原有多核报告的 −0.029% 来自 64 个循环扩展块。新的 −0.0324% 来自 24,576 行真实前缀。两个结果都成立，但必须分别标注。

## 6.4 Router 消融与负收益边

| 策略 | Macro CR | Pooled CR | 总压缩字节 |
|---|---:|---:|---:|
| Greedy | 4.428170 | 4.450996 | 170,795,568 |
| SlowDecay | **4.446976** | **4.457894** | **170,531,291** |
| ColumnCache | 4.446031 | 4.455592 | 170,619,382 |

SlowDecay 比默认方法少 88,091 B。ColumnCache 相对 Greedy 仅减少 176,186 B。

在线路由具有工程价值，但原生消融仍不支持将 ColumnCache 描述为核心算法突破。

### 负收益边独立核查

我额外从 M2S v4 目录重新提取了所有实际 MV 目标列，分别执行十二种原生固定根编码器，并加入符合资格的 Constant/RLE 候选。

最终严格复现了以下结果。

| 指标 | 结果 |
|---|---:|
| 实际 MV 边 | 25,768 |
| 负收益边 | 900 |
| 负收益率 | **3.492704%** |
| 额外浪费 | **316,338 B** |

但总体平均值掩盖了一项显著异常。

**ElectricityLD 有 240/243 条 MV 边为负收益，占 98.77%，浪费 215,302 B，贡献全部浪费的 68.06%。**

这也解释了为什么 ElectricityLD 在默认跨列方案下比 Uni 更大。该数据集应成为论文的失败案例。

需要说明，这个 Oracle 衡量单条已发出 payload 相对最小根编码的局部机会损失，不能直接把全部 316,338 B 解释为改变森林后必然可以回收的全局字节。

---

# 七、P0-3 可复现性

## 7.1 已经达到的水平

当前数据准备体系相比三审有实质进步。

- 发布了完整的主基准下载与提取路径。
- 提供了 22 个规范化 binary64 数组的形状、dtype、字节与 SHA-256。
- 提供了 SDRBench 原始窗口提取和 NPZ 校验。
- 记录了 CPU、系统、编译器、CXXFLAGS、Python 包及系统压缩库版本。
- 四个第三方仓库 commit 均已锁定。
- 配置与 dataset manifest 的哈希均匹配。

我的本地环境逐项对比 `environment_manifest.json`，除项目 HEAD 外，其余通过 `environment()` 生成的字段均一致。

## 7.2 仍然存在的明确缺口

### A. 项目版本清单错误

`configs/environment_manifest.json` 仍记录

```json
"project_head": "e92621181297b08837aa603d3022452f3defacfc"
```

这是 Round 3 HEAD，缺少本轮新增的原生功能和实验脚本。

建议记录实际产生结果的源码 commit、工作树状态、原生 `.so` SHA-256 和实验配置哈希。可以单独记录代码提交与结果发布提交，避免要求清单引用其自身所在提交。

### B. Clean-room 下载链尚未获得独立证明

当前工作区的 `data` 依然是指向 `../datasets` 的符号链接。下载脚本对外部符号链接有保护，README 默认下载命令在当前工作区会要求指定 `--raw-dir`。

全新 checkout 可以创建本地目录，但仍依赖多个外部来源，包括 Google Drive、GitHub、Hugging Face 与 UCI。

存在以下尚未排除的风险。

- Google Drive 大文件下载、确认页面及可用性。
- 多个来源使用浮动分支。
- 原始归档缺少统一的固定哈希与长期镜像。
- 部分脚本仍直接使用默认数据目录。
- ElectricityLD 存在父目录及仓库外缓存回退路径。

本轮网络受限，没有重新测试外部可达性。因此不能断言下载链接已经失效，也不能断言干净环境已经成功复现。

### C. Python 依赖声明不完整

`pyproject.toml` 的 benchmark extra 当前仅加入 PyArrow，文件格式实验还直接依赖 Blosc2 和 Brotli。

环境 manifest 提供了版本记录，但缺少可直接安装的完整锁文件及独立构建日志。

### D. 自动验证器仍有语义盲区

`verify_readme_numbers.py` 的改进非常明显，但 PASS 还不能保证所有文档结论都来自当前实验范围。

本轮找到三个具体例子。

| 问题 | 实际情况 |
|---|---|
| README 的 Traffic 515.96× | 来自旧的 4,096 行、4 块 `query_memory_summary.csv`，不是当前 17,544 行全量输入 |
| 单变量 `gap_to_best_fixed_bpv` | 36/36 个 M2S 行仍使用完整封装减独立固定 payload 的混合口径 |
| 多核报告 1T caller thread | `query_ops.hpp` 的 `parallel()` 对 1T 仍创建一个 `std::thread` |

其中，旧 gap 与正确同封装 gap 的均值如下。

| Suite | 现有 gap | 同封装正确 gap |
|---|---:|---:|
| Suite1 | 2.353235 bpv | 2.215002 bpv |
| Suite2 | 3.175151 bpv | 2.939012 bpv |

Fig. 7(a) 已修正，但对应 CSV 的这个字段仍需修改。

**Reproducibility 维持 3/5。** 本地可核验性已经相当强，独立环境重建仍缺少最终证据。

---

# 八、系统意义与创新性判断

## 8.1 有界依赖仍然是论文最强贡献

对于合法的深度上限为 \(D\) 的依赖森林，单块恢复一列所需解码的列 payload 数满足

\[
|\operatorname{Anc}(c)\cup\{c\}|\le D+1.
\]

若投影集合为 \(P\)，启用祖先共享，则

\[
\left|\bigcup_{c\in P}(\operatorname{Anc}(c)\cup\{c\})\right|
\le \min(M,(D+1)|P|).
\]

这些是明确、可验证的系统性质，适合作为正文命题。

Traffic 全量结果进一步支持了设计动机。

| 深度 | CR | 最大实际深度 | 最大跨块平均 RAF | 平均单列查询 ms |
|---|---:|---:|---:|---:|
| D=1 | 5.9163 | 1 | 2.000 | 0.312 |
| D=2 | 6.0289 | 2 | 2.944 | 0.364 |
| D=3 | 6.0950 | 3 | 3.833 | 0.563 |
| 无界 | 6.4268 | 48 | 18.667 | 2.072 |

Star 保留了无界森林约 **92.06%** 的 CR。

注意无界森林的实际最深路径为 48 条边，单块最坏需要 49 个列 payload。CSV 的 `max_raf=18.667` 是跨块平均后再取最大列，两者不能互换。

## 8.2 热查询结果需要更新三审结论

重新匹配 `queries_q1_q7_summary.csv` 的 56 个工作点，结果为

| Star 对照 | 更快次数 |
|---|---:|
| M2S-MST | **53/56** |
| M2S-DeepBounded | 50/56 |
| Zstd | 47/56 |
| ALP | **0/56** |
| M2S-Uni | **0/56** |

三审的 56/56 对 MST 已经不适用于新结果。

Traffic 1% 投影仍是非常好的案例。

| 方法 | 查询时间 |
|---|---:|
| ALP | 0.1716 ms |
| M2S-Uni | 0.2280 ms |
| M2S-Star | 1.1699 ms |
| M2S-MST | 10.1327 ms |

Star 相对 MST 加速 **8.66×**，同时比 ALP 慢 **6.82×**。

论文应同时呈现这两组对照。它们共同解释了浅层跨列压缩在存储空间与查询成本中的位置。

## 8.3 Originality 仍为 3/5

当前最有研究价值的组合包括方向性收益估计、浅层依赖约束、双路径可逆残差、直接寻址目录及共享依赖解码。

但新增的 FPZIP、文件格式、Zone-Map 和自动验证机制主要增强实验与系统完整性。它们本身不会直接构成新的算法创新。

还需要正面回答一个核心问题。

> 在相同容量或相同查询预算下，有界增益森林相对简单的相关性 Star、独立列路由和其他跨列布局，究竟带来了多少不可替代的优势？

本次审计没有重新进行完整的外部文献新颖性检索，因此不会仅凭工程规模提高 Originality。

---

# 九、四轮五维评分与正式裁决

## 9.1 评分演进

| 评审维度 | Round 1 | Round 2 | Round 3 | Round 4 |
|---|---:|---:|---:|---:|
| Originality | 3 | 3 | 3 | **3** |
| Technical correctness | 3 | 3 | 4 | **4** |
| Experimental rigor | 2 | 3 | 4 | **4** |
| Systems significance | 3 | 4 | 4 | **4** |
| Reproducibility | 3 | 3 | 3 | **3** |
| **Total /25** | **14** | **16** | **18** | **18** |
| Overall Decision | Weak Reject，偏 Reject | Weak Reject，接近 Borderline | Borderline，略偏 Weak Reject | **Borderline，接近 Weak Accept** |
| Confidence | 原报告未量化 | High 4/5 | High 4/5 | **High 4/5** |

## 9.2 为什么本轮没有升到 19/25

| 维度 | 本轮判断 |
|---|---|
| Originality 3 | 有统一且合理的设计贡献，核心机制的不可替代性尚未充分证明 |
| Technical correctness 4 | 全量按位复现、祖先计数、封装与并行实现可靠，仍有统计字段与文档语义问题 |
| Experimental rigor 4 | 原始 trial、配对 E2E、随机 Q5 和因果矩阵显著增强，但 Parquet 敏感性和复用样本遗漏阻止升分 |
| Systems significance 4 | 真实文件读取、容量收益、宽表编码及严格依赖界成立，查询优势主要局限于相对深树 |
| Reproducibility 3 | 本地复核能力强，旧 commit manifest 与独立 clean-room 缺口仍然存在 |

本轮在 Experimental rigor 的 4 分档内取得了明显进展。但在严格五分制下，不能仅凭增加数据集、测试和图表数量自动升到 5。

## 9.3 会议级 Go / No-Go

| 会议 | 当前模拟评审定位 | 直接投稿 |
|---|---|---|
| VLDB | Borderline，接近 Weak Accept | NO-GO |
| SIGMOD | Borderline，偏 Weak Reject | NO-GO |
| ICDE | Borderline，接近 Weak Accept | NO-GO |

**我的独立裁决是 `f2b1f19` 尚未达到可以正式授予 Weak Accept 的证据水平。**

这是对当前 artifact 和可支持论文主张的模拟 PC 判断。五维总分没有对应统一的官方会议录取分界线。

---

# 十、投稿前必须修复的问题

## P0-A　补齐工业列存粒度公平性

优先级最高。

至少正式发布以下参数矩阵。

| 方法 | 粒度 |
|---|---|
| M2S-CR、Uni、Star-ZM | 1024 / 2048 / 4096 / 16384 / 65536 |
| Parquet-Zstd Dictionary | 相同行数组合 |
| Parquet-BSS-Zstd | 相同行数组合 |
| Parquet-Zstd Plain | 相同行数组合 |

同时报告容量、编码、全扫描、低投影率与 Q5。

应展示固定粒度比较，以及在各自合理参数范围内的容量与查询 Pareto。尤其需要解释 ElectricityLD 的大块退化。

若保留对 Parquet 查询速度的主要结论，还应加入 C++ 或数据库执行器的对照。

## P0-B　完成遗漏工作负载与结果口径修复

1. 将 ElectricityLD 加入 Forest-Reuse、Prev-Hint-Only 和 Force-Rebuild 正式消融。
2. 在随机 Q5 中加入 Zstd-ZM 和对应无索引布局，发布固定 workload manifest。
3. Fig. 10(b) 展示随机 Q5 分布，明确标出原 High-pruning 条件。
4. 重新运行当前全量配置的 `eval_query_and_memory.py`，或移除 515.96× 的全量暗示。
5. 修复 `gap_to_best_fixed_bpv` 与 1T caller thread 文档错误。
6. 发布文件格式与因果消融的逐 trial 数据，避免只保留中位数。

## P0-C　建立一次独立 Artifact Reproduction

最低验收应包括

- 从全新 checkout 和空数据目录开始。
- 完整依赖锁定与第三方 commit 验证。
- 22/22 数据输入哈希通过。
- 全新编译 `.so`。
- 536 项测试获得完整执行结果。
- 18 个 M2S-CR 压缩字节重新匹配。
- 主要对照和查询结果获得可审计复跑日志。
- 发布正确的源码与结果 provenance。

存储带宽模型方面，若保留设备交叉点作为核心贡献，应增加真实限速存储实验和模型误差分析。若只把它作为解释性模型，则需要降低相关主张的强度。

---

# 十一、论文写作时必须主动披露的限制

以下项目可以通过明确的方法学与局限性描述处理，不必全部成为新的开发任务。

| 主题 | 必须披露的事实 |
|---|---|
| 数据规模 | 760.21 MB 为 18 个规范化矩阵总量，尚未验证 TB 级长期运行 |
| 输入构成 | 17 真实、1 合成，ETT 家族相关，ElectricityLD 占 54.61% |
| 数据变换 | Hydraulic 降采样对齐、GasDrift 为有序特征批次、HAR 截取重叠窗口前 64 点并拼接 |
| 完整性含义 | 全量指规范化输入未截断，不代表保留每个原始归档的全部采样点与字段 |
| 相关性收益 | Traffic 贡献 44.54% 的净字节节省，四个数据集相对 Uni 退化 |
| 固定基线 | ALP/Zstd 为项目原生封装，不代表所有数据库实现和参数 |
| 文件格式 | 各格式的形状、目录、元数据与访问能力不同 |
| 执行边界 | 主基准标记 Native-C++ 仍包含 Python API、Chunk 迭代和矩阵组装 |
| 冷缓存 | WSL2 客体页缓存驻留为零，宿主缓存与物理设备缓存未独立验证 |
| I/O 字节 | `pread_bytes` 反映用户请求字节，不等于实际设备读取或云请求成本 |
| 带宽模型 | 串行 CPU 与 I/O，无请求时延、并发及重叠建模 |
| 查询选择 | Q2 根列与依赖列从 Star 结构选取，Q2c 来自 MST 最深叶，Q7 使用共享兄弟列 |
| 查询聚合 | 解码与投影按位一致，SUM 采用数值容差，NaN 聚合有规范化行为 |
| 多核 | Scaling 使用循环扩展输入，固定行数消融使用真实前缀，两者分开报告 |
| 尾延迟 | 五次重复的 P95/P99 为描述性插值统计，不支持 SLA 结论 |
| 复杂度 | Top-K 限制精算，相关性遍历仍含二次复杂度 |
| 最优性 | `M2S-MST` 为无深度上限的启发式森林，仍受 Top-16 和方向性门控限制 |
| 内存 | `tracemalloc` 未覆盖所有 C++ 原生堆与线程工作区 |
| 平台 | x86-64、AVX2/FMA、binary64，尚未证明所有平台互解 |

尤其应删除 proposal 中“零额外开销退化为单通道”的绝对化措辞。即使没有输出跨列边，相关性筛选与草图计算仍产生实际开销。

---

# 十二、12 页 VLDB / SIGMOD LaTeX Manuscript Blueprint

以下按 12 页正文进行编排，参考文献及附录另行准备。最终投稿时应根据目标会议当届模板调整版面。

## 12.1 推荐标题

> **M2S: Bounded-Dependency Lossless Compression for Selective Queries on Multivariate Floating-Point Time Series**

建议将核心研究问题凝练为

> 如何利用跨列相关性降低存储成本，同时为选择性解码提供确定性的依赖上界，并量化相对于独立列与深层森林的容量和查询代价？

## 12.2 精确页数分配

| LaTeX Section | 页数 | 核心任务 |
|---|---:|---|
| Abstract | 0.25 | 问题、机制、三个主要结果及适用范围 |
| 1. Introduction | 0.90 | 存储冗余、跨列依赖、选择性访问冲突 |
| 2. Background and Motivation | 0.80 | Uni、Star、无界森林的具体工作负载差异 |
| 3. System Overview | 0.75 | Chunk、两条残差路径、v4/v5 列目录、执行流程 |
| 4. Gain-Driven Bounded Forest | 1.55 | Sketch、Top-K、方向收益、门控、浅层森林和复杂度 |
| 5. Bit-Exact Residual Coding | 1.10 | Path A/B、异常处理、可逆性、浮点执行假设 |
| 6. Selective Query Execution | 1.10 | 依赖闭包、祖先复用、过滤聚合与 Zone-Map |
| 7. Implementation | 0.55 | Native C++、在线路由、并行状态、数据布局 |
| 8. Experimental Methodology | 0.85 | 数据、基线、统计口径、缓存和硬件 |
| 9. Evaluation | 3.25 | 核心实证结果与失败案例 |
| 10. Discussion and Limitations | 0.40 | 大块退化、容量收益集中、冷读边界 |
| 11. Related Work | 0.35 | 跨列压缩、浮点压缩、压缩列存查询 |
| 12. Conclusion | 0.15 | 总结可验证贡献 |
| **合计** | **12.00** | |

建议将相关工作中的重要差异提前融入 Introduction 和 Background，避免最后的 0.35 页承担全部新颖性论证。

### Evaluation 的 3.25 页内部结构

| 子节 | 页数 |
|---|---:|
| 9.1 Compression and Throughput | 0.60 |
| 9.2 Bounded Depth and Selective Queries | 0.70 |
| 9.3 Storage and Indexed Query Tradeoffs | 0.75 |
| 9.4 File Formats and Granularity | 0.50 |
| 9.5 Causal Ablations and Parallelism | 0.45 |
| 9.6 Native Precision and Failure Cases | 0.25 |
| **合计** | **3.25** |

## 12.3 fig1–fig11 正文与附录映射

| 现有图 | 推荐位置 | 修改建议 |
|---|---|---|
| Fig. 1 18 集 CR | **正文，精简** | 增加 Uni，减少重复固定编码器，保留逐集退化 |
| Fig. 2 Throughput / E2E | **拆分** | 编码与 CR Pareto 进正文，网络热力图进附录 |
| Fig. 3 Ablation / Tree Depth | **正文核心** | 强调 D=1/2/3/∞，区分最大单块深度和跨块平均 RAF |
| Fig. 4 Dynamic Regret | 附录 | 不承担数据库论文核心贡献 |
| Fig. 5 Query / Memory | 附录，需刷新 | 修复旧数据规模，明确 Python allocation 边界 |
| Fig. 6 Precision Sensitivity | 附录 | 保留 β=16 原生精度与负结果 |
| Fig. 7 Univariate / Group-LODO | **拆分** | 单变量及 Group-LODO 进附录，块长敏感性与 Fig. 11 合并 |
| Fig. 8 Queries / Multicore | **正文核心** | 投影加入 Uni，增加完整 56 点胜负摘要，注明循环扩展 |
| Fig. 9 Dynamic / Path B | **拆分** | SDRBench 或 Path B 进入正文小表，动态部分进附录 |
| Fig. 10 Storage / Causal | **正文核心，重组** | 随机 Q5 分布替代仅展示有利谓词，增加容量与延迟非支配前沿 |
| Fig. 11 Full-Scale / Formats | **正文，重做** | 与 Fig. 1 去重，增加 Parquet Row Group 和 M2S Chunk sweep |

不要把 11 张现有的大型多面板 PNG 原样塞入正文。建议合并为五张实验图与两张方法图，并输出 PDF 矢量版本。

## 12.4 两张推荐 TikZ 方法图

### Figure A　Bounded-dependency encoding pipeline

建议使用双栏宽度 `figure*`。

```text
Input chunk R × M
        │
        ▼
Strided sketch + micro-features
        │
        ▼
Correlation screening → Top-K candidates
        │
        ▼
Directional gain estimation + fallback
        │
        ▼
Depth-bounded anchor forest
        │
        ├── Roots ──────► Univariate router
        ├── Dependents ─► Path A / Path B
        └── Statistics ─► Conservative min/max
                              │
                              ▼
       Header | Directory | Zone-Map | Payloads
```

图中需要明确画出每列目录的 16 B 结构、可选 8 B Zone-Map、根列与从列的不同编码路径，以及从历史状态到下一块的虚线反馈。

### Figure B　Selective decoding under bounded dependencies

使用同一个八列示例，并排展示 Independent、Star、Deep Forest。

| 子图 | 展示内容 |
|---|---|
| A | 独立列仅解码目标列 |
| B | Star 单列依赖上界为两个 payload |
| C | 深树恢复同一目标需要多级祖先 |
| D | 两个投影共享同一根列，仅解码一次 |
| E | Zone-Map 提前裁剪与零匹配后目标已作为祖先解码的区别 |

建议采用绿色表示直接请求列、蓝色表示依赖祖先、灰色表示未访问列、虚线表示提前裁剪。

在图注中直接给出 \(D+1\) 上界和投影闭包公式。

## 12.5 主表设计

| 表格 | 正文内容 |
|---|---|
| Table 1 | 数据集家族、行列规模、总字节、真实与合成输入、规范化规则 |
| Table 2 | Macro/Pooled CR、实际字节、编码 CI、解码、相对 Uni 的 W/T/L |
| Table 3 | Star/Uni/深树、最大依赖深度、RAF、典型投影延迟 |
| Table 4 | 等价索引、随机 Q5、Hot/Cold P50、读取字节与查询胜率 |
| Table 5 | Top-K、Forest-Reuse、Warm-Start 和关键失败案例 |

附录保留完整 15 格式矩阵、全部 18 集逐方法结果、置信区间、SDRBench、Group-LODO、动态实验和复现清单。

---

# 十三、可以安全写进摘要的贡献与应避免的主张

## 13.1 当前已经有充分证据支持

**Claim 1 — Bounded selective decoding**

> M2S bounds single-column decoding to at most two column payloads per chunk under its default depth-one configuration.

**Claim 2 — Full-scale storage savings**

> Across 18 uncapped normalized datasets totaling 760.21 MB, M2S achieves a macro compression ratio of 4.446× and a pooled compression ratio of 4.456×, reducing storage by 5.67% relative to its univariate counterpart.

**Claim 3 — Tradeoff against deep dependencies**

> M2S retains 92.06–100% of the compression ratio of the evaluated unbounded forest and achieves lower latency in 53 of 56 matched in-memory query settings.

**Claim 4 — Wide-table scalability**

> On the 862-column Traffic dataset, limiting candidate parents to 16 improves encoding throughput by 4.29× over unrestricted candidate evaluation under the same rebuild configuration.

**Claim 5 — Bit-exact reconstruction**

> All evaluated compression round trips preserve IEEE-754 binary64 bit patterns, including the tested special-value cases.

这五条足以支撑一篇有完整技术故事的数据库系统论文。

## 13.2 必须避免的主张

| 不建议采用的说法 | 原因 |
|---|---|
| M2S universally outperforms Parquet | 本轮 Row Group 补测已经给出反例 |
| M2S achieves the fastest selective queries | 对 ALP 和 Uni 的 56 个热查询工作点全部落后 |
| Zone-Map pruning is enabled by bounded dependencies | 所有原生布局可以获得相同裁剪 |
| Random Q5 predicates are universally unbiased | 仅覆盖合格列及限定选择率分布 |
| Warm-start eliminates parallel compression loss | N=512 仍损失 12.15% |
| Forest reuse is the main source of wide-table acceleration | Traffic 实测零命中，Top-K 才有清晰因果证据 |
| The proposed router is optimal | SlowDecay 在当前完整输入上略优 |
| M2S guarantees at most 2× physical I/O | 上界针对列 payload 数量 |
| The unbounded MST is globally optimal | 仍有方向门控、Top-K 和启发式构造 |
| All query outputs are bit-exact | SUM 与 FilterSUM 具有独立数值验证协议 |
| The 515.96× result holds on full Traffic | 来源仍为 4,096 行历史实验 |
| The artifact is fully clean-room reproducible | 外部下载、版本清单与独立构建尚未闭环 |

---

# 十四、最终 Senior Reviewer 意见

`f2b1f19` 已经具备正式撰写一篇有竞争力的数据库系统论文所需要的大部分实证基础。

我特别认可以下五项成果。

1. 18 集完整主基准的 170,619,382 B 可以逐集独立复现。
2. 所有 2,340 条主 trial 的统计与配对 E2E 正确。
3. 同封装负收益边与 Q5 祖先计数均经独立验证。
4. Traffic Top-16 的 4.29× 编码加速具有可信的因果对照。
5. 有界依赖、容量收益与选择性访问之间已经形成明确的系统研究问题。

最影响接收的剩余风险集中在工业列存的参数公平性、森林复用的实验覆盖，以及独立环境复现。

建议立即开始 LaTeX 正文写作，同时完成上述三项针对性收口工作。暂时停止增加新的编码器、路由算法和外围实验。

**最终评分为 3 / 4 / 4 / 4 / 3，共 18/25。Overall 为 Borderline，接近 Weak Accept，Confidence 为 4/5。**

**写作 GO，当前版本直接投稿 NO-GO。** 本轮新增的独立实验使这一判断具有明确的定量依据。
