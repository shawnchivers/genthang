"""Keep HDMI previews consistent with the Genesis DAC and effect ordering."""
import unittest

from verilator.hdmi_preview import channel


class HdmiPreviewTests(unittest.TestCase):
    def test_normal_shadow_and_highlight_palette(self):
        cases = (
            (range(8), (0, 27, 49, 71, 87, 103, 119, 130)),
            (range(0, 15, 2), (0, 49, 87, 119, 146, 174, 206, 255)),
            (range(7, 15), (130, 146, 157, 174, 190, 206, 228, 255)),
            ((15,), (255,)),
        )
        for indices, expected in cases:
            with self.subTest(indices=indices):
                self.assertEqual(
                    tuple(channel(index, 0, False, 0) for index in indices),
                    expected,
                )

    def test_dac_conversion_precedes_blend_and_scanlines(self):
        for dim, expected in ((0, 152), (1, 114), (2, 76)):
            with self.subTest(dim=dim):
                self.assertEqual(channel(2, 14, True, dim), expected)
        self.assertEqual(channel(0, 1, True, 0), 13)


if __name__ == "__main__":
    unittest.main()
