#!/usr/bin/env python3
"""Deterministic host-side prototype for a 16-step Via resource bank.

This is not a Starling Via firmware image or an upstream resource converter.
It defines reviewable bank data and clock/reset behavior before the installed
personality and its actual resource format are identified.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

SCHEMA = 'firmware.via-resource-bank.prototype.v0'
STEP_COUNT = 16


def default_bank():
    """Sparse gates with an asymmetric three-accent phrase."""
    gates = {0, 3, 6, 10, 12, 15}
    accents = {0: 3, 6: 2, 12: 1}
    return {
        'schema': SCHEMA,
        'name': 'Sparse asymmetric review bank',
        'steps': [
            {'gate': index in gates, 'accent': accents.get(index, 0)}
            for index in range(STEP_COUNT)
        ],
    }


def validate_bank(bank):
    """Return every schema violation instead of stopping at the first one."""
    problems = []
    if not isinstance(bank, dict):
        return ['Bank must be a JSON object.']
    if set(bank) != {'schema', 'name', 'steps'}:
        problems.append('Bank keys must be exactly schema, name, and steps.')
    if bank.get('schema') != SCHEMA:
        problems.append(f'Schema must be {SCHEMA}.')
    name = bank.get('name')
    if not isinstance(name, str) or not 1 <= len(name) <= 64:
        problems.append('Name must contain 1 to 64 characters.')
    steps = bank.get('steps')
    if not isinstance(steps, list) or len(steps) != STEP_COUNT:
        problems.append(f'Steps must be an array of {STEP_COUNT} entries.')
        return problems
    for index, step in enumerate(steps):
        prefix = f'Step {index}'
        if not isinstance(step, dict) or set(step) != {'gate', 'accent'}:
            problems.append(f'{prefix} must have exactly gate and accent fields.')
            continue
        if not isinstance(step['gate'], bool):
            problems.append(f'{prefix} gate must be boolean.')
        accent = step['accent']
        if isinstance(accent, bool) or not isinstance(accent, int) or not 0 <= accent <= 3:
            problems.append(f'{prefix} accent must be an integer from 0 to 3.')
    return problems


def canonical_bytes(bank):
    problems = validate_bank(bank)
    if problems:
        raise ValueError('\n'.join(problems))
    return (json.dumps(bank, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode('utf-8')


def digest(bank):
    return hashlib.sha256(canonical_bytes(bank)).hexdigest()


def render(events, bank):
    """Render sampled logic events with reset priority and deterministic restart.

    Each event is an object with boolean ``clock`` and ``reset`` fields. Reset
    clears the outputs and arms step zero. A simultaneous clock is ignored.
    With no reset, the first clock also starts at step zero. Every later clock
    advances by one step, wrapping after step fifteen. Between clocks the last
    gate and accent are held, making the sampled behavior explicit.
    """
    problems = validate_bank(bank)
    if problems:
        raise ValueError('\n'.join(problems))
    rows = []
    step = None
    for tick, event in enumerate(events):
        if not isinstance(event, dict) or set(event) != {'clock', 'reset'}:
            raise ValueError(f'Event {tick} must have exactly clock and reset fields.')
        clock, reset = event['clock'], event['reset']
        if not isinstance(clock, bool) or not isinstance(reset, bool):
            raise ValueError(f'Event {tick} clock and reset must be boolean.')
        if reset:
            step = None
        elif clock:
            step = 0 if step is None else (step + 1) % STEP_COUNT
        current = bank['steps'][step] if step is not None else {'gate': False, 'accent': 0}
        rows.append({
            'tick': tick,
            'reset': int(reset),
            'clock': int(clock),
            'step': '' if step is None else step,
            'gate': int(current['gate']),
            'accent': current['accent'],
        })
    return rows


def load_bank(path):
    bank = json.loads(Path(path).read_text(encoding='utf-8'))
    problems = validate_bank(bank)
    if problems:
        raise ValueError('\n'.join(problems))
    return bank


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest='command', required=True)
    generate = subparsers.add_parser('generate', help='write the deterministic review bank')
    generate.add_argument('output', type=Path)
    verify = subparsers.add_parser('verify', help='validate a bank and print its canonical SHA-256')
    verify.add_argument('bank', type=Path)
    render_parser = subparsers.add_parser('render', help='render sampled clock/reset events to CSV')
    render_parser.add_argument('bank', type=Path)
    render_parser.add_argument('events', type=Path)
    render_parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.command == 'generate':
        args.output.write_bytes(canonical_bytes(default_bank()))
        print(digest(default_bank()))
    elif args.command == 'verify':
        print(digest(load_bank(args.bank)))
    else:
        events = json.loads(args.events.read_text(encoding='utf-8'))
        if not isinstance(events, list):
            raise ValueError('Events must be a JSON array.')
        rows = render(events, load_bank(args.bank))
        with args.output.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=['tick', 'reset', 'clock', 'step', 'gate', 'accent'])
            writer.writeheader()
            writer.writerows(rows)
        print(f'Rendered {len(rows)} ticks to {args.output}')


if __name__ == '__main__':
    main()
