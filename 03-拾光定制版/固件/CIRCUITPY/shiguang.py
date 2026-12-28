"""Pico / CircuitPython 11 · physical keys and encoder detents to HID taps."""

import time
import config

# GPIO numbers, NOT Raspberry Pi Pico physical header positions.
ROWS = (13, 11, 7, 3)
COLUMNS = (0, 4, 8, 12)
ENCODERS = ((1, 2), (5, 6), (9, 10), (14, 15))
MAX_STEPS = 4  # Avoid long bursts after pauses or temporary USB errors.

MODIFIERS = {"CTRL": 1, "SHIFT": 2, "ALT": 4, "WIN": 8}
SPECIAL = {
    "ENTER": 40, "ESC": 41, "BACKSPACE": 42, "TAB": 43, "SPACE": 44,
    "MINUS": 45, "EQUAL": 46, "HOME": 74, "PAGE_UP": 75, "END": 77,
    "PAGE_DOWN": 78, "RIGHT": 79, "LEFT": 80, "DOWN": 81, "UP": 82,
}
MEDIA = {
    "NEXT": 0xB5, "PREVIOUS": 0xB6, "PLAY_PAUSE": 0xCD, "MUTE": 0xE2,
    "VOLUME_UP": 0xE9, "VOLUME_DOWN": 0xEA,
}
# CircuitPython default USB devices, in keyboard / consumer / relative mouse order.
USAGES = ((0x01, 0x06), (0x0C, 0x01), (0x01, 0x02))
NEUTRAL = (bytes(8), bytes(2), bytes(4))


def parse(action):
    """Prepare one (device index, report) tuple, or None for a disabled control."""
    if action == "":
        return None
    if action in MEDIA:
        code = MEDIA[action]
        return (1, bytes((code & 255, code >> 8)))
    if action in ("WHEEL_UP", "WHEEL_DOWN"):
        return (2, bytes((0, 0, 0, 1 if action == "WHEEL_UP" else 255)))
    parts = action.split("+")
    mods = 0
    for part in parts[:-1]:
        if part not in MODIFIERS:
            raise ValueError("Invalid modifier in " + action)
        mods |= MODIFIERS[part]
    key = parts[-1]
    if len(key) == 1 and "A" <= key <= "Z":
        code = 4 + ord(key) - ord("A")
    elif len(key) == 1 and "0" <= key <= "9":
        code = 39 if key == "0" else 29 + int(key)
    elif key in SPECIAL:
        code = SPECIAL[key]
    else:
        raise ValueError("Invalid key in " + action)
    return (0, bytes((mods, 0, code, 0, 0, 0, 0, 0)))


def check_config():
    if len(config.PRESS) != 16 or len(config.TURN) != 4:
        raise ValueError("Need 16 press actions and 4 turn pairs")
    if len(config.DIVISOR) != 4 or len(config.DIRECTION) != 4:
        raise ValueError("Need 4 divisors and directions")
    for i in range(4):
        if config.DIVISOR[i] not in (1, 2, 4) or config.DIRECTION[i] not in (-1, 1):
            raise ValueError("Invalid encoder setting")
        if len(config.TURN[i]) != 2:
            raise ValueError("Need both directions for each encoder")
    return (
        tuple(parse(action) for action in config.PRESS),
        tuple((parse(pair[0]), parse(pair[1])) for pair in config.TURN),
    )


def get_devices(devices):
    ordered = []
    for page, usage in USAGES:
        for device in devices:
            if device.usage_page == page and device.usage == usage:
                ordered.append(device)
                break
        else:
            raise RuntimeError("Expected default keyboard, consumer and mouse HID devices")
    return ordered


class Output:
    """Send a single press and release. No held key or repeating macro."""

    def __init__(self, devices):
        self.devices = get_devices(devices)
        self.pending = None

    def release(self):
        if self.pending is not None:
            i = self.pending
            self.devices[i].send_report(NEUTRAL[i])
            self.pending = None

    def tap(self, action):
        if action is None:
            return
        self.release()
        i, report = action
        self.pending = i
        try:
            self.devices[i].send_report(report)
        finally:
            self.release()


class Pad:
    def __init__(self, matrix, encoders, output):
        self.press, self.turn = check_config()
        self.events = matrix.events
        self.encoders = encoders
        self.output = output
        self.previous = [0] * 4
        self.sync()

    def sync(self):
        # Drop stale input on start and after USB errors, including held switches.
        self.events.clear()
        for i in range(4):
            self.previous[i] = self.encoders[i].position

    def poll(self):
        if self.output is not None:
            self.output.release()
        if self.events.overflowed:
            self.sync()
            print("Overflow: dropped stale events")
            return
        event = self.events.get()
        if event is not None:
            n = event.key_number
            if self.output is None:
                print("R%d C%d" % (n // 4, n % 4), "DOWN" if event.pressed else "UP", config.PRESS[n])
            elif event.pressed:
                self.output.tap(self.press[n])
        for i in range(4):
            pos = self.encoders[i].position
            delta = (pos - self.previous[i]) * config.DIRECTION[i]
            self.previous[i] = pos
            if not delta:
                continue
            side = 1 if delta > 0 else 0
            if self.output is None:
                print("E%d" % (i + 1), delta, config.TURN[i][side])
            else:
                for _ in range(min(abs(delta), MAX_STEPS)):
                    self.output.tap(self.turn[i][side])


def make_inputs(board, keypad, rotaryio):
    def gp(n):
        return getattr(board, "GP" + str(n))

    check_config()
    matrix = keypad.KeyMatrix(
        row_pins=tuple(gp(n) for n in ROWS),
        column_pins=tuple(gp(n) for n in COLUMNS),
        columns_to_anodes=True, interval=0.003, max_events=64, debounce_threshold=3,
    )
    encoders = []
    for i in range(4):
        a, b = ENCODERS[i]
        encoders.append(rotaryio.IncrementalEncoder(gp(a), gp(b), divisor=config.DIVISOR[i]))
    return matrix, encoders


def main():
    import board
    import keypad
    import rotaryio
    import usb_hid

    matrix, encoders = make_inputs(board, keypad, rotaryio)
    output = None if config.DIAGNOSTIC else Output(usb_hid.devices)
    time.sleep(0.65)
    pad = Pad(matrix, encoders, output)
    print("Shiguang 12+4", "DIAGNOSTIC" if output is None else "READY")
    while True:
        try:
            pad.poll()
            time.sleep(0.001)
        except OSError as exc:
            # Retry a missing release first. Never replay a missed press.
            print("USB I/O:", exc)
            time.sleep(0.1)
            pad.sync()
