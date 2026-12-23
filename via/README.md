# Starling Via resource-bank prototype

Status: **host-side design prototype only**. This directory does not contain a Via firmware image, an upstream resource-format converter, a Rack plugin, or a flashable artifact. The installed board, personality, expander, and resource format must be identified before hardware or Rack loading is attempted.

## Deterministic review bank

`resource_bank.py` uses only the Python standard library. It defines a versioned 16-step JSON bank with boolean gates and four accent levels, canonical serialization, SHA-256 identification, schema validation, and sampled clock/reset traces.

```sh
python via/resource_bank.py generate /tmp/via-bank.json
python via/resource_bank.py verify /tmp/via-bank.json
python -m unittest discover -s via/tests -v
```

To render a trace, supply a JSON array such as
`[{"clock": true, "reset": false}, {"clock": false, "reset": true}]`:

```sh
python via/resource_bank.py render /tmp/via-bank.json /tmp/events.json /tmp/trace.csv
```

The CSV records every sampled tick, including held output between clocks. Reset clears gate and accent and arms step zero. Reset wins over a simultaneous clock. The next clock starts at step zero; subsequent clocks advance and wrap after step fifteen. This is a proposed review contract, not a claim about stock Via behavior.

## Proposed control map

This map is a design input for the development plate, not a verified board map.

| Control | Prototype meaning | Verification required |
| --- | --- | --- |
| Main logic input | Clock | Actual input threshold and sampled polarity |
| Auxiliary logic input, if fitted | Reset with priority over clock | Expander presence and input mapping |
| Parameter knob 1 | Bank or pattern selection | Upstream personality and resource format |
| Parameter knob 2 | Accent depth | Safe output range and calibration |
| Parameter knob 3 | Gate length | Timer resolution and output circuit |
| Touch control | Manual reset when auxiliary reset is unavailable | Debounce and mode behavior |
| Existing analog A/B path | Unchanged | No arbitrary audio routing assumed |

## Rack audition prototype

The immediate Rack prototype is the CSV trace plus an A/B listening protocol in the matching stock Via personality:

1. Record the upstream Rack and hardware source revisions and the installed personality.
2. Audition the unmodified stock bank and save the patch and preset.
3. Compare the stock result with the proposed gate/accent phrase at several clock rates.
4. Check reset alone, clock alone, simultaneous reset and clock, clock cessation, and restart.
5. Only after the actual resource format is confirmed, write a separate converter and validate its output with the upstream tools. Do not rename this prototype JSON as a Via resource.

A successful host test or Rack audition does not establish analog output scaling, latency, jitter, calibration retention, or hardware safety.

## Calibration and stock-restore runbook

No hardware writing is authorized by this prototype. Before any later firmware experiment:

1. Identify the exact processing board, revision, personality, expander, firmware, and bootloader in `docs/HARDWARE_INVENTORY.md`.
2. Using the currently verified Starling documentation for that unit, back up the stock image, presets, and calibration data. Record file locations and SHA-256 hashes outside the public repository if they are unit-specific.
3. Reproduce an unmodified upstream build and confirm the installation and recovery route before creating a modified image.
4. Keep the stock backup unchanged. Record which storage areas a custom image preserves or replaces; Viaflash's local-firmware path must not be assumed to preserve presets or calibration.
5. To restore, disconnect external signals, use the verified recovery route for the exact board, restore the stock image and then the backed-up presets/calibration as required, and perform the upstream stock self-check before reconnecting the rack.

If the stock backup, calibration procedure, or recovery route is unavailable, stop. Do not flash this repository's contents.
