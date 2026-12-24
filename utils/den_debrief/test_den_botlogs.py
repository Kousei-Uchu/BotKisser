import unittest

from den_botlogs import clean_levelups, race_level


class RaceLevelTests(unittest.TestCase):
    def test_large_manual_level_then_reset_does_not_make_later_levels_negative(self):
        earned, previous, jump = race_level(100_000_000_000, 57, 0)
        self.assertEqual(earned, 58)

        earned, previous, jump = race_level(58, previous, jump)
        self.assertEqual(earned, 58)

        earned, _, _ = race_level(59, previous, jump)
        self.assertEqual(earned, 59)

    def test_skipped_levels_still_remove_unearned_jump(self):
        earned, previous, jump = race_level(13, 10, 0)
        self.assertEqual(earned, 11)
        earned, _, _ = race_level(14, previous, jump)
        self.assertEqual(earned, 12)

    def test_real_level_reset_is_preserved(self):
        earned, _, jump = race_level(50, 80, 20)
        self.assertEqual(earned, 50)
        self.assertEqual(jump, 0)


class CleanLevelupTests(unittest.TestCase):
    def levels(self, seq, current=None):
        return [l for _, l in clean_levelups(list(enumerate(seq)), current)]

    def test_set_and_undo_is_removed(self):
        self.assertEqual(self.levels([55, 56, 2, 56, 57], 114), [55, 56, 57])
        self.assertEqual(self.levels([75, 1, 100_000_000_001, 76], 108), [75, 76])
        self.assertEqual(self.levels([68, 83_728_283_874, 900, 69], 98), [68, 69])

    def test_permanent_reset_is_kept(self):
        self.assertEqual(self.levels([79, 80, 2, 3, 4], 4 + 100), [79, 80, 2, 3, 4])

    def test_trailing_spike_is_removed(self):
        self.assertEqual(self.levels([10, 11, 1_000_000], 11), [10, 11])


if __name__ == "__main__":
    unittest.main()
