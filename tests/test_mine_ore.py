import unittest

import game_mock

game_mock.install(game_mock.World())
import mine_ore


class Exposed(game_mock.World):
    """Ore on some tiles at depth z. The mock has no cave-in cone, so those tiles start
    lowered to the ore (as a pit would leave them), and clear() lowers them again."""

    def __init__(self, tiles, z, ground, item):
        game_mock.World.__init__(self)
        self.exposed = tiles
        self.depth = -z
        for x, y in tiles:
            self.blocks[(x, y, z)] = ground
        self.yields[ground] = (item, 1)
        self.expose()

    def expose(self):
        for tile in self.exposed:
            self.dug[tile] = self.depth

    def clear(self):
        game_mock.World.clear(self)
        self.expose()


class Prospect(game_mock.World):
    """prospect_iron() leads East to column 19, where two iron blocks lie at z=-8."""

    def __init__(self):
        game_mock.World.__init__(self)
        self.bands = [(0, "Grounds.Grassland"), (-1, "Grounds.Dirt"),
                      (-3, "Grounds.Clay"), (-5, "Grounds.Rock")]
        self.blocks = {(19, 16, -8): "Grounds.Iron", (19, 16, -9): "Grounds.Iron"}
        self.yields = {"Grounds.Iron": ("Items.Iron", 4)}
        self.calls = 0

    def prospect_iron(self):
        self.calls += 1
        if self.x < 19:
            return "East"
        return None


class Restless(Prospect):
    """prospect_iron() never says the drone is above iron."""

    def prospect_iron(self):
        self.calls += 1
        if self.x == 16:
            return "East"
        return "West"


class MineOre(unittest.TestCase):
    def setUp(self):
        self.use(game_mock.World())

    def use(self, world):
        self.w = game_mock.install(world)

    def digs(self):
        return [a for a in self.w.actions if a[0] == "dig"]

    def assert_cleared_around(self):
        self.assertEqual(self.w.actions[0], ("clear",))
        self.assertEqual(self.w.actions[-1], ("clear",))

    def test_block_digs_100(self):
        self.assertIsNone(mine_ore.farm_block())
        self.assertEqual(len(self.digs()), 100)
        self.assertEqual({(a[1], a[2]) for a in self.digs()},
                         {(x, y) for x in range(11, 21) for y in range(11, 21)})
        self.assertEqual(self.w.num_items("Items.Block"), 100)
        self.assert_cleared_around()

    def test_coal_attempt_mines_sheet(self):
        sheet = [(8, 9), (9, 9), (10, 9), (10, 10), (10, 11)]
        self.use(Exposed(sheet, -10, "Grounds.Coal", "Items.Coal"))
        self.assertIsNone(mine_ore.farm_coal())
        for x, y in sheet:
            self.assertIn(("dig", x, y, -10), self.digs())
        self.assertEqual(self.w.num_items("Items.Coal"), 5)
        self.assert_cleared_around()

    def test_coal_dry_world_returns(self):
        self.assertIsNone(mine_ore.farm_coal())
        self.assertEqual(self.digs(), [("dig", 16, 16, -i) for i in range(10)])
        self.assertEqual(self.w.num_items("Items.Coal"), 0)
        self.assert_cleared_around()

    def test_iron_without_clay_stops_at_45_digs(self):
        self.assertIsNone(mine_ore.farm_iron())
        self.assertEqual(len(self.digs()), 45)
        self.assert_cleared_around()

    def test_iron_follows_prospect_to_vein(self):
        self.use(Prospect())
        mine_ore.farm_iron()
        self.assertEqual(self.w.calls, 4)
        self.assertIn(("dig", 19, 16, -9), self.digs())
        self.assertEqual(self.w.num_items("Items.Iron"), 8)
        self.assert_cleared_around()

    def test_iron_prospects_at_most_25_times(self):
        self.use(Restless())
        mine_ore.farm_iron()
        self.assertEqual(self.w.calls, 25)
        self.assert_cleared_around()

    def test_quartz_mines_seen_vein(self):
        vein = [(9, 20), (10, 20), (11, 20)]
        self.use(Exposed(vein, -50, "Grounds.Quartz", "Items.Quartz"))
        self.assertIsNone(mine_ore.farm_quartz())
        self.assertEqual(len([a for a in self.digs() if a[1:3] == (16, 16)]), 72)
        self.assertEqual(self.w.num_items("Items.Quartz"), 3)
        self.assert_cleared_around()

    def test_quartz_takes_at_most_8_veins(self):
        lone = [(x, 8) for x in range(6, 26, 2)]
        self.use(Exposed(lone, -50, "Grounds.Quartz", "Items.Quartz"))
        mine_ore.farm_quartz()
        self.assertEqual(self.w.num_items("Items.Quartz"), 8)
        self.assert_cleared_around()


if __name__ == "__main__":
    unittest.main()
