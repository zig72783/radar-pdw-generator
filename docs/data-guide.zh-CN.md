# 雷达 PDW 参数配置与数据使用手册

[快速开始](../README.zh-CN.md) · [English](data-guide.md)

## 1. 一次运行生成什么

每次运行指定一个雷达型号 `RADAR_ID` 和该型号的一种信号类型 `SIGNAL_ID`。例如，`01/A` 和 `01/B` 可以表示同一型号的两种信号。**脚本不会根据编号查找雷达参数。** 修改编号后，还需在配置中填入该信号对应的参数。随附的参数和 CSV 均为仿真示例，不对应具体装备。

一个**样本**是一段独立的脉冲序列，有自己的起始时间。一个**脉组**是同一样本内连续的一组脉冲。一个**脉冲**对应 CSV 的一行。程序先确定脉组长度，再模拟漏脉冲，因此实际观测到的脉组可能更短。

| 实验目的 | 选用的数据 | 使用注意事项 |
|---|---|---|
| 完整序列训练 | `ALL` | 以样本为单位读取，保留各自的时间轴。 |
| 含漏脉冲的训练 | `KEPT` | 验证集、测试集按完整样本独立划分。 |
| 核查漏脉冲 | 同一批的 `ALL`、`KEPT`、`LOST` | 三份数据来自同一批脉冲，不能当成三批独立样本。 |
| 混合信号分选测试 | 独立生成的测试序列，通常用 `KEPT` | 单独保存每个脉冲的来源标签，供评分使用。 |

建议每种信号保存一份配置，记录配置文件、随机种子、批次名和依赖版本。不同批次使用不同种子。仅改变目录或编号不会改变随机抽样结果。避免用一批数据的 `ALL` 训练，再用同一批的 `KEPT` 测试。

## 2. 如何修改参数

将 [demo.json](../examples/demo.json) 复制到项目根目录，命名为 `signal.local.json`。配置采用 UTF-8 编码的 JSON 对象，键名和字符串使用双引号，文件内不写注释。脚本按顶层字段覆盖 [CONFIG](../pdw_generator.py) 里的同名设置，列表会整体替换。省略的字段沿用默认值，键名拼错时程序会报错。

下面以型号 `01` 的另一种信号 `B` 为例。将复制后的文件内容替换为以下配置。载频和脉宽的基础值固定，脉冲重复间隔在每个脉组内线性滑变。

```json
{
  "RADAR_ID": "01",
  "SIGNAL_ID": "B",
  "N_SAMPLES": 4,
  "N_PULSES_PER_SAMPLE_BASE": 100,
  "SUB_GROUP_N_RANGE": [5, 10],
  "PULSE_LOSS_RATE": 0.1,
  "RF_MODE": "FIXED_VALUE",
  "RF_FIXED_VALUE": 1050,
  "RF_JITTER_MHZ": 1,
  "PRI_MODE": "SLIDE",
  "PRI_SLIDE_RANGES": [[80, 120], [150, 180]],
  "PRI_JITTER_US": 0.2,
  "PW_MODE": "FIXED_VALUE",
  "PW_FIXED_VALUE": 4,
  "PW_JITTER_US": 0.1,
  "DOA_RANGE_DEG": [20, 25]
}
```

```bash
python pdw_generator.py --config signal.local.json --seed 43 --output-dir runs/signal-b
```

运行后，`runs/signal-b/data_all/Radar01_SignalB_ALL.csv` 应包含 400 行数据，另有一行表头。只需要 CSV 时加上 `--no-plot`。为在相同运行环境中复现结果，可指定 0 至 4294967295 之间的整数种子。省略种子时程序会重新随机抽样。

### 样本规模与测量误差

| 配置项 | 内置示例值 | 含义 |
|---|---|---|
| `RADAR_ID`、`SIGNAL_ID` | `"1"`、`"1"` | 编号使用英文字母、数字、下划线或短横线。保留前导零时请用字符串。 |
| `N_SAMPLES` | 200 | 独立样本数量。 |
| `N_PULSES_PER_SAMPLE_BASE` | 1500 | 每个样本漏脉冲前的脉冲数量。两项数量均为正整数。 |
| `SUB_GROUP_N_RANGE` | `[2, 20]` | 每个脉组的脉冲数，在整数上下限之间抽取，包含端点。最后一组可能截短。 |
| `PULSE_LOSS_RATE` | 0.1 | 逐脉冲独立漏失概率，取值范围为 0 至 1。 |
| `RF_JITTER_MHZ` | 5 | 在 ±5 MHz 内加入均匀随机误差，再对载频取整。 |
| `PRI_JITTER_US` | 0.5 | 在 ±0.5 µs 内加入均匀随机误差，再累加到到达时间。 |
| `PW_JITTER_US` | 0.1 | 在脉宽基础值上加入 ±0.1 µs 以内的均匀随机误差。 |
| `DOA_RANGE_DEG` | `[22.5, 30.2]` | 每个脉冲在该角度范围内独立随机取到达角，单位为度。 |

误差参数均为带单位的绝对半幅，设成 0 即关闭相应误差。各基础值应大于对应误差半幅。即使采用固定模式，只要误差不为零，观测值仍可能变化。程序会检查格式和取值边界。脉宽、间隔、载频等参数之间是否符合具体场景，需要使用方结合业务要求确认。

### 模式与生效字段对照表

分别为 `RF_MODE`、`PRI_MODE` 和 `PW_MODE` 选择一种模式。下表给出该模式读取的数值字段。RF 使用 MHz，PRI 和 PW 使用 µs。

| 参数 | 模式 | 生效字段 | 基础值如何变化 |
|---|---|---|---|
| 载频 RF | `FIXED_VALUE` | `RF_FIXED_VALUE` | 整批使用同一值。 |
| 载频 RF | `FIXED_RANGE` | `RF_SINGLE_RANGE` | 每个样本抽取一次。 |
| 载频 RF | `AGILE_SINGLE_RANGE` | `RF_SINGLE_RANGE` | 每个脉组重新抽取一次。 |
| 载频 RF | `AGILE_MULTI_BAND` | `RF_MULTI_BAND` | 每个脉组选择一个频段，再从中抽取整数 MHz 值，包含端点。 |
| 重复间隔 PRI | `FIXED_VALUE` | `PRI_FIXED_VALUE` | 整批使用同一值。 |
| 重复间隔 PRI | `FIXED_RANGE` | `PRI_SINGLE_RANGE` | 每个样本抽取一次。 |
| 重复间隔 PRI | `STAGGER` | `PRI_STAGGER_VALUES` | 每个脉组从列表选一个值。存在其他可选值时，避免与上一组重复。 |
| 重复间隔 PRI | `SLIDE` | `PRI_SLIDE_RANGES` | 每组选择一个区间和方向，按计划组长线性滑变。 |
| 重复间隔 PRI | `GROUP_RANGES` | `PRI_GROUP_RANGES` | 每组选择一个区间，再抽取一个组内固定值。建议区间互不重叠，便于排除上一组的区间。 |
| 重复间隔 PRI | `JITTER` | `PRI_SINGLE_RANGE` | 每个脉冲重新抽取基础值，然后叠加 `PRI_JITTER_US`。 |
| 脉宽 PW | `FIXED_VALUE` | `PW_FIXED_VALUE` | 整批使用同一值。 |
| 脉宽 PW | `FIXED_RANGE` | `PW_SINGLE_RANGE` | 每个样本抽取一次。 |
| 脉宽 PW | `AGILE_DISCRETE` | `PW_DISCRETE_VALUES` | 每个脉冲从离散列表选一个值。 |
| 脉宽 PW | `AGILE_RANGE` | `PW_SINGLE_RANGE` | 每个脉冲在区间内重新抽取。 |

单一区间写成 `[下限, 上限]`，离散值写成 `[值1, 值2, 值3]`，多个区间写成 `[[下限1, 上限1], [下限2, 上限2]]`。列表不能为空。为兼容原配置，连续区间允许端点倒序，例如内置的 `PRI_SINGLE_RANGE`。多频段 RF 的端点和脉组长度范围应使用从小到大排列的整数。

### 在 Python 中调用生成器

在项目根目录执行下面的示例。配置键使用 `RADAR_ID` 和 `SIGNAL_ID`，生成的表格列名为 `Radar_ID` 和 `Signal_ID`。使用旧版配置或读取程序时，请同步更新键名、列名和文件路径。函数按保留、漏失、完整的顺序返回三张表，直接调用不会写入文件。

```python
import json
from pathlib import Path
from pdw_generator import CONFIG, generate_pdw_data

profile = json.loads(Path("examples/demo.json").read_text(encoding="utf-8"))
kept, lost, full = generate_pdw_data({**CONFIG, **profile}, seed=42)
print(len(kept), len(lost), len(full))  # 499 101 600
```

## 3. 如何读取输出

文件名前缀为 `Radar{RADAR_ID}_Signal{SIGNAL_ID}_`。需要调整目录或文件名时，修改 `KEPT_DIR_AND_FILENAME`、`LOST_DIR_AND_FILENAME`、`ALL_DIR_AND_FILENAME` 或 `PLOT_DIR_AND_FILENAME`。以 `--output-dir` 为根目录填写相对路径，例如 `observed/KEPT.csv`。程序会给文件名添加前缀。四个路径应互不相同，后缀分别保留为 `.csv` 或 `.png`。

| CSV 列名 | 单位或类型 | 含义 |
|---|---|---|
| `Radar_ID` | 编号 | 雷达型号标签，对应配置中的 `RADAR_ID`。 |
| `Signal_ID` | 编号 | 型号内的信号类型标签。注意配置中的键名为全大写 `SIGNAL_ID`。 |
| `Sample_ID` | 整数 | 样本号，每批从 0 开始。 |
| `Pulse_ID_Base` | 整数 | 原始脉冲序号，每个样本从 1 开始。漏脉冲后保留原编号。 |
| `TOA` | µs | 到达时间，从随机起点逐次累加含误差的脉冲间隔。 |
| `PW` | µs | 加入误差后的脉宽。 |
| `RF` | MHz | 加入误差后取整的载频。 |
| `PRI_Base` | µs | 加入误差前的基础脉冲重复间隔。每个原始样本的第 1 个脉冲此列留空。 |
| `DOA` | 度 | 到达角。 |

三份 CSV 的表头一致，浮点字段保留六位小数。跨批次合并时，在前四个标识字段之外增加批次号，以唯一定位脉冲。`ALL` 已包含测量误差，记录漏脉冲之前的全部数据。`KEPT` 与 `LOST` 互不重叠，合并后可还原 `ALL`。没有漏失时不生成 `LOST`。全部漏失时 `KEPT` 只有表头，并跳过绘图。

### 用示例核对漏脉冲

| 样本号 | 脉冲序号 | TOA（µs） | PRI_Base（µs） | 所属文件 |
|---:|---:|---:|---:|---|
| 0 | 4 | 1510.583432 | 140 | KEPT |
| 0 | 5 | 1650.419675 | 140 | LOST |
| 0 | 6 | 1790.462692 | 140 | KEPT |

接收端连续观测到第 4 和第 6 个脉冲，二者到达时间相减得到 **279.879260 µs**。这个观测到达时间差（DTOA）包含两个间隔及其误差。第 6 个脉冲的 `PRI_Base` 只描述它本身的基础间隔。每个样本首个保留脉冲都没有观测前驱，即使它的原始脉冲序号大于 1。

### 用 pandas 读取一个样本

从项目根目录运行以下代码。以字符串读取标签，保留 `01` 的前导零。观测量可作为模型输入，编号用于分组和监督标签，`PRI_Base` 可用于核查仿真结果。

```python
import pandas as pd

df = pd.read_csv(
    "examples/preview/data_pulse_loss/Radar01_SignalA_KEPT.csv",
    dtype={"Radar_ID": "string", "Signal_ID": "string"},
    keep_default_na=False,
    na_values={"PRI_Base": [""]},
)
df = df.sort_values(["Sample_ID", "TOA"])
df["DTOA"] = df.groupby("Sample_ID")["TOA"].diff()
sample = df[df["Sample_ID"] == 0]
X = sample[["TOA", "PW", "RF", "DOA"]]
y = sample[["Radar_ID", "Signal_ID"]]
print(X.shape, y.iloc[0].tolist())  # (166, 4) ['01', 'A']
```

## 4. 如何组织独立的混合测试

1. 针对每种参与测试的信号独立生成测试样本。一个原始样本及其派生数据只进入一个数据划分。
2. 按测试需求确定信号源数量、起始时间偏移、混合比例和观测时长。同一类信号出现多个来源时，为每个来源另设唯一编号。
3. 在测试程序中将各序列对齐到同一时间轴，合并选中的脉冲，按场景内的 TOA 排序。将来源编号和真实标签单独存放，用于评分。
4. 若模型使用观测时间差，应在混合后按场景重新计算。先按真实来源分组计算时间差会把待预测的信息带入模型。

本脚本负责生成单一信号数据。测试方自行制定混合规则、训练与测试划分和评价方法。请将内部参数存放在 `local/` 或 `*.local.json` 中，对外分享前检查实际包含的文件。
