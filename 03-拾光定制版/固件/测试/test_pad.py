"""Run with CPython 3.9+ on a PC. No USB devices are opened or written to."""
import contextlib
import hashlib
import io
from pathlib import Path
import struct
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(BASE / "CIRCUITPY"))
import config
import shiguang as fw


class FakeQueue:
    def __init__(self):
        self.clear()

    def put(self, n, pressed):
        self.queue.append(NS(key_number=n, pressed=pressed))

    def get(self):
        return self.queue.pop(0) if self.queue else None

    def clear(self):
        self.queue = []
        self.overflowed = False


class FakeHID:
    def __init__(self, page, usage, name, reports):
        self.usage_page = page
        self.usage = usage
        self.name = name
        self.reports = reports
        self.fail_release = False

    def send_report(self, data):
        if self.fail_release and not any(data):
            raise OSError("simulated USB busy")
        self.reports.append((self.name, bytes(data)))


def expected(name, payload):
    packet = bytes.fromhex(payload)
    return [(name, packet), (name, bytes(len(packet)))]


def keyboard(mod, key):
    return expected("kbd", f"{mod:02x}00{key:02x}0000000000")


class Simulate(unittest.TestCase):
    def setUp(self):
        self.events = FakeQueue()
        self.enc = [NS(position=10) for _ in range(4)]
        self.reports = []
        self.devices = [
            FakeHID(1, 2, "mouse", self.reports),
            FakeHID(12, 1, "media", self.reports),
            FakeHID(1, 6, "kbd", self.reports),
        ]
        self.out = fw.Output(self.devices)
        self.pad = fw.Pad(NS(events=self.events), self.enc, self.out)

    def test_pico_pin_order_and_debounce(self):
        board = NS(**{f"GP{i}": i for i in range(16)})
        matrix, enc = fw.make_inputs(
            board, NS(KeyMatrix=lambda **kw: kw),
            NS(IncrementalEncoder=lambda a, b, divisor: (a, b, divisor)),
        )
        self.assertEqual(matrix["row_pins"], (13, 11, 7, 3))
        self.assertEqual(matrix["column_pins"], (0, 4, 8, 12))
        self.assertTrue(matrix["columns_to_anodes"])
        self.assertEqual((matrix["interval"], matrix["debounce_threshold"]), (0.003, 3))
        self.assertEqual(enc, [(1, 2, 4), (5, 6, 4), (9, 10, 4), (14, 15, 4)])
        pins = list(matrix["row_pins"] + matrix["column_pins"])
        for a, b, _ in enc:
            self.assertEqual(b, a + 1)
            pins.extend((a, b))
        self.assertEqual(sorted(pins), list(range(16)))

    def test_all_16_taps_release_and_no_hold_repeat(self):
        table = [
            expected("media", "e200"), keyboard(0, 74), keyboard(1, 39), keyboard(1, 23),
            keyboard(1, 29), keyboard(1, 28), keyboard(1, 6), keyboard(1, 25),
            keyboard(1, 22), keyboard(1, 9), keyboard(10, 22), keyboard(8, 7),
            expected("media", "b600"), expected("media", "cd00"), expected("media", "b500"), keyboard(5, 13),
        ]
        for n, want in enumerate(table):
            with self.subTest(key=n):
                self.reports.clear()
                self.events.put(n, True)
                self.pad.poll()
                self.pad.poll()
                self.events.put(n, False)
                self.pad.poll()
                self.assertEqual(self.reports, want)

    def test_both_directions_for_each_encoder(self):
        want = [
            (expected("media", "ea00"), expected("media", "e900")),
            (expected("mouse", "00000001"), expected("mouse", "000000ff")),
            (keyboard(1, 45), keyboard(1, 46)),
            (keyboard(3, 43), keyboard(1, 43)),
        ]
        for i, pair in enumerate(want):
            for step, result in zip((-1, 1), pair):
                with self.subTest(encoder=i, step=step):
                    self.reports.clear()
                    self.enc[i].position += step
                    self.pad.poll()
                    self.assertEqual(self.reports, result)

    def test_concurrent_events(self):
        self.events.put(6, True)
        self.events.put(7, True)
        for e in self.enc:
            e.position += 1
        self.pad.poll()
        self.pad.poll()
        self.assertEqual(
            self.reports, keyboard(1, 6) + expected("media", "e900")
            + expected("mouse", "000000ff") + keyboard(1, 46)
            + keyboard(1, 43) + keyboard(1, 25),
        )

    def test_reversed_direction_and_burst_limit(self):
        with patch.object(config, "DIRECTION", (-1, 1, 1, 1)):
            self.enc[0].position += 32
            self.pad.poll()
            self.pad.poll()
            self.assertEqual(self.reports, 4 * expected("media", "ea00"))

    def test_diagnostic_never_sends_hid(self):
        sink = io.StringIO()
        self.pad.output = None
        self.events.put(15, True)
        self.enc[2].position -= 1
        with contextlib.redirect_stdout(sink):
            self.pad.poll()
        self.assertIn("R3 C3 DOWN CTRL+ALT+J", sink.getvalue())
        self.assertIn("E3 -1 CTRL+MINUS", sink.getvalue())
        self.assertEqual(self.reports, [])

    def test_startup_and_overflow_discard(self):
        self.events.put(15, True)
        self.enc[0].position += 1
        self.pad.sync()
        self.pad.poll()
        self.events.put(6, True)
        self.events.overflowed = True
        self.enc[2].position -= 1
        with contextlib.redirect_stdout(io.StringIO()):
            self.pad.poll()
        self.pad.poll()
        self.assertEqual(self.reports, [])

    def test_retry_failed_release_without_repeating_press(self):
        self.devices[2].fail_release = True
        self.events.put(15, True)
        with self.assertRaises(OSError):
            self.pad.poll()
        self.pad.sync()
        self.devices[2].fail_release = False
        self.pad.poll()
        self.assertEqual(self.reports, keyboard(5, 13))

    def test_invalid_configuration_and_missing_hid(self):
        with patch.object(config, "DIVISOR", (0, 2, 4, 4)), self.assertRaises(ValueError):
            fw.check_config()
        with self.assertRaises(ValueError):
            fw.parse("CTRL+UNKNOWN")
        with self.assertRaises(RuntimeError):
            fw.get_devices(self.devices[:2])
        self.out.tap(fw.parse(""))
        self.assertEqual(self.reports, [])

    def test_uf2_metadata_structure_and_hash(self):
        uf2 = next((BASE / "官方运行环境").glob("*.uf2")).read_bytes()
        self.assertEqual(hashlib.sha256(uf2).hexdigest(),
                         "ce8943f41f8e04aee73f86dc36ffe707f2886f83a80959442b1c24a09fae2765")
        blocks = len(uf2) // 512
        self.assertEqual(blocks, 3572)
        payload = bytearray()
        for i in range(blocks):
            start = 512 * i
            self.assertEqual(
                struct.unpack_from("<8I", uf2, start),
                (0x0A324655, 0x9E5D5157, 0x2000, 0x10000000+256*i, 256, i, blocks, 0xE48BFF56),
            )
            self.assertEqual(struct.unpack_from("<I", uf2, start + 508)[0], 0x0AB16F30)
            payload.extend(uf2[start+32:start+288])
        self.assertIn(b"Raspberry Pi Pico with rp2040", payload)
        self.assertIn(b"Adafruit CircuitPython 11.0.1", payload)


if __name__ == "__main__":
    unittest.main(verbosity=2)
