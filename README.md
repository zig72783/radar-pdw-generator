# Radar PDW Generator

**English** · [简体中文](README.zh-CN.md) · [Configuration and data guide](docs/data-guide.md)

Generate labeled radar pulse descriptor words (PDWs) for one radar model and one signal type at a time. Each row describes one pulse. Each sample is an independent pulse sequence.

Use the single-signal files to train a classifier or to build a library for deinterleaving experiments. Generate held-out sequences separately, then choose which signals to mix, their start times and their proportions in your evaluation pipeline. The generator leaves those choices to you.

**All bundled values and CSVs are synthetic examples.** Replace the settings with your own parameters before using the data in an experiment. The generator models pulse descriptors only. It does not simulate raw waveforms, train models, or combine signals automatically.

## Run a small example

Use Python 3.11 in a virtual environment. From the project directory, run these commands.

```bash
python -m pip install -r requirements.txt
python pdw_generator.py --config examples/demo.json --seed 42 --output-dir runs/demo
```

The [demo profile](examples/demo.json) creates three samples of 200 pulses for model `01`, signal `A`. With seed 42 in the tested environment, 499 pulses were retained and 101 were lost. The 15% setting is a probability, so the observed fraction varies.

| Output under `runs/demo/` | Use | Preview |
|---|---|---|
| `data_all/Radar01_SignalA_ALL.csv` | All 600 pulses before loss | [CSV](examples/preview/data_all/Radar01_SignalA_ALL.csv) |
| `data_pulse_loss/Radar01_SignalA_KEPT.csv` | Pulses available to the receiver | [CSV](examples/preview/data_pulse_loss/Radar01_SignalA_KEPT.csv) |
| `data_pulse_loss/Radar01_SignalA_LOST.csv` | Pulses omitted from the observation | [CSV](examples/preview/data_pulse_loss/Radar01_SignalA_LOST.csv) |
| `figures/Radar01_SignalA_visualization.png` | Four scatter plots and two histograms | [PNG](examples/preview/figures/Radar01_SignalA_visualization.png) |

Choose a fresh output directory to repeat a run with the same labels.

![Observed pulse descriptors in sample 0 and distributions across the three samples](examples/preview/figures/Radar01_SignalA_visualization.png)

The orange points above 140 µs show gaps spanning missed pulses. In sample 0, pulse 5 is missing between pulses 4 and 6. Their observed gap is 279.879260 µs even though the underlying interval for pulse 6 is 140 µs.

## Configure another signal

1. Copy `examples/demo.json` to `signal.local.json`. Local profiles ending in `.local.json` are ignored by Git.
2. Set `RADAR_ID` and `SIGNAL_ID`, then choose the RF, PRI and PW modes and update their active fields. Changing the labels alone only changes the identifiers.
3. Run the profile again with different seeds for training and held-out evaluation.

```bash
python pdw_generator.py --config signal.local.json --seed 101 --output-dir runs/train --no-plot
python pdw_generator.py --config signal.local.json --seed 202 --output-dir runs/test --no-plot
```

A JSON profile overrides the matching keys in [`CONFIG`](pdw_generator.py). Without `--config`, the built-in example generates 200 samples × 1,500 pulses with 10% loss probability. Without `--output-dir`, paths are relative to the working directory.

Read the [data guide](docs/data-guide.md) for all 14 mode settings, CSV columns, a pandas example, and the distinction between simulation labels and observed features.

## Check the installation

```bash
python pdw_generator.py --help
python -m unittest discover -s tests -v
```

Tested with Python 3.11.5, NumPy 1.24.3, pandas 2.0.3 and Matplotlib 3.7.2.
