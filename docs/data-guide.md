# Configuring and using synthetic radar PDWs

[Quick start](../README.md) · [中文版](data-guide.zh-CN.md)

## 1. Choose the unit of an experiment

One run uses a single pair of identifiers, `RADAR_ID` for a radar model and `SIGNAL_ID` for one of its signal types. For example, `01/A` and `01/B` can represent two signal types of the same model. The generator does not look up parameters by ID. Set the numerical parameters for each profile yourself.

A **sample** is one independent sequence with its own time origin. A **group** is a consecutive block of pulses within a sample. A **pulse** is one CSV row. The program draws group lengths before it simulates losses. Missing pulses can make an observed group appear shorter.

| Experiment | Files to use | What to keep separate |
|---|---|---|
| Training with complete sequences | `ALL` | Treat each sample as one sequence. |
| Training with missing observations | `KEPT` | Hold out whole samples for validation and testing. |
| Auditing missed pulses | `ALL`, `KEPT` and `LOST` from the same run | These are linked views of the same underlying pulses. |
| Evaluating mixed signals | Independently generated test sequences, usually `KEPT` | Preserve the source labels in a separate answer key. |

Generate a separate run per profile. Choose different seeds for independent runs and track the profile, seed, run name and package versions. A new output folder or ID alone does not create new draws. Never train on `ALL` and evaluate on the corresponding `KEPT`.

## 2. Edit a profile

Copy [demo.json](../examples/demo.json) to `signal.local.json` in the project root. A profile is a UTF-8 JSON object. The script replaces the matching top-level keys in [CONFIG](../pdw_generator.py), including entire lists. Unknown keys stop the run. Leave out settings you want to inherit. JSON uses double quotes and does not accept comments.

For a second signal, replace the contents of your copy with the following example. The base RF and PW are constant. PRI changes linearly within each pulse group.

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

Check that `runs/signal-b/data_all/Radar01_SignalB_ALL.csv` contains 400 data rows. Use `--no-plot` for CSV-only runs. Use a seed from 0 through 4294967295 for repeatability in the same environment. Omitting the seed requests new random draws.

### Sample and noise settings

| Key | Built-in value | Meaning |
|---|---|---|
| `RADAR_ID`, `SIGNAL_ID` | `"1"`, `"1"` | Use letters A–Z, digits, underscores or hyphens. Quote IDs to preserve leading zeros. |
| `N_SAMPLES` | 200 | Number of independent sequences. |
| `N_PULSES_PER_SAMPLE_BASE` | 1500 | Pulses per sequence before loss. Both counts must be positive integers. |
| `SUB_GROUP_N_RANGE` | `[2, 20]` | Inclusive integer limits. The last group can be truncated. |
| `PULSE_LOSS_RATE` | 0.1 | Independent loss probability per pulse, between 0 and 1 inclusive. |
| `RF_JITTER_MHZ` | 5 | Add a uniform offset between −5 and +5 MHz, then round RF to an integer. |
| `PRI_JITTER_US` | 0.5 | Add a uniform offset of up to ±0.5 µs before accumulating arrival time. |
| `PW_JITTER_US` | 0.1 | Add a uniform offset of up to ±0.1 µs to pulse width. |
| `DOA_RANGE_DEG` | `[22.5, 30.2]` | Draw direction of arrival independently for each pulse, in degrees. |

Jitter is an absolute half-width in the given unit. Set it to zero to remove that offset. Base values must exceed the corresponding jitter. A fixed base can still yield different observations. Check that your chosen widths, intervals and frequencies are meaningful together. The program checks input format and bounds but does not validate a physical radar model.

### Mode reference

Choose one entry for each of `RF_MODE`, `PRI_MODE` and `PW_MODE`. Only the indicated value field is active for that mode. Use MHz for RF and µs for PRI and PW.

| Setting | Mode | Active field | When the base changes |
|---|---|---|---|
| RF | `FIXED_VALUE` | `RF_FIXED_VALUE` | One value for the run. |
| RF | `FIXED_RANGE` | `RF_SINGLE_RANGE` | Draw once per sample. |
| RF | `AGILE_SINGLE_RANGE` | `RF_SINGLE_RANGE` | Draw once per group. |
| RF | `AGILE_MULTI_BAND` | `RF_MULTI_BAND` | Choose a band per group, then draw an integer MHz value within its inclusive bounds. |
| PRI | `FIXED_VALUE` | `PRI_FIXED_VALUE` | One value for the run. |
| PRI | `FIXED_RANGE` | `PRI_SINGLE_RANGE` | Draw once per sample. |
| PRI | `STAGGER` | `PRI_STAGGER_VALUES` | Choose a discrete value per group. Avoid the previous value if another is available. |
| PRI | `SLIDE` | `PRI_SLIDE_RANGES` | Select a range and direction per group, then interpolate linearly across its planned length. |
| PRI | `GROUP_RANGES` | `PRI_GROUP_RANGES` | Select a range and one value per group. Use disjoint ranges to avoid repeating the last range. |
| PRI | `JITTER` | `PRI_SINGLE_RANGE` | Draw a fresh base for each pulse, then apply `PRI_JITTER_US`. |
| PW | `FIXED_VALUE` | `PW_FIXED_VALUE` | One value for the run. |
| PW | `FIXED_RANGE` | `PW_SINGLE_RANGE` | Draw once per sample. |
| PW | `AGILE_DISCRETE` | `PW_DISCRETE_VALUES` | Choose from the list for each pulse. |
| PW | `AGILE_RANGE` | `PW_SINGLE_RANGE` | Draw from the interval for each pulse. |

Use `[low, high]` for a range, `[v1, v2, v3]` for discrete values, and `[[low1, high1], [low2, high2]]` for bands or multiple ranges. List inputs must be nonempty. The simulator accepts reversed endpoints for continuous intervals, including the original `PRI_SINGLE_RANGE`. Write RF bands and group lengths in increasing order with integer endpoints.

### Call the generator from Python

Run this example from the project root. The configuration keys `RADAR_ID` and `SIGNAL_ID` map to the columns `Radar_ID` and `Signal_ID`. When upgrading existing profiles and readers, update their keys, column names and file paths together. The function returns the retained, lost and complete tables in that order without writing files.

```python
import json
from pathlib import Path
from pdw_generator import CONFIG, generate_pdw_data

profile = json.loads(Path("examples/demo.json").read_text(encoding="utf-8"))
kept, lost, full = generate_pdw_data({**CONFIG, **profile}, seed=42)
print(len(kept), len(lost), len(full))  # 499 101 600
```

## 3. Read the output

The file prefix is `Radar{RADAR_ID}_Signal{SIGNAL_ID}_`. To change the default subdirectories or file names, set `KEPT_DIR_AND_FILENAME`, `LOST_DIR_AND_FILENAME`, `ALL_DIR_AND_FILENAME` or `PLOT_DIR_AND_FILENAME`. Each value is a relative path under `--output-dir`, such as `observed/KEPT.csv`. The prefix goes on the file name. Use distinct paths and keep the suffix `.csv` or `.png`.

| CSV column | Unit or type | Interpretation |
|---|---|---|
| `Radar_ID` | ID | Radar model label from `RADAR_ID`. |
| `Signal_ID` | ID | Signal type within a model. The config key is uppercase `SIGNAL_ID`. |
| `Sample_ID` | integer | Sequence number starting at 0 in each run. |
| `Pulse_ID_Base` | integer | Pulse number starting at 1 in each original sample. Gaps survive loss. |
| `TOA` | µs | Time of arrival, accumulated from a random start and the intervals including jitter. |
| `PW` | µs | Pulse width after jitter. |
| `RF` | MHz | Integer radio frequency after jitter and rounding. |
| `PRI_Base` | µs | Base pulse repetition interval before jitter. Blank for pulse 1 of every original sample. |
| `DOA` | degrees | Direction of arrival. |

All CSVs have the same header. Floating-point fields are written with six decimal places. To identify a pulse across runs, keep the run name with the four ID fields. `ALL` includes jitter and precedes loss. `KEPT` and `LOST` partition it without renumbering. When no pulse is lost, the program omits `LOST`. If all pulses are lost, `KEPT` contains a header only and the plot is skipped.

### Example from the bundled files

| Sample | Pulse | TOA (µs) | PRI_Base (µs) | Subset |
|---:|---:|---:|---:|---|
| 0 | 4 | 1510.583432 | 140 | KEPT |
| 0 | 5 | 1650.419675 | 140 | LOST |
| 0 | 6 | 1790.462692 | 140 | KEPT |

The receiver sees pulses 4 and 6 in succession. Subtracting their arrival times gives **279.879260 µs**. This observed gap (DTOA) spans two intervals and includes jitter. The stored `PRI_Base` for pulse 6 describes only its own underlying interval. The first retained pulse in a sample has no observed predecessor, even if its original pulse number exceeds 1.

### Load a sample with pandas

Run this example from the project root. Read the labels as strings to preserve `01`. Keep only measured quantities as inputs. Use the IDs for labels and grouping, and reserve `PRI_Base` for checking the simulation.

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

## 4. Build an independent test set

1. Generate held-out samples for each chosen signal. Keep each original sample in one split only.
2. Choose the number of sources, time offsets, proportions and observation window for each test scene. Give each source instance its own ID when multiple sources share a label.
3. In your evaluation code, align the sequences on a common clock, merge the selected pulses and sort by TOA within each scene. Save the source ID and labels separately for scoring.
4. If the model uses observed gaps, recompute them on the merged stream within each scene. Computing them separately by hidden source would reveal the answer.

The script stops at single-signal generation. Your evaluation code owns the mixing rules, train/test split and scoring. Keep private profiles under `local/` or in `*.local.json` and inspect the files you plan to share.
