import unittest

from slots import free_slots


class TestFreeSlots(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(
            free_slots([(600, 660)], 540, 1080), [(540, 600), (660, 1080)]
        )


if __name__ == "__main__":
    unittest.main()
