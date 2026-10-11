"""Hardware-free regression tests for the Raspberry Pi LED backend."""

import sys
import types

import pytest

from led_pi import PiLEDDisplay


BLACK = (0, 0, 0)


@pytest.fixture
def fake_rgbmatrix(monkeypatch):
    """Replace the Pi-specific rgbmatrix module with an in-memory fake."""

    module = types.ModuleType("rgbmatrix")

    class FakeOptions:
        pass

    class FakeCanvas:
        def __init__(self):
            self.pixels = {}

        def Clear(self):
            self.pixels.clear()

        def SetPixel(self, x, y, r, g, b):
            assert 0 <= x < 128
            assert 0 <= y < 32
            self.pixels[(x, y)] = (r, g, b)

    class FakeMatrix:
        def __init__(self, options):
            self.options = options

        def CreateFrameCanvas(self):
            return FakeCanvas()

        def SwapOnVSync(self, canvas):
            return canvas

    module.RGBMatrix = FakeMatrix
    module.RGBMatrixOptions = FakeOptions

    monkeypatch.setitem(sys.modules, "rgbmatrix", module)

    return module


def make_frame():
    return [
        [BLACK for _ in range(64)]
        for _ in range(32)
    ]


def test_dual_panel_dimensions_and_mapping(fake_rgbmatrix):
    display = PiLEDDisplay(chain=2)

    assert display.width == 128
    assert display.height == 32

    assert display.matrix.options.rows == 32
    assert display.matrix.options.cols == 64
    assert display.matrix.options.chain_length == 2

    left = make_frame()
    right = make_frame()

    left[0][0] = (255, 0, 0)
    left[31][63] = (0, 255, 0)

    right[0][0] = (0, 0, 255)
    right[31][63] = (255, 255, 0)

    display.draw_dual_frame(left, right)

    pixels = display.canvas.pixels

    assert pixels[(0, 0)] == (255, 0, 0)
    assert pixels[(63, 31)] == (0, 255, 0)
    assert pixels[(64, 0)] == (0, 0, 255)
    assert pixels[(127, 31)] == (255, 255, 0)

    display.close()


def test_dual_panel_clears_previous_frame(fake_rgbmatrix):
    display = PiLEDDisplay(chain=2)

    left = make_frame()
    right = make_frame()

    left[5][10] = (255, 0, 0)
    right[5][10] = (0, 0, 255)

    display.draw_dual_frame(left, right)

    assert len(display.canvas.pixels) == 2

    display.draw_dual_frame(make_frame(), make_frame())

    assert display.canvas.pixels == {}

    display.close()


def test_dual_panel_requires_two_panel_chain(fake_rgbmatrix):
    display = PiLEDDisplay(chain=1)

    with pytest.raises(
        RuntimeError,
        match="chain=2",
    ):
        display.draw_dual_frame(
            make_frame(),
            make_frame(),
        )

    display.close()


def test_out_of_bounds_pixels_are_ignored(fake_rgbmatrix):
    display = PiLEDDisplay(chain=2)

    display.set_pixel(-1, 0, (255, 0, 0))
    display.set_pixel(128, 0, (255, 0, 0))
    display.set_pixel(0, 32, (255, 0, 0))

    assert display.canvas.pixels == {}

    display.set_pixel(127, 31, (0, 255, 0))

    assert display.canvas.pixels[(127, 31)] == (0, 255, 0)

    display.close()
