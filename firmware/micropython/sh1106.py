"""
SH1106 I2C driver for MicroPython.

Target:
- RP2040 / RP2040-Zero
- SH1106 128x64 I2C OLED
- Common I2C address 0x3C or 0x3D

Important fixes:
- Uses composition instead of subclassing framebuf.FrameBuffer.
- Supports rotate=0 and rotate=180.
"""

import framebuf
from time import sleep_ms


class SH1106:
    def __init__(self, width, height, external_vcc=False, rotate=0):
        if rotate not in (0, 180):
            raise ValueError("rotate must be 0 or 180")

        self.width = width
        self.height = height
        self.external_vcc = external_vcc
        self.rotate_mode = rotate
        self.pages = height // 8

        self.buffer = bytearray(self.width * self.pages)
        self.framebuf = framebuf.FrameBuffer(
            self.buffer,
            self.width,
            self.height,
            framebuf.MONO_VLSB,
        )

    # --------------------------------------------------------
    # FrameBuffer-compatible drawing methods
    # --------------------------------------------------------

    def fill(self, color):
        return self.framebuf.fill(color)

    def pixel(self, x, y, color=None):
        if color is None:
            return self.framebuf.pixel(x, y)
        return self.framebuf.pixel(x, y, color)

    def hline(self, x, y, width, color):
        return self.framebuf.hline(x, y, width, color)

    def vline(self, x, y, height, color):
        return self.framebuf.vline(x, y, height, color)

    def line(self, x1, y1, x2, y2, color):
        return self.framebuf.line(x1, y1, x2, y2, color)

    def rect(self, x, y, width, height, color, fill=False):
        return self.framebuf.rect(x, y, width, height, color, fill)

    def fill_rect(self, x, y, width, height, color):
        return self.framebuf.fill_rect(x, y, width, height, color)

    def text(self, text, x, y, color=1):
        return self.framebuf.text(text, x, y, color)

    def scroll(self, dx, dy):
        return self.framebuf.scroll(dx, dy)

    def blit(self, source, x, y, key=-1, palette=None):
        if palette is None:
            return self.framebuf.blit(source, x, y, key)
        return self.framebuf.blit(source, x, y, key, palette)

    # --------------------------------------------------------
    # SH1106 commands
    # --------------------------------------------------------

    def init_display(self):
        if self.rotate_mode == 180:
            segment_remap = 0xA0
            com_scan_direction = 0xC0
        else:
            segment_remap = 0xA1
            com_scan_direction = 0xC8

        commands = (
            0xAE,                          # Display off
            0xD5, 0x80,                    # Display clock
            0xA8, self.height - 1,         # Multiplex ratio
            0xD3, 0x00,                    # Display offset
            0x40,                          # Display start line
            0xAD, 0x8B,                    # Internal DC-DC on
            segment_remap,
            com_scan_direction,
            0xDA, 0x12 if self.height == 64 else 0x02,
            0x81, 0x80,                    # Contrast
            0xD9, 0x22,                    # Pre-charge
            0xDB, 0x35,                    # VCOM deselect
            0xA4,                          # Display follows RAM
            0xA6,                          # Normal display
            0xAF,                          # Display on
        )

        for command in commands:
            self.write_cmd(command)

        self.fill(0)
        self.show()

    def poweroff(self):
        self.write_cmd(0xAE)

    def poweron(self):
        self.write_cmd(0xAF)

    def sleep(self, value):
        self.write_cmd(0xAE if value else 0xAF)

    def contrast(self, value):
        value = max(0, min(255, int(value)))
        self.write_cmd(0x81)
        self.write_cmd(value)

    def invert(self, value):
        self.write_cmd(0xA7 if value else 0xA6)

    def show(self):
        # The SH1106 controller has 132 RAM columns. Most 128-pixel modules
        # use visible columns 2..129.
        column_offset = 2

        for page in range(self.pages):
            self.write_cmd(0xB0 | page)
            self.write_cmd(0x00 | (column_offset & 0x0F))
            self.write_cmd(0x10 | ((column_offset >> 4) & 0x0F))

            start = page * self.width
            end = start + self.width
            self.write_data(self.buffer[start:end])


class SH1106_I2C(SH1106):
    def __init__(
        self,
        width,
        height,
        i2c,
        reset=None,
        address=0x3C,
        external_vcc=False,
        rotate=0,
    ):
        self.i2c = i2c
        self.address = address
        self.reset_pin = reset

        if self.reset_pin is not None:
            self.reset_pin.init(mode=1, value=1)
            sleep_ms(1)
            self.reset_pin.value(0)
            sleep_ms(10)
            self.reset_pin.value(1)
            sleep_ms(10)

        super().__init__(
            width,
            height,
            external_vcc=external_vcc,
            rotate=rotate,
        )
        self.init_display()

    def write_cmd(self, command):
        self.i2c.writeto(
            self.address,
            bytes((0x00, command)),
        )

    def write_data(self, data):
        self.i2c.writeto(
            self.address,
            b"\x40" + bytes(data),
        )
