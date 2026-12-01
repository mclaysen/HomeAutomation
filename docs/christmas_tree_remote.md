# Costco Christmas Tree – 433 MHz Remote Decoding & Transmit

Goal: decode the tree's 433 MHz remote, then replay/generate those signals from the Raspberry Pi
using a 433 MHz transmitter module so the tree can be controlled from home automation (e.g. MQTT).

## Status

- [ ] Capture raw signals for every button
- [x] Identify modulation and frame structure – OOK PPM, 32 bits (flex decoder working)
- [x] Decode fields (address/ID vs. command) – address `0x80`, 14 commands seen
- [x] Map each command byte to its button (13 from capture order, `0x22` inferred)
- [x] Record pulse timings (short/long/gap/sync) for transmit – see "Raw pulse captures"
- [ ] Verify replay with transmitter
- [ ] Wire transmitter to Pi
- [ ] Write Pi transmit script/service
- [ ] Integrate with MQTT / Home Assistant

## Hardware

| Item               | Details                                                                                                        |
| ------------------ | -------------------------------------------------------------------------------------------------------------- |
| Tree               | Costco 7.5' Pre-Lit Radiant Micro LED with Twinkle Artificial Christmas Tree; item 1739980, model TG76P4826DD7 |
| Remote             | 433.895 MHz (FCC listing), model: PDT-015-14 (053/056), FCC ID: 2A62O-PDT015TS                                 |
| Receiver (capture) | RTL-SDR dongle (already used with `rtl_433`, see [README](../README.md))                                       |
| Transmitter        | 433 MHz OOK/ASK TX module on Pi (model: _TBD_)                                                                 |
| Pi GPIO for TX     | _TBD_ (e.g. BCM 17)                                                                                            |

Transmitter wiring (typical ASK module):

| TX module pin | Pi pin                            |
| ------------- | --------------------------------- |
| VCC           | 5V (or 3.3V, depending on module) |
| GND           | GND                               |
| DATA          | GPIO _TBD_                        |

> Add a ~17 cm (quarter-wave) wire antenna to the module for decent range.

## Remote buttons

The remote has 14 buttons: 11 lighting functions, sleep, power (on/off toggle),
and brightness change (one button that cycles levels).
All 14 are captured; see "Decoded codes" below for the command for each.

## Tree functions

Use the following mappings for the tree's function names and captured button
labels. None has been verified by transmitter replay.

| Tree function               | Command | Captured button label        |
| --------------------------- | ------- | ---------------------------- |
| Combination                 | `0x22`  | Combination                  |
| Clear Steady                | `0xff`  | White steady                 |
| Color Steady                | `0xee`  | Multi-color steady           |
| Clear Twinkling             | `0xaa`  | White twinkle                |
| Color Twinkling             | `0x99`  | Multi-color twinkle          |
| Clear Fading                | `0x66`  | White pulse                  |
| Color Fading                | `0x55`  | Multi-color pulse            |
| Clear / Color Alternating   | `0xdd`  | Multi-color + white mix      |
| Clear / Color Fast Blinking | `0x88`  | Multi-color + white mix fast |
| Clear / Color Slow Blinking | `0x11`  | Multi-color + white mix slow |
| Clear / Color Fading        | `0x44`  | Multi-color + white pulse    |

Five brightness levels are available for Clear Steady, Color Steady, and
Clear / Color Alternating. The brightness button is `0xcc`, sleep is `0x77`,
and the power toggle is `0xbb` based on capture order. The `0x22` combination
mapping is inferred by elimination; the fading, alternating, and blinking
mappings also depend on interpreting the captured labels.

## Capturing signals

### 1. Find frequency and modulation

```bash
# Print pulse analysis (modulation guess, short/long/gap timings, repeats)
rtl_433 -f 433.92M -s 250k -A
```

### 2. Save raw captures

```bash
# Save only signals a decoder matched (use the flex decoder from step 4 so only remote presses are saved)
rtl_433 -f 433.895M -s 250k -R 0 -X 'n=tree_remote,m=OOK_PPM,s=522,l=1577,g=2500,r=3500,t=250,bits=32' -S known

# Save a raw capture of everything above the noise floor (can fill up with noise, see below)
rtl_433 -f 433.895M -s 250k -S unknown

# Re-analyze a saved file
rtl_433 -r g001_433.895M_250k.cu8 -A
```

> `-S unknown` saves every burst that no decoder matched, so it also saves ambient noise or other devices
> (neighbors' sensors, the Pi/USB noise) even when no button is pressed. A `[R82XX] PLL not locked!` warning
> and a `row count limit (50 rows)` warning are typical of noise like this, not a problem with the remote.
> If you see this, use `-S known` with the flex decoder above, raise the OOK detection level with `-l <level>`
> (see `rtl_433 -h`), or just ignore files that don't contain the 8920 µs sync pulse.

Suggested layout (don't commit large IQ files; add `captures/` to `.gitignore`):

```
captures/
  power_on.cu8
  power_off.cu8
  brightness_up.cu8
  ...
```

### 3. Inspect with a visual tool

- [Universal Radio Hacker (URH)](https://github.com/jopohl/urh) – load `.cu8`, demodulate OOK, read bits.
- [PulseView / sigrok](https://sigrok.org/wiki/PulseView) – inspect pulse timings.

### 4. Confirm bits with the flex decoder

Command that produced the working decode (default frequency 433.92 MHz, all built-in decoders disabled with `-R 0`):

```bash
rtl_433 -R 0 -X 'n=tree_remote,m=OOK_PPM,s=522,l=1577,g=2500,r=3500,t=250,bits=32'
```

| Flex param | Value     | Meaning                                                                               |
| ---------- | --------- | ------------------------------------------------------------------------------------- |
| `m`        | `OOK_PPM` | Pulse position modulation (bit value is encoded in the gap after a fixed-width pulse) |
| `s`        | 522 µs    | Short gap = bit `0`                                                                   |
| `l`        | 1577 µs   | Long gap = bit `1`                                                                    |
| `g`        | 2500 µs   | Gap limit: a gap longer than this ends the current row                                |
| `r`        | 3500 µs   | Reset limit: a gap longer than this ends the packet                                   |
| `t`        | 250 µs    | Timing tolerance                                                                      |
| `bits`     | 32        | Only accept 32-bit rows                                                               |

> Note: `s`/`l` are the gap timings after each fixed-width pulse; this is confirmed by the `.ook` captures below.

### 5. Raw pulse captures (`.ook`)

Saved pulse-data files in this folder: [sample.ook](./sample.ook), [sample1.ook](./sample1.ook), [sample3.ook](./sample3.ook).
Each line is `pulse_µs gap_µs`. They contain only commands `0x22` and `0x11`, so they're good for timings but don't help map the other buttons.

Measured from all three files:

| Element                     | Measured                                                                                 |
| --------------------------- | ---------------------------------------------------------------------------------------- |
| Carrier frequency (`freq1`) | ~433.895 MHz (433.893–433.898 across captures)                                           |
| Sync pulse                  | ~8920 µs high, then ~5290 µs low                                                         |
| Bit pulse (every bit)       | ~900 µs high (892–916)                                                                   |
| Bit `0` gap                 | ~530 µs low                                                                              |
| Bit `1` gap                 | ~1576 µs low                                                                             |
| Stop pulse                  | ~900 µs high after the 32nd bit                                                          |
| Gap between repeats         | ~8900 µs low (then the next sync pulse)                                                  |
| Gap after final repeat      | ~89,000 µs low                                                                           |
| Frames per press            | 5                                                                                        |
| Lead-in before first sync   | `1020/980 µs ×3`, then `1020 high / ~1975 low`, seen at the start of every 5-frame press |

Frame on the wire (high/low in µs):

```
sync 8920/5290 | 32 × (900/530 or 900/1576) | stop 900/8900 | (repeat ×5)
```

## Signal analysis

| Property                | Value                                                                    |
| ----------------------- | ------------------------------------------------------------------------ |
| Center frequency        | ~433.895 MHz (rtl_433 `freq1` estimate; captured with 433.92 MHz center) |
| Modulation              | OOK                                                                      |
| Encoding                | PPM (`0` ≈ 530 µs gap, `1` ≈ 1576 µs gap, ~3× ratio)                     |
| Short gap, bit 0 (µs)   | ~530                                                                     |
| Long gap, bit 1 (µs)    | ~1576                                                                    |
| Fixed pulse width (µs)  | ~900                                                                     |
| Sync / preamble         | 8920 µs high + 5290 µs low (NEC-style)                                   |
| Bits per frame          | 32, followed by a ~900 µs stop pulse                                     |
| Frame repeats per press | 5                                                                        |
| Inter-frame gap (µs)    | ~8900                                                                    |
| Rolling code?           | No (identical frames for repeated presses)                               |

### Frame structure

From the first capture (2026-11-30, `rtl_433` flex decoder, model `tree_remote`), every frame is 32 bits:

```
[ 0x80 ][ 0x7f ][ cmd ][ ~cmd ]
  addr   ~addr    command  inverted command
```

- Address is fixed: `0x80` (followed by its inverse `0x7f`).
- The last byte is always the bitwise inverse of the command byte (e.g. `88` / `77`), which acts as the checksum.
  This is the same layout as the NEC IR protocol, so the same code can likely be generated with `cmd` + `~cmd`.
- **Not a rolling code**: the same button always produces the same frame.
- Each button press produces 5 repeated frames in full captures (fewer decodes were seen for very short presses).
- One truncated/garbled decode (`len: 1`, `data: 8`) appeared once; treat as noise.

### Decoded codes

14 distinct commands seen. Full frame = `807f` + `cmd` + `~cmd`.

Mapped from [christmas_tree_ook_full/](./christmas_tree_ook_full) (buttons pressed in the order listed below). Thirteen commands appeared in that capture in the same order as the buttons were pressed, from the second button onward. `0x22` did not appear in it, but it's the only remaining command and was seen in the earlier samples, so it's assigned to the first button (combination) by elimination.

| #   | Button                      | Command | Full frame | Confidence                                        |
| --- | --------------------------- | ------- | ---------- | ------------------------------------------------- |
| 1   | Combination                 | `0x22`  | `807f22dd` | Inferred (not in the full capture)                |
| 2   | Sleep                       | `0x77`  | `807f7788` | From capture order                                |
| 3   | Power (on/off toggle)       | `0xbb`  | `807fbb44` | From capture order; behavior confirmed by testing |
| 4   | Clear Steady                | `0xff`  | `807fff00` | From capture order                                |
| 5   | Clear Fading                | `0x66`  | `807f6699` | From capture order; name interpreted              |
| 6   | Clear Twinkling             | `0xaa`  | `807faa55` | From capture order                                |
| 7   | Color Steady                | `0xee`  | `807fee11` | From capture order                                |
| 8   | Color Fading                | `0x55`  | `807f55aa` | From capture order; name interpreted              |
| 9   | Color Twinkling             | `0x99`  | `807f9966` | From capture order                                |
| 10  | Clear / Color Alternating   | `0xdd`  | `807fdd22` | From capture order; name interpreted              |
| 11  | Clear / Color Fading        | `0x44`  | `807f44bb` | From capture order; name interpreted              |
| 12  | Clear / Color Fast Blinking | `0x88`  | `807f8877` | From capture order; name interpreted              |
| 13  | Brightness change           | `0xcc`  | `807fcc33` | From capture order                                |
| 14  | Clear / Color Slow Blinking | `0x11`  | `807f11ee` | From capture order; name interpreted              |

Notes on the full capture:

- The remote has a single power button that toggles on/off (`0xbb`), plus a separate "Sleep" button. There is no dedicated "on" or "off" command. Whether a mode button also turns the tree on still needs to be checked.
- Several files contain a partial or corrupted frame at the start or end of a press (for example `807f6680`, `00807f66`, `807e0000`). These come from the capture splitting a press across files, not from different commands.
- `sample1.ook` and `sample8.ook` each contain a 183-pulse burst at ~433.95 MHz with ~220/420 µs pulses and no 8920 µs sync. That's another device, not the tree remote.
- The 52 second pause between `sample6.ook` and `sample7.ook` is only a gap in pressing.

To verify the mapping (especially `0x22`), replay each command from the Pi and watch what the tree does.

## Transmitting from the Pi

Options (pick one once the protocol is known):

1. **`pigpio` waveforms** – send exact pulse timings from a TX module on a GPIO pin; best for arbitrary captured timings.
2. **`rpi-rf` / `433Utils` (`codesend`)** – works if the protocol is a simple fixed-code PWM like PT2262/EV1527.
3. **`rpitx`** – transmits OOK directly from a GPIO pin (no module needed, but needs a filter/antenna and care with harmonics).

Note: an RTL-SDR is receive-only, so it can't be used to replay signals.

Planned design: a small Python module/service that maps MQTT commands to pulse
sequences and sends them with the required repeats.

### Proposed MQTT topics (draft)

| Topic                                 | Payload                                             | Action                      |
| ------------------------------------- | --------------------------------------------------- | --------------------------- |
| `home/christmas_tree/function/set`    | function name (e.g. `clear_steady`, `color_fading`) | Send that lighting function |
| `home/christmas_tree/brightness/step` | `press`                                             | Cycle brightness            |
| `home/christmas_tree/sleep/press`     | `press`                                             | Press the sleep button      |
| `home/christmas_tree/power/toggle`    | `press`                                             | Toggle power                |

Publish commands without MQTT retain so they are not replayed on reconnect.
The sleep button's behavior still needs to be verified.

The power button is a toggle, and the remote has no absolute on/off or brightness commands, so state can't be read back.
Design decision: the service is **stateless**. It exposes buttons, not states: `power` toggles, `brightness` steps to the next level, and each mode is an explicit button.
The service does not track on/off or brightness level.

## Notes / Findings

- 2026-11-30: Decoded with `rtl_433` flex decoder (`OOK_PPM`, `s=522`, `l=1577`); all frames are `80 7f <cmd> <~cmd>`, no rolling code.
- 2026-11-30: Measured raw timings from `.ook` files (sync 8920/5290 µs, bit pulse ~900 µs, gaps 530/1576 µs, 5 repeats, carrier ~433.895 MHz).
- 2026-11-30: Captured all 14 buttons ([christmas_tree_ook_full/](./christmas_tree_ook_full)); 13 mapped by press order, `0x22` (combination) inferred.
- `rtl_433 -S unknown` saves noise files even when idle; use `-S known` with the flex decoder instead.
- A separate device at ~433.95 MHz (220/420 µs pulses) also shows up in captures; ignore it.
- **Next:** wire the TX module, replay `0x22` and the other commands from the Pi to verify the mapping, then build the MQTT service.

## References

- [rtl_433](https://github.com/merbanan/rtl_433) (pulse analysis & flex decoder)
- [FCC ID 2A62O-PDT015TS](https://fccid.io/2A62O-PDT015TS) (remote certification and operating frequency)
- [Universal Radio Hacker](https://github.com/jopohl/urh)
- [pigpio](https://abyz.me.uk/rpi/pigpio/)
- [rpitx](https://github.com/F5OEO/rpitx)
