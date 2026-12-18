# ==========================================================
# Pulse-Agile Radar PDW Generator (Flexible configuration for RF, PW, and PRI modes)
# Output fields: RF (MHz), TOA (µs), DOA (deg), PW (µs)
# Author: Zi Gong
# E-mail: zig72783@gmail.com
# Date: 2025-11
# ==========================================================

"""Generate labeled pulse descriptor words for one radar and signal type per run.

Author: Zi Gong
The built-in values are illustrative. Use --config to supply an experiment profile.
"""

import argparse
import json
import math
import random
import re
from pathlib import Path

import numpy as np
import pandas as pd


# RF is in MHz, time in microseconds, and DOA in degrees. Jitter settings
# are half-widths of independent uniform distributions in the same units.
CONFIG = {
    "RADAR_ID": "1",  # Radar model
    "SIGNAL_ID": "1",  # Signal type within that model
    "N_SAMPLES": 200,
    "N_PULSES_PER_SAMPLE_BASE": 1500,  # Count before loss
    "SUB_GROUP_N_RANGE": [2, 20],  # Inclusive group length in pulses
    "PULSE_LOSS_RATE": 0.1,  # Independent 10% loss probability per pulse
    # RF can be fixed, sampled once per sample, or redrawn per group.
    "RF_MODE": "FIXED_VALUE",
    "RF_FIXED_VALUE": 9000,
    "RF_SINGLE_RANGE": [9000, 9100],
    "RF_MULTI_BAND": [[9700, 9800], [9750, 9850], [9760, 9860]],
    "RF_JITTER_MHZ": 5,
    # PRI controls the interval added to the running time of arrival.
    "PRI_MODE": "JITTER",
    "PRI_FIXED_VALUE": 4.1,
    "PRI_SINGLE_RANGE": [12470, 2730],  # Descending endpoints are supported.
    "PRI_STAGGER_VALUES": [92.2, 89.3, 83.5, 77.8, 72, 66.2, 63.3, 60.4],
    "PRI_SLIDE_RANGES": [[251, 214], [120, 50], [40, 17]],
    "PRI_GROUP_RANGES": [[2709, 2751], [3558, 3602], [4454, 4495]],
    "PRI_JITTER_US": 0.5,
    # PW can also vary independently from pulse to pulse.
    "PW_MODE": "FIXED_VALUE",
    "PW_FIXED_VALUE": 10.0,
    "PW_SINGLE_RANGE": [60.6, 101.8],
    "PW_DISCRETE_VALUES": [101, 151],
    "PW_JITTER_US": 0.1,
    "DOA_RANGE_DEG": [22.5, 30.2],
    # File names receive the radar and signal IDs as a prefix.
    "KEPT_DIR_AND_FILENAME": "data_pulse_loss/KEPT.csv",
    "LOST_DIR_AND_FILENAME": "data_pulse_loss/LOST.csv",
    "ALL_DIR_AND_FILENAME": "data_all/ALL.csv",
    "PLOT_DIR_AND_FILENAME": "figures/visualization.png",
}

COLUMNS = [
    "Radar_ID",
    "Signal_ID",
    "Sample_ID",
    "Pulse_ID_Base",
    "TOA",
    "PW",
    "RF",
    "PRI_Base",
    "DOA",
]

# Each mode reads one parameter field. Ignore inactive mode values.
MODE_FIELDS = {
    "RF": {
        "FIXED_VALUE": "RF_FIXED_VALUE",
        "FIXED_RANGE": "RF_SINGLE_RANGE",
        "AGILE_SINGLE_RANGE": "RF_SINGLE_RANGE",
        "AGILE_MULTI_BAND": "RF_MULTI_BAND",
    },
    "PRI": {
        "FIXED_VALUE": "PRI_FIXED_VALUE",
        "FIXED_RANGE": "PRI_SINGLE_RANGE",
        "STAGGER": "PRI_STAGGER_VALUES",
        "SLIDE": "PRI_SLIDE_RANGES",
        "GROUP_RANGES": "PRI_GROUP_RANGES",
        "JITTER": "PRI_SINGLE_RANGE",
    },
    "PW": {
        "FIXED_VALUE": "PW_FIXED_VALUE",
        "FIXED_RANGE": "PW_SINGLE_RANGE",
        "AGILE_DISCRETE": "PW_DISCRETE_VALUES",
        "AGILE_RANGE": "PW_SINGLE_RANGE",
    },
}


def validate_config(config):
    """Check the active settings before allocating a dataset."""

    def number(value):
        return type(value) in (int, float) and math.isfinite(value)

    def pair(value):
        return isinstance(value, (tuple, list)) and len(value) == 2 and all(map(number, value))

    for key in ("RADAR_ID", "SIGNAL_ID"):
        if type(config[key]) not in (str, int) or not re.fullmatch(
            r"[A-Za-z0-9_-]+", str(config[key])
        ):
            raise ValueError(f"{key} must contain only letters, digits, underscores or hyphens")
    for key in ("N_SAMPLES", "N_PULSES_PER_SAMPLE_BASE"):
        if type(config[key]) is not int or config[key] < 1:
            raise ValueError(f"{key} must be a positive integer")
    group = config["SUB_GROUP_N_RANGE"]
    if not pair(group) or any(type(x) is not int for x in group) or not 1 <= group[0] <= group[1]:
        raise ValueError("SUB_GROUP_N_RANGE must be two ordered positive integers")
    loss = config["PULSE_LOSS_RATE"]
    if not number(loss) or not 0 <= loss <= 1:
        raise ValueError("PULSE_LOSS_RATE must be a probability from 0 to 1")
    if not pair(config["DOA_RANGE_DEG"]):
        raise ValueError("DOA_RANGE_DEG needs two finite endpoints")

    for parameter, fields in MODE_FIELDS.items():
        mode = config[f"{parameter}_MODE"]
        if not isinstance(mode, str) or mode not in fields:
            raise ValueError(f"{parameter}_MODE must be one of {', '.join(fields)}")
        key = fields[mode]
        value = config[key]
        if mode == "FIXED_VALUE":
            values = [value]
        elif mode in ("SLIDE", "GROUP_RANGES", "AGILE_MULTI_BAND"):
            if not isinstance(value, (list, tuple)) or not value or not all(map(pair, value)):
                raise ValueError(f"{key} needs a nonempty list of endpoint pairs")
            if mode == "AGILE_MULTI_BAND" and any(
                type(a) is not int or type(b) is not int or a > b for a, b in value
            ):
                raise ValueError("RF_MULTI_BAND needs ordered integer endpoints")
            values = [endpoint for interval in value for endpoint in interval]
        elif mode in ("AGILE_DISCRETE", "STAGGER"):
            if not isinstance(value, (list, tuple)) or not value:
                raise ValueError(f"{key} needs a nonempty list of values")
            values = value
        else:
            if not pair(value):
                raise ValueError(f"{key} needs two finite endpoints")
            values = value
        jitter_key = "RF_JITTER_MHZ" if parameter == "RF" else f"{parameter}_JITTER_US"
        jitter = config[jitter_key]
        if not number(jitter) or jitter < 0:
            raise ValueError(f"{jitter_key} must be nonnegative")
        if not all(map(number, values)) or min(values) <= jitter:
            raise ValueError(f"All values in {key} must exceed {jitter_key}")


def _group_pri(ranges, previous, rng, choices):
    """Avoid the preceding interval when multiple non-overlapping ranges exist."""
    available = list(ranges)
    if previous is not None and len(ranges) > 1:
        for index, interval in enumerate(ranges):
            if min(interval) - 1e-9 <= previous <= max(interval) + 1e-9:
                available.pop(index)
                break
    low, high = sorted(choices.choice(available))
    return rng.uniform(low, high)


def generate_pdw_data(config, seed=None):
    """Return (kept, lost, all) DataFrames for one radar model and signal type.

    The two local random streams reproduce the original NumPy and Python draws
    for a supplied seed without changing global random state.
    """
    validate_config(config)
    rng = np.random.RandomState(seed)
    choices = random.Random(seed)

    def draw(bounds):
        # Preserve the original direction of descending endpoint pairs.
        start, end = bounds
        return start + (end - start) * rng.random_sample()

    rf_mode, pri_mode, pw_mode = (config[key] for key in ("RF_MODE", "PRI_MODE", "PW_MODE"))

    def next_rf():
        if rf_mode == "FIXED_VALUE":
            return config["RF_FIXED_VALUE"]
        if rf_mode == "AGILE_MULTI_BAND":
            low, high = choices.choice(config["RF_MULTI_BAND"])
            return rng.randint(low, high + 1)
        return draw(config["RF_SINGLE_RANGE"])

    def initial_pri():
        # Keep the initialization draws for SLIDE and JITTER for seed compatibility.
        if pri_mode == "FIXED_VALUE":
            return config["PRI_FIXED_VALUE"]
        if pri_mode == "STAGGER":
            return choices.choice(config["PRI_STAGGER_VALUES"])
        if pri_mode == "GROUP_RANGES":
            return _group_pri(config["PRI_GROUP_RANGES"], None, rng, choices)
        if pri_mode == "SLIDE":
            return draw(choices.choice(config["PRI_SLIDE_RANGES"]))
        return draw(config["PRI_SINGLE_RANGE"])

    records, lost_flags = [], []
    low_n, high_n = config["SUB_GROUP_N_RANGE"]
    count = config["N_PULSES_PER_SAMPLE_BASE"]
    rf_noise = config["RF_JITTER_MHZ"]
    pri_noise = config["PRI_JITTER_US"]
    pw_noise = config["PW_JITTER_US"]

    for sample in range(config["N_SAMPLES"]):
        rf_base = next_rf()
        toa = rng.uniform(0, 1000)
        pri_base = initial_pri()
        pw_base = (
            draw(config["PW_SINGLE_RANGE"])
            if pw_mode == "FIXED_RANGE"
            else config["PW_FIXED_VALUE"]
        )
        pulse = 0
        while pulse < count:
            group_size = rng.randint(low_n, high_n + 1)
            if pulse > 0:
                if rf_mode.startswith("AGILE_"):
                    rf_base = next_rf()
                if pri_mode == "STAGGER":
                    other = [x for x in config["PRI_STAGGER_VALUES"] if x != pri_base]
                    if other:
                        pri_base = rng.choice(other)
                elif pri_mode == "GROUP_RANGES":
                    pri_base = _group_pri(config["PRI_GROUP_RANGES"], pri_base, rng, choices)

            if pri_mode == "SLIDE":
                low, high = sorted(choices.choice(config["PRI_SLIDE_RANGES"]))
                descending = choices.choice([0, 1])

            # The final group may end before its planned length.
            for index in range(min(group_size, count - pulse)):
                if pri_mode == "SLIDE":
                    if group_size == 1:
                        pri_base = rng.uniform(low, high)
                    else:
                        delta = index / (group_size - 1) * (high - low)
                        pri_base = high - delta if descending else low + delta
                elif pri_mode == "JITTER":
                    pri_base = draw(config["PRI_SINGLE_RANGE"])

                toa += pri_base + rng.uniform(-pri_noise, pri_noise)
                if pw_mode == "AGILE_DISCRETE":
                    pw_base = rng.choice(config["PW_DISCRETE_VALUES"])
                elif pw_mode == "AGILE_RANGE":
                    pw_base = draw(config["PW_SINGLE_RANGE"])
                pw = pw_base + rng.uniform(-pw_noise, pw_noise)
                doa = draw(config["DOA_RANGE_DEG"])
                rf = int(np.round(rf_base + rng.uniform(-rf_noise, rf_noise)))

                pulse += 1
                records.append(
                    (
                        config["RADAR_ID"],
                        config["SIGNAL_ID"],
                        sample,
                        pulse,
                        toa,
                        pw,
                        rf,
                        pri_base if pulse > 1 else np.nan,
                        doa,
                    )
                )
                lost_flags.append(rng.random_sample() < config["PULSE_LOSS_RATE"])

    full = pd.DataFrame.from_records(records, columns=COLUMNS)
    lost = np.asarray(lost_flags)
    return full.loc[~lost].reset_index(drop=True), full.loc[lost].reset_index(drop=True), full


def output_paths(config, output_dir="."):
    """Insert the two labels before each configured file name."""
    prefix = f"Radar{config['RADAR_ID']}_Signal{config['SIGNAL_ID']}_"
    paths = {}
    for kind in ("KEPT", "LOST", "ALL", "PLOT"):
        key = f"{kind}_DIR_AND_FILENAME"
        value = config[key]
        if not isinstance(value, str):
            raise ValueError(f"{key} must be a relative file name")
        template = Path(value)
        suffix = ".png" if kind == "PLOT" else ".csv"
        if template.anchor or ".." in template.parts or template.suffix.lower() != suffix:
            raise ValueError(f"{key} must be a relative {suffix} path under the output directory")
        paths[kind] = Path(output_dir) / template.with_name(prefix + template.name)
    if len(set(paths.values())) != len(paths):
        raise ValueError("Each output must have a distinct file name")
    return paths


def save_data(df_kept, df_lost, df_all, config, output_dir="."):
    """Write the CSV files and return the path for the optional figure."""
    paths = output_paths(config, output_dir)
    for kind, data in (("KEPT", df_kept), ("LOST", df_lost), ("ALL", df_all)):
        if kind == "LOST" and data.empty:
            continue
        path = paths[kind]
        path.parent.mkdir(parents=True, exist_ok=True)
        data.to_csv(path, index=False, float_format="%.6f", mode="x")
        print(f"{kind:4}  {len(data):>8,} pulses  {path}")
    return str(paths["PLOT"])


def plot_data(df, config, plot_filename):
    """Plot the first nonempty observed sample and two overall distributions."""
    if df.empty:
        print("Skipping the plot because no pulses were retained.")
        return

    from matplotlib.figure import Figure
    from matplotlib.ticker import MaxNLocator

    observed = df.assign(DTOA=df.groupby("Sample_ID")["TOA"].diff())
    sample_id = observed["Sample_ID"].iloc[0]
    sample = observed[observed["Sample_ID"] == sample_id]
    fig = Figure(figsize=(12, 10), layout="constrained", facecolor="white")
    axes = fig.subplots(3, 2).ravel()
    navy, teal, orange = "#173453", "#007E78", "#BB511D"
    fig.suptitle(
        f"Radar{config['RADAR_ID']} / Signal{config['SIGNAL_ID']}     "
        f"{len(sample):,} retained pulses in sample {sample_id}     "
        f"{len(df):,} across all samples",
        fontsize=16,
        color=navy,
        weight="bold",
    )
    for ax in axes:
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#DFE7ED")
        ax.spines[["right", "top"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color("#B6C6D1")
        ax.tick_params(colors=navy, labelsize=9)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
        ax.ticklabel_format(axis="x", style="plain", useOffset=False)

    panels = [
        ("RF", "Radio frequency", "MHz", teal),
        ("DTOA", "Observed time gap", "µs", orange),
        ("PW", "Pulse width", "µs", navy),
        ("DOA", "Direction of arrival", "°", teal),
    ]
    for ax, (column, title, unit, color) in zip(axes, panels):
        ax.scatter(sample["TOA"], sample[column], s=10, alpha=0.78, color=color, linewidths=0)
        ax.set_title(f"{title} ({unit})", loc="left", weight="bold", color=navy)
        ax.set_xlabel("Time of arrival (µs)")
    for ax, (column, title, unit, color) in zip(axes[4:], [panels[1], panels[0]]):
        values = observed[column].dropna()
        if not values.empty:
            ax.hist(values, bins=min(50, max(1, int(len(values) ** 0.5))), color=color)
        ax.set_title(f"{title} across all samples", loc="left", weight="bold", color=navy)
        ax.set_xlabel(f"{title} ({unit})")
        ax.set_ylabel("Count")
    path = Path(plot_filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        fig.savefig(handle, dpi=150, format="png")
    print(f"Plot  {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, help="JSON overrides for CONFIG")
    parser.add_argument("--seed", type=int, help="Seed for both random streams (0 to 4294967295)")
    parser.add_argument(
        "--output-dir", type=Path, default=Path("."), help="Root for generated files"
    )
    parser.add_argument("--no-plot", action="store_true", help="Write CSV files only")
    args = parser.parse_args()
    config = CONFIG.copy()
    try:
        if args.config:
            overrides = json.loads(args.config.read_text(encoding="utf-8-sig"))
            if not isinstance(overrides, dict):
                raise ValueError("The configuration must be a JSON object")
            unknown = set(overrides) - set(CONFIG)
            if unknown:
                raise ValueError(f"Unknown configuration keys: {', '.join(sorted(unknown))}")
            config.update(overrides)
        validate_config(config)
        for path in output_paths(config, args.output_dir).values():
            if path.exists():
                raise FileExistsError(f"{path} already exists. Choose a new --output-dir.")
        kept, lost, full = generate_pdw_data(config, seed=args.seed)
        plot_path = save_data(kept, lost, full, config, args.output_dir)
        if not args.no_plot:
            plot_data(kept, config, plot_path)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
