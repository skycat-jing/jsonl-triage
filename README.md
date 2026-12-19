# jsonl-triage

A zero-runtime-dependency command-line utility for turning unordered JSON Lines logs into a time-normalized CSV timeline. It accepts common `timestamp`/`severity`/`source`/`message` fields and aliases (`level`, `service`, `msg`).

## Install and run

Requires Python 3.10 or newer.

```sh
python -m pip install .
jsonl-triage events.jsonl > timeline.csv
cat events.jsonl | jsonl-triage --from 2026-12-18T09:00:00Z --to 2026-12-18T10:00:00Z
jsonl-triage events.jsonl --time-field occurred_at
```

Time filters are inclusive. All timestamps are normalized to UTC and rendered with a trailing `Z`; timezone-naive timestamps are interpreted as UTC. Rows are sorted chronologically. Malformed JSON, non-object rows, missing timestamps, invalid time bounds, and reversed ranges produce a concise error and exit code `2`. Empty lines are ignored. The input is never modified.

## Development

```sh
python -m unittest discover -s tests -v
```

MIT License. See `LICENSE`.
