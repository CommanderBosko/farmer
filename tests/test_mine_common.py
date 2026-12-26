import unittest

import game_mock

game_mock.install(game_mock.World())
import mine_common


class MineCommon(unittest.TestCase):
    def setUp(self):
        self.w = game_mock.install(game_mock.World())

    def digs(self):
        return [a for a in self.w.actions if a[0] == "dig"]

    def test_go_to_never_wraps(self):
        mine_common.go_to(31, 0)
        self.assertEqual(self.w.actions, [("move", "East")] * 31)

    def test_dig_to_ground_gives_up_on_undiggable(self):
        self.w.bands = [(0, "Grounds.Bedrock")]
        self.assertFalse(mine_common.dig_to_ground("Grounds.Clay", 50))
        self.assertEqual(len(self.digs()), 3)

    def test_dig_to_ground_respects_cap(self):
        self.assertFalse(mine_common.dig_to_ground("Grounds.Clay", 5))
        self.assertEqual(len(self.digs()), 5)

    def test_dig_to_ground_stops_on_target(self):
        self.w.bands.append((-4, "Grounds.Clay"))
        self.assertTrue(mine_common.dig_to_ground("Grounds.Clay", 45))
        self.assertEqual(self.w.get_pos_z(), -4)

    def test_flood_mine_takes_connected_patch(self):
        self.w.bands = [(0, "Grounds.Coal"), (-1, "Grounds.Dirt")]
        coal = [(x, y) for x in (15, 16, 17) for y in (15, 16, 17)] + [(18, 18)]
        for x in range(32):
            for y in range(32):
                if (x, y) not in coal:
                    self.w.blocks[(x, y, 0)] = "Grounds.Dirt"
        self.w.yields = {"Grounds.Coal": ("Items.Coal", 2)}
        self.w.x, self.w.y = 16, 16
        self.assertEqual(mine_common.flood_mine("Grounds.Coal", 100), 9)
        self.assertEqual(self.w.num_items("Items.Coal"), 18)
        self.assertEqual(self.w.height(18, 18), 0)


if __name__ == "__main__":
    unittest.main()
