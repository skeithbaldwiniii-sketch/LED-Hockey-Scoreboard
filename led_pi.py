# ============================================================
# led_pi.py
#
# Raspberry Pi HUB75 display backend.
# Supports one 64x32 panel or a two-panel 128x32 chain.
# ============================================================

from led_display import LEDDisplay


class PiLEDDisplay(LEDDisplay):

    def __init__(self, rows=32, cols=64, chain=1, slowdown=4):
        from rgbmatrix import RGBMatrix, RGBMatrixOptions

        options = RGBMatrixOptions()
        options.rows = rows
        options.cols = cols
        options.chain_length = chain
        options.parallel = 1
        options.gpio_slowdown = slowdown
        options.disable_hardware_pulsing = True
        options.hardware_mapping = "regular"
        options.panel_type = "FM6127"

        self.chain = chain
        self.width = cols * chain
        self.height = rows

        self.matrix = RGBMatrix(options=options)
        self.canvas = self.matrix.CreateFrameCanvas()

    def clear(self):
        self.canvas.Clear()
        self.canvas = self.matrix.SwapOnVSync(self.canvas)

    def set_pixel(self, x, y, color):
        if not (0 <= x < self.width and 0 <= y < self.height):
            return

        r, g, b = color
        self.canvas.SetPixel(x, y, r, g, b)

    def draw_frame(self, pixels):
        """Draw a frame up to the physical display dimensions."""
        self.canvas.Clear()

        for y, row in enumerate(pixels[:self.height]):
            for x, (r, g, b) in enumerate(row[:self.width]):
                if r or g or b:
                    self.canvas.SetPixel(x, y, r, g, b)

        self.canvas = self.matrix.SwapOnVSync(self.canvas)

    def draw_dual_frame(self, left_pixels, right_pixels):
        """Draw two 64x32 frames side by side on a two-panel chain."""
        if self.chain < 2:
            raise RuntimeError("draw_dual_frame requires chain=2 or greater")

        self.canvas.Clear()

        for y in range(self.height):
            if y < len(left_pixels):
                for x, (r, g, b) in enumerate(left_pixels[y][:64]):
                    if r or g or b:
                        self.canvas.SetPixel(x, y, r, g, b)

            if y < len(right_pixels):
                for x, (r, g, b) in enumerate(right_pixels[y][:64]):
                    if r or g or b:
                        self.canvas.SetPixel(x + 64, y, r, g, b)

        self.canvas = self.matrix.SwapOnVSync(self.canvas)

    def close(self):
        self.canvas.Clear()
        self.canvas = self.matrix.SwapOnVSync(self.canvas)
