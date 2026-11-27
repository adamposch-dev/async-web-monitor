"""Unit tests for config loading, snapshot diffing, state persistence, and CSV export."""

import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from web_monitor.state import (
    MonitoredItem,
    diff_snapshots,
    export_items_csv,
    load_state,
    load_targets,
    save_state,
)


class TestWebMonitor(unittest.TestCase):
    def test_diff_detects_added_and_price_changes(self) -> None:
        prev = [
            MonitoredItem("shop", "Item A", "https://ex.com/a", "EUR 100"),
            MonitoredItem("shop", "Item B", "https://ex.com/b", "EUR 200"),
        ]
        curr = [
            MonitoredItem("shop", "Item A", "https://ex.com/a", "EUR 90"),
            MonitoredItem("shop", "Item B", "https://ex.com/b", "EUR 200"),
            MonitoredItem("shop", "Item C", "https://ex.com/c", "EUR 300"),
        ]
        diff = diff_snapshots(prev, curr)
        self.assertEqual(diff.unchanged_count, 1)
        self.assertEqual(len(diff.added), 2)
        self.assertEqual(len(diff.removed), 1)

    def test_state_roundtrip_and_csv_export(self) -> None:
        item = MonitoredItem("news", "Headline 1", "https://ex.com/1", "today")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            state_file = tmp_path / "data" / "state.json"
            save_state(state_file, {"news": [item]})
            loaded = load_state(state_file)
            self.assertEqual(loaded["news"], [item])

            csv_file = export_items_csv([item], tmp_path / "out.csv")
            with csv_file.open("r", encoding="utf-8-sig") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["title"], "Headline 1")

    def test_load_targets_validates_non_empty_list(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "targets.json"
            cfg.write_text(
                json.dumps([{"id": "t1", "url": "https://ex.com", "item_selector": ".row", "title_selector": "a"}]),
                encoding="utf-8",
            )
            targets = load_targets(cfg)
            self.assertEqual(len(targets), 1)
            self.assertEqual(targets[0].id, "t1")


if __name__ == "__main__":
    unittest.main()
