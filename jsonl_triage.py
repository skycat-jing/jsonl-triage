from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, TextIO

@dataclass(frozen=True)
class Event:
    timestamp: datetime
    severity: str
    source: str
    message: str


def parse_timestamp(value: object, *, line_no: int) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"line {line_no}: timestamp must be a non-empty string")
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"line {line_no}: invalid ISO-8601 timestamp") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def load_events(stream: Iterable[str], *, time_field: str = "timestamp") -> list[Event]:
    events = []
    for line_no, raw in enumerate(stream, 1):
        if not raw.strip():
            continue
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {line_no}: invalid JSON") from exc
        if not isinstance(obj, dict):
            raise ValueError(f"line {line_no}: each JSONL row must be an object")
        timestamp = parse_timestamp(obj.get(time_field), line_no=line_no)
        severity = str(obj.get("severity", obj.get("level", "")))
        source = str(obj.get("source", obj.get("service", "")))
        message = str(obj.get("message", obj.get("msg", "")))
        events.append(Event(timestamp, severity, source, message))
    return events


def parse_bound(value: str | None, *, option: str) -> datetime | None:
    if value is None:
        return None
    try:
        return parse_timestamp(value, line_no=0)
    except ValueError as exc:
        raise ValueError(f"{option}: {exc.args[0].split(': ', 1)[-1]}") from exc


def select_events(events: Iterable[Event], *, start: datetime | None = None, end: datetime | None = None) -> list[Event]:
    if start and end and start > end:
        raise ValueError("--from must not be later than --to")
    selected = [e for e in events if (start is None or e.timestamp >= start) and (end is None or e.timestamp <= end)]
    return sorted(selected, key=lambda e: e.timestamp)


def write_csv(events: Iterable[Event], out: TextIO) -> None:
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["timestamp", "severity", "source", "message"])
    for event in events:
        writer.writerow([event.timestamp.isoformat(timespec="seconds").replace("+00:00", "Z"), event.severity, event.source, event.message])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sort and filter JSONL events into a UTC CSV timeline.")
    parser.add_argument("input", nargs="?", default="-", help="JSONL file, or - for stdin")
    parser.add_argument("--time-field", default="timestamp", help="field containing ISO-8601 time")
    parser.add_argument("--from", dest="start", help="inclusive ISO-8601 lower bound")
    parser.add_argument("--to", dest="end", help="inclusive ISO-8601 upper bound")
    args = parser.parse_args(argv)
    try:
        start = parse_bound(args.start, option="--from")
        end = parse_bound(args.end, option="--to")
        if args.input == "-":
            events = load_events(sys.stdin, time_field=args.time_field)
        else:
            with Path(args.input).open(encoding="utf-8") as stream:
                events = load_events(stream, time_field=args.time_field)
        write_csv(select_events(events, start=start, end=end), sys.stdout)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"jsonl-triage: {exc}", file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
