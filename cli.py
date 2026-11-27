"""CLI entry point for async-web-monitor."""

import argparse
import asyncio
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from web_monitor.scraper import scrape_all_targets, send_webhook_alert
from web_monitor.state import (
    MonitoredItem,
    diff_snapshots,
    export_items_csv,
    load_state,
    load_targets,
    save_state,
)


def cmd_demo(output_dir: Path) -> None:
    previous = [
        MonitoredItem(target_id="demo-shop", title="ThinkPad T14 Gen 3", link="https://example.com/1", meta="EUR 490"),
        MonitoredItem(target_id="demo-shop", title="Dell Latitude 5430", link="https://example.com/2", meta="EUR 450"),
    ]
    current = [
        MonitoredItem(target_id="demo-shop", title="ThinkPad T14 Gen 3", link="https://example.com/1", meta="EUR 460"),
        MonitoredItem(target_id="demo-shop", title="Dell Latitude 5430", link="https://example.com/2", meta="EUR 450"),
        MonitoredItem(target_id="demo-shop", title="MacBook Air M2", link="https://example.com/3", meta="EUR 790"),
    ]
    diff = diff_snapshots(previous, current)
    csv_path = export_items_csv(current, output_dir / "demo_snapshot.csv")
    print(f"Demo diff -> added/changed: {len(diff.added)}, removed: {len(diff.removed)}, unchanged: {diff.unchanged_count}")
    for item in diff.added:
        print(f"  + {item.title} [{item.meta}]")
    print(f"Exported CSV: {csv_path}")


async def run_once(
    targets_path: Path,
    state_path: Path,
    output_dir: Path,
    concurrency: int,
    webhook_url: str,
) -> None:
    targets = load_targets(targets_path)
    prev_state = load_state(state_path)
    curr_state = await scrape_all_targets(targets, max_concurrency=concurrency)

    all_items: list[MonitoredItem] = []
    for target_id, items in curr_state.items():
        diff = diff_snapshots(prev_state.get(target_id, []), items)
        print(
            f"[{target_id}] total={len(items)} added={len(diff.added)} "
            f"removed={len(diff.removed)} unchanged={diff.unchanged_count}"
        )
        if diff.added and webhook_url:
            send_webhook_alert(webhook_url, target_id, diff.added)
        all_items.extend(items)

    save_state(state_path, curr_state)
    csv_path = export_items_csv(all_items, output_dir / "latest_snapshot.csv")
    print(f"Saved state -> {state_path} | CSV -> {csv_path}")


async def cmd_run(args: argparse.Namespace) -> None:
    webhook_url = os.getenv("WEBHOOK_URL", "")
    while True:
        await run_once(
            args.targets,
            args.state,
            args.out,
            args.concurrency,
            webhook_url,
        )
        if not args.watch:
            break
        await asyncio.sleep(args.interval)


def main() -> None:
    parser = argparse.ArgumentParser(description="Asynchronous Playwright Web Change Monitor")
    sub = parser.add_subparsers(dest="command", required=True)

    p_demo = sub.add_parser("demo", help="Run change detection & CSV export on sample data")
    p_demo.add_argument("--out", type=Path, default=Path("output"))

    p_run = sub.add_parser("run", help="Scrape configured targets and track changes")
    p_run.add_argument("--targets", type=Path, default=Path(os.getenv("TARGETS_FILE", "targets.example.json")))
    p_run.add_argument("--state", type=Path, default=Path(os.getenv("STATE_FILE", "data/state.json")))
    p_run.add_argument("--out", type=Path, default=Path(os.getenv("EXPORT_DIR", "output")))
    p_run.add_argument("--concurrency", type=int, default=int(os.getenv("MAX_CONCURRENCY", "3")))
    p_run.add_argument("--watch", action="store_true", help="Continuously poll every --interval seconds")
    p_run.add_argument("--interval", type=int, default=int(os.getenv("CHECK_INTERVAL_SECONDS", "3600")))

    args = parser.parse_args()
    if args.command == "demo":
        cmd_demo(args.out)
    elif args.command == "run":
        asyncio.run(cmd_run(args))


if __name__ == "__main__":
    main()
