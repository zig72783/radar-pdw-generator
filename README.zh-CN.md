# 雷达 PDW 仿真数据生成器

[English](README.md) · **简体中文** · [参数配置与数据使用手册](docs/data-guide.zh-CN.md)

本项目用于生成带标签的雷达脉冲描述字（PDW）数据。每次运行指定**一个雷达型号和一种信号类型**，生成多个独立样本。每个样本是一段脉冲序列，CSV 中每行代表一个脉冲。

训练时，可以按型号和信号类型分别生成数据，读取文件中的标签用于监督学习。做分选测试时，先独立生成测试样本，再由使用方决定哪些信号参与混合、各自何时开始、占比多少。脚本不预设混合策略，也不执行模型训练。

**内置参数和随附 CSV 均为合成示例。** 正式实验前，请按实际需求替换参数。脚本生成的是脉冲描述字，不包含原始波形或 IQ 采样数据。

## 先运行一个小样例

建议在 Python 3.11 虚拟环境中使用。在项目目录下依次运行以下命令。

```bash
python -m pip install -r requirements.txt
python pdw_generator.py --config examples/demo.json --seed 42 --output-dir runs/demo
```

[示例配置](examples/demo.json)为型号 `01` 的信号 `A` 生成 3 个样本，每个样本含 200 个基础脉冲。在已验证的环境中，种子 42 对应 499 个保留脉冲和 101 个漏失脉冲。配置里的 15% 是每个脉冲的漏失概率，实际比例会随抽样变化。

| `runs/demo/` 下的输出文件 | 用途 | 查看样例 |
|---|---|---|
| `data_all/Radar01_SignalA_ALL.csv` | 漏脉冲前的全部 600 个脉冲 | [CSV](examples/preview/data_all/Radar01_SignalA_ALL.csv) |
| `data_pulse_loss/Radar01_SignalA_KEPT.csv` | 模拟接收端实际观测到的脉冲 | [CSV](examples/preview/data_pulse_loss/Radar01_SignalA_KEPT.csv) |
| `data_pulse_loss/Radar01_SignalA_LOST.csv` | 从观测序列中漏掉的脉冲 | [CSV](examples/preview/data_pulse_loss/Radar01_SignalA_LOST.csv) |
| `figures/Radar01_SignalA_visualization.png` | 四张参数散点图和两张统计直方图 | [PNG](examples/preview/figures/Radar01_SignalA_visualization.png) |

使用相同标签再次运行时，请指定新的输出目录，避免覆盖已有结果。

![样本 0 的四项观测参数和三个样本的汇总分布](examples/preview/figures/Radar01_SignalA_visualization.png)

右上图中高于 140 µs 的橙色点对应跨越漏失脉冲的观测间隔。例如，样本 0 漏掉了第 5 个脉冲，因此第 4 个与第 6 个脉冲相隔 279.879260 µs，而第 6 个脉冲的基础间隔为 140 µs。

## 改成自己的信号

1. 将 `examples/demo.json` 复制为项目根目录下的 `signal.local.json`。Git 默认忽略以 `.local.json` 结尾的本地配置。
2. 填写型号 `RADAR_ID` 和信号类型 `SIGNAL_ID`，再选择 RF、PRI、PW 模式，修改对应的生效参数。只改标签不会改变信号特征。
3. 用不同的随机种子分别生成训练样本和独立测试样本。

```bash
python pdw_generator.py --config signal.local.json --seed 101 --output-dir runs/train --no-plot
python pdw_generator.py --config signal.local.json --seed 202 --output-dir runs/test --no-plot
```

JSON 只覆盖 [`CONFIG`](pdw_generator.py) 里的同名字段。省略 `--config` 时，脚本按内置示例生成 200 个样本，每个样本 1,500 个基础脉冲，漏脉冲概率为 10%。省略 `--output-dir` 时，脚本把结果写在当前工作目录下。

[参数配置与数据使用手册](docs/data-guide.zh-CN.md)列出了 14 种模式选项和 9 个 CSV 字段，包含 pandas 读取示例，并说明如何区分观测特征和仿真标签。

## 检查运行环境

```bash
python pdw_generator.py --help
python -m unittest discover -s tests -v
```

已验证的环境为 Python 3.11.5、NumPy 1.24.3、pandas 2.0.3 和 Matplotlib 3.7.2。
