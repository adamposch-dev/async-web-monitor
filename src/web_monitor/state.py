"""Target config loading, state persistence, and diff detection."""

import csv
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path


@dataclass(frozen=True)
class MonitorTarget:
    """Configuration for a monitored web page."""

    id: str
    url: str
    item_selector: str
    title_selector: str
    link_selector: str | None = None
    meta_selector: str | None = None
    limit: int = 20


@dataclass(frozen=True)
class MonitoredItem:
    """Single extracted item from a monitored page."""

    target_id: str
    title: str
    link: str
    meta: str = ""

    @property
    def fingerprint(self) -> str:
        raw = f"{self.target_id}|{self.title}|{self.link}|{self.meta}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


@dataclass(frozen=True)
class DiffResult:
    """Comparison between previous and current snapshots."""

    added: list[MonitoredItem]
    removed: list[MonitoredItem]
    unchanged_count: int


def load_targets(config_path: Path) -> list[MonitorTarget]:
    """Load and validate monitor targets from JSON."""
    raw_items = json.loads(config_path.read_text(encoding="utf-8"))
    if not isinstance(raw_items, list) or not raw_items:
        raise ValueError(f"Expected non-empty JSON list in {config_path}")
    targets: list[MonitorTarget] = []
    for entry in raw_items:
        targets.append(
            MonitorTarget(
                id=entry["id"],
                url=entry["url"],
                item_selector=entry["item_selector"],
                title_selector=entry["title_selector"],
                link_selector=entry.get("link_selector"),
                meta_selector=entry.get("meta_selector"),
                limit=int(entry.get("limit", 20)),
            )
        )
    return targets


def load_state(state_path: Path) -> dict[str, list[MonitoredItem]]:
    """Load previous snapshots keyed by target_id."""
    if not state_path.exists():
        return {}
    raw = json.loads(state_path.read_text(encoding="utf-8"))
    return {
        target_id: [MonitoredItem(**item) for item in items]
        for target_id, items in raw.items()
    }


def save_state(state_path: Path, state: dict[str, list[MonitoredItem]]) -> None:
    """Persist current snapshots atomically."""
    state_path.parent.mkdir(parents=True, exist_ok=True)
    serializable = {
        target_id: [asdict(item) for item in items]
        for target_id, items in state.items()
    }
    state_path.write_text(json.dumps(serializable, indent=2, ensure_ascii=False), encoding="utf-8")


def diff_snapshots(
    previous: list[MonitoredItem],
    current: list[MonitoredItem],
) -> DiffResult:
    """Return items added or removed since the previous snapshot."""
    prev_map = {item.fingerprint: item for item in previous}
    curr_map = {item.fingerprint: item for item in current}

    added = [item for fp, item in curr_map.items() if fp not in prev_map]
    removed = [item for fp, item in prev_map.items() if fp not in curr_map]
    unchanged_count = sum(1 for fp in curr_map if fp in prev_map)
    return DiffResult(added=added, removed=removed, unchanged_count=unchanged_count)


def export_items_csv(items: list[MonitoredItem], csv_path: Path) -> Path:
    """Write monitored items to a UTF-8 BOM CSV file."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["target_id", "title", "link", "meta", "fingerprint"])
        writer.writeheader()
        for item in items:
            row = asdict(item)
            row["fingerprint"] = item.fingerprint
            writer.writerow(row)
    return csv_path
