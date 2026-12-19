import unittest

from den_botlogs import race_level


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


if __name__ == "__main__":
    unittest.main()
