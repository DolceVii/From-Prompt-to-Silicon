import unittest
from examples import pc_stats_lcd as stats


class FakeDisplay:
    def __init__(self):
        self.writes = []

    def put(self, row, col, chars):
        self.writes.append((row, col, chars))


class PCStatsTests(unittest.TestCase):
    def test_cpu_kernel_includes_idle(self):
        self.assertEqual(stats.cpu_load((100, 200, 300), (130, 240, 310)), 40)
        self.assertIsNone(stats.cpu_load((1, 2, 3), (1, 2, 3)))
        self.assertIsNone(stats.cpu_load((1, 2, 3), (0, 2, 4)))

    def test_disk_fraction(self):
        self.assertEqual(stats.used_capacity(25, 100), 25)
        self.assertIsNone(stats.used_capacity(1, 0))

    def test_format_16_columns_and_volume_label(self):
        rows = stats.format_rows(12, 57, 69, 1501, "D")
        self.assertEqual(rows[1][0].strip(), "D:  69% used")
        self.assertEqual(rows[1][1].strip(), "UP 1d 01h 01m")
        self.assertTrue(all(len(line) == 16 for display in rows for line in display))
        self.assertIn("N/A", stats.format_rows(None, 0, 0, 0, "C")[0][0])

    def test_update_only_intended_screen(self):
        displays = FakeDisplay(), FakeDisplay()
        old = stats.format_rows(12, 57, 69, 1501, "D")
        new = stats.format_rows(13, 57, 69, 1501, "D")
        stats.update(displays, old, new)
        self.assertEqual(displays[0].writes, [(0, 7, "3")])
        self.assertEqual(displays[1].writes, [])
