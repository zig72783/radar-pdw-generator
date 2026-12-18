"""Run from the project root with python -m unittest discover -s tests -v."""

import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "pdw_generator.py"
COLUMNS = "Radar_ID Signal_ID Sample_ID Pulse_ID_Base TOA PW RF PRI_Base DOA".split()


def generate(**changes):
    from pdw_generator import CONFIG, generate_pdw_data

    settings = dict(
        CONFIG,
        N_SAMPLES=2,
        N_PULSES_PER_SAMPLE_BASE=12,
        SUB_GROUP_N_RANGE=[3, 3],
        PULSE_LOSS_RATE=0.4,
    )
    settings.update(changes)
    return generate_pdw_data(settings, seed=7)


class GenerationTests(unittest.TestCase):
    def test_profile_ids_map_to_csv_columns_and_file_names(self):
        from pdw_generator import CONFIG, output_paths

        config = dict(CONFIG, RADAR_ID="2", SIGNAL_ID="4_1")
        paths = output_paths(config)
        self.assertEqual(paths["ALL"], Path("data_all/Radar2_Signal4_1_ALL.csv"))
        self.assertEqual(paths["KEPT"], Path("data_pulse_loss/Radar2_Signal4_1_KEPT.csv"))
        self.assertEqual(paths["LOST"], Path("data_pulse_loss/Radar2_Signal4_1_LOST.csv"))
        self.assertEqual(paths["PLOT"], Path("figures/Radar2_Signal4_1_visualization.png"))
        for frame in generate(RADAR_ID="2", SIGNAL_ID="4_1"):
            self.assertEqual(frame.columns.tolist(), COLUMNS)
            self.assertEqual(set(frame.Radar_ID), {"2"})
            self.assertEqual(set(frame.Signal_ID), {"4_1"})

    def test_original_six_pulse_sample_and_loss_mask(self):
        # Reference rows from the original simulator with both random seeds set to 7.
        kept, lost, full = generate(
            N_SAMPLES=1,
            N_PULSES_PER_SAMPLE_BASE=6,
            SUB_GROUP_N_RANGE=[2, 2],
            RF_MODE="FIXED_VALUE",
            RF_FIXED_VALUE=9700,
            RF_JITTER_MHZ=5,
        )
        self.assertEqual(full.columns.tolist(), COLUMNS)
        self.assertEqual(kept.Pulse_ID_Base.tolist(), [5])
        self.assertEqual(lost.Pulse_ID_Base.tolist(), [1, 2, 3, 4, 6])
        self.assertEqual(full.RF.tolist(), [9700, 9699, 9704, 9704, 9697, 9703])
        np.testing.assert_allclose(
            full.TOA,
            [8276.425840, 18131.830057, 27795.701513, 34416.805186, 41789.017060, 50631.967587],
            rtol=0,
            atol=0.000001,
        )

    def test_distinct_samples_and_exact_partition(self):
        kept, lost, full = generate(RADAR_ID="02", SIGNAL_ID="4_1")
        self.assertEqual(set(full.Radar_ID), {"02"})
        self.assertEqual(set(full.Signal_ID), {"4_1"})
        self.assertEqual(full.Sample_ID.tolist(), [0] * 12 + [1] * 12)
        self.assertEqual(full.Pulse_ID_Base.tolist(), list(range(1, 13)) * 2)
        self.assertEqual(full.PRI_Base.isna().tolist(), full.Pulse_ID_Base.eq(1).tolist())
        self.assertTrue((full.groupby("Sample_ID").TOA.diff().dropna() > 0).all())
        union = pd.concat([kept, lost]).sort_values(["Sample_ID", "Pulse_ID_Base"])
        pd.testing.assert_frame_equal(union.reset_index(drop=True), full)

    def test_constant_interval_uses_time_units_and_zero_loss(self):
        kept, lost, full = generate(
            PRI_MODE="FIXED_VALUE", PRI_FIXED_VALUE=90, PRI_JITTER_US=0, PULSE_LOSS_RATE=0
        )
        self.assertTrue(lost.empty)
        pd.testing.assert_frame_equal(kept, full)
        np.testing.assert_allclose(full.groupby("Sample_ID").TOA.diff().dropna(), 90)

    def test_sample_fixed_ranges_are_drawn_once(self):
        _, _, full = generate(
            RF_MODE="FIXED_RANGE",
            PW_MODE="FIXED_RANGE",
            PRI_MODE="FIXED_RANGE",
            RF_JITTER_MHZ=0,
            PW_JITTER_US=0,
        )
        for name in ("RF", "PW", "PRI_Base"):
            self.assertEqual(full.groupby("Sample_ID")[name].nunique().tolist(), [1, 1])

    def test_agile_rf_and_stagger_change_by_group(self):
        _, _, full = generate(
            RF_MODE="AGILE_SINGLE_RANGE",
            RF_SINGLE_RANGE=[800, 900],
            RF_JITTER_MHZ=0,
            PRI_MODE="STAGGER",
            PRI_STAGGER_VALUES=[50, 100],
            PW_MODE="AGILE_DISCRETE",
            PW_DISCRETE_VALUES=[2, 4],
            PW_JITTER_US=0,
        )
        self.assertTrue(full.RF.between(800, 900).all())
        self.assertTrue(full.PW.isin([2, 4]).all())
        for _, sample in full.groupby("Sample_ID"):
            self.assertTrue((np.diff(sample.RF.to_numpy().reshape(-1, 3)) == 0).all())
            pri = sample.PRI_Base.bfill().to_numpy().reshape(-1, 3)
            self.assertTrue((np.diff(pri) == 0).all())
            self.assertTrue((np.abs(np.diff(pri[:, 0])) == 50).all())

    def test_multiband_and_slide_include_first_group(self):
        _, _, full = generate(
            RF_MODE="AGILE_MULTI_BAND",
            RF_MULTI_BAND=[[100, 110], [300, 310]],
            RF_JITTER_MHZ=0,
            PRI_MODE="SLIDE",
            PRI_SLIDE_RANGES=[[60, 30]],
            PW_MODE="AGILE_RANGE",
            PW_SINGLE_RANGE=[1, 3],
            PW_JITTER_US=0,
        )
        self.assertTrue((full.RF.between(100, 110) | full.RF.between(300, 310)).all())
        self.assertTrue(full.PW.between(1, 3).all())
        for _, sample in full.groupby("Sample_ID"):
            pri = sample.PRI_Base.to_numpy().reshape(-1, 3)
            np.testing.assert_allclose(pri[:, 1], 45)
            self.assertTrue(np.isin(pri[:, 2], [30, 60]).all())

    def test_group_ranges_switch_and_repeat_with_the_same_seed(self):
        options = dict(PRI_MODE="GROUP_RANGES", PRI_GROUP_RANGES=[[60, 50], [100, 115]])
        _, _, full = generate(**options)
        pd.testing.assert_frame_equal(full, generate(**options)[2])
        for _, sample in full.groupby("Sample_ID"):
            pri = sample.PRI_Base.to_numpy()[1::3]
            self.assertTrue(((pri[:-1] < 80) != (pri[1:] < 80)).all())

    def test_invalid_configuration_fails_before_simulation(self):
        for change in (
            dict(PRI_MODE="SLID"),
            dict(PULSE_LOSS_RATE=1.01),
            dict(N_SAMPLES=0),
            dict(SUB_GROUP_N_RANGE=[4, 2]),
            dict(PRI_MODE="STAGGER", PRI_STAGGER_VALUES=[]),
            dict(PW_MODE="FIXED_VALUE", PW_FIXED_VALUE=0),
            dict(RADAR_ID="../out"),
            dict(PRI_MODE="JITTER", PRI_SINGLE_RANGE=[1, 2], PRI_JITTER_US=1.5),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                generate(**change)


class CommandTests(unittest.TestCase):
    def run_cli(self, folder, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--output-dir", str(folder), "--seed", "42", *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )

    def test_demo_writes_labeled_files_and_plot_without_overwriting(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            args = ("--config", "examples/demo.json")
            run = self.run_cli(path, *args)
            self.assertEqual(run.returncode, 0, run.stderr)
            full = path / "data_all/Radar01_SignalA_ALL.csv"
            with full.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.reader(handle))
            self.assertEqual(rows[0], COLUMNS)
            self.assertEqual(len(rows), 601)
            self.assertEqual(rows[1][:4], ["01", "A", "0", "1"])
            self.assertEqual(rows[1][7], "")
            for suffix in ("KEPT", "LOST"):
                self.assertTrue((path / f"data_pulse_loss/Radar01_SignalA_{suffix}.csv").is_file())
            plot = path / "figures/Radar01_SignalA_visualization.png"
            self.assertEqual(plot.read_bytes()[:8], bytes.fromhex("89504e470d0a1a0a"))
            full.write_text("preserve me", encoding="utf-8")
            self.assertNotEqual(self.run_cli(path, *args).returncode, 0)
            self.assertEqual(full.read_text(encoding="utf-8"), "preserve me")

    def test_empty_subsets_and_no_plot(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "local.json"
            for rate in (0, 1):
                dest = Path(tmp) / str(rate)
                config.write_text(
                    json.dumps(dict(N_SAMPLES=1, N_PULSES_PER_SAMPLE_BASE=5, PULSE_LOSS_RATE=rate)),
                    encoding="utf-8",
                )
                run = self.run_cli(dest, "--config", str(config), "--no-plot")
                self.assertEqual(run.returncode, 0, run.stderr)
                kept = pd.read_csv(dest / "data_pulse_loss/Radar1_Signal1_KEPT.csv")
                self.assertEqual(len(kept), 5 * (1 - rate))
                self.assertEqual(
                    (dest / "data_pulse_loss/Radar1_Signal1_LOST.csv").exists(), bool(rate)
                )
                self.assertFalse((dest / "figures").exists())

    def test_misspelled_config_key_does_not_fall_back_silently(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "bad.json"
            config.write_text('{"N_SAMPLE": 2}', encoding="utf-8")
            run = self.run_cli(tmp, "--config", str(config), "--no-plot")
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("N_SAMPLE", run.stderr)
            self.assertFalse(list(Path(tmp).rglob("*.csv")))


if __name__ == "__main__":
    unittest.main()
