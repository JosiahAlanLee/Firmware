import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from via import resource_bank


class BankTests(unittest.TestCase):
    def test_default_bank_is_valid_and_deterministic(self):
        first = resource_bank.default_bank()
        second = resource_bank.default_bank()
        self.assertEqual([], resource_bank.validate_bank(first))
        self.assertEqual(resource_bank.canonical_bytes(first), resource_bank.canonical_bytes(second))
        self.assertEqual(64, len(resource_bank.digest(first)))

    def test_rejects_wrong_step_count(self):
        bank = resource_bank.default_bank()
        bank['steps'].pop()
        self.assertTrue(any('16 entries' in problem for problem in resource_bank.validate_bank(bank)))

    def test_rejects_boolean_accent_and_out_of_range_accent(self):
        for accent in (True, 4, -1, 1.5):
            with self.subTest(accent=accent):
                bank = resource_bank.default_bank()
                bank['steps'][0]['accent'] = accent
                self.assertTrue(any('accent' in problem for problem in resource_bank.validate_bank(bank)))

    def test_rejects_unknown_fields(self):
        bank = resource_bank.default_bank()
        bank['steps'][0]['probability'] = 0.5
        self.assertTrue(any('exactly gate and accent' in problem for problem in resource_bank.validate_bank(bank)))


class RenderTests(unittest.TestCase):
    def test_reset_wins_over_simultaneous_clock(self):
        events = [
            {'clock': True, 'reset': False},
            {'clock': True, 'reset': False},
            {'clock': True, 'reset': True},
            {'clock': False, 'reset': False},
        ]
        rows = resource_bank.render(events, resource_bank.default_bank())
        self.assertEqual([0, 1, '', ''], [row['step'] for row in rows])
        self.assertEqual([0, 0], [row['gate'] for row in rows[2:]])

    def test_restart_and_wrap_are_deterministic(self):
        events = [{'clock': True, 'reset': False} for _ in range(18)]
        events.append({'clock': True, 'reset': True})
        events.append({'clock': True, 'reset': False})
        rows = resource_bank.render(events, resource_bank.default_bank())
        self.assertEqual(list(range(16)) + [0, 1, '', 0], [row['step'] for row in rows])
        self.assertEqual(rows[0]['gate'], rows[19]['gate'])

    def test_output_holds_between_clocks(self):
        events = [
            {'clock': True, 'reset': False},
            {'clock': False, 'reset': False},
            {'clock': False, 'reset': False},
        ]
        rows = resource_bank.render(events, resource_bank.default_bank())
        self.assertEqual([0, 0, 0], [row['step'] for row in rows])
        self.assertEqual([1, 1, 1], [row['gate'] for row in rows])
        self.assertEqual([3, 3, 3], [row['accent'] for row in rows])

    def test_rejects_invalid_event(self):
        with self.assertRaises(ValueError):
            resource_bank.render([{'clock': True}], resource_bank.default_bank())


class CommandTests(unittest.TestCase):
    def test_generate_verify_and_render_csv(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            bank = root / 'bank.json'
            events = root / 'events.json'
            output = root / 'trace.csv'
            script = ROOT / 'via' / 'resource_bank.py'
            generated = subprocess.run(
                [sys.executable, str(script), 'generate', str(bank)],
                check=True, capture_output=True, text=True,
            ).stdout.strip()
            verified = subprocess.run(
                [sys.executable, str(script), 'verify', str(bank)],
                check=True, capture_output=True, text=True,
            ).stdout.strip()
            self.assertEqual(generated, verified)
            events.write_text(json.dumps([{'clock': True, 'reset': False}]))
            subprocess.run(
                [sys.executable, str(script), 'render', str(bank), str(events), str(output)],
                check=True, capture_output=True, text=True,
            )
            with output.open(newline='') as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual('0', rows[0]['step'])
            self.assertEqual('1', rows[0]['gate'])


if __name__ == '__main__':
    unittest.main()
