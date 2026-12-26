import unittest

import game_mock

game_mock.install(game_mock.World())
import farm_rice

PER_TILE = 8  # measured at Rice L4 (probe X)
CLAY_SLAB = [(0, "Grounds.Grassland"), (-1, "Grounds.Dirt"), (-20, "Grounds.Clay"), (-22, "Grounds.Rock")]


class RiceWorld(game_mock.World):
    """Planting turns Clay into a terrace, which dries and can be harvested once grown."""

    def __init__(self):
        super().__init__()
        self.planted = {}  # (x, y, z) -> time planted
        self.grow_seconds = 7.0

    def ripe(self, key):
        return self.time - self.planted[key] >= self.grow_seconds

    def ground_at(self, x, y, z):
        if (x, y, z) in self.planted:
            if self.ripe((x, y, z)):
                return "Grounds.Dry_Rice_Terrace"
            return "Grounds.Rice_Terrace"
        return super().ground_at(x, y, z)

    def plant(self, entity):
        if entity != "Entities.Rice" or self.get_ground_type() != "Grounds.Clay":
            return False
        self.planted[(self.x, self.y, self.get_pos_z())] = self.time
        self.entities[(self.x, self.y)] = entity
        return True

    def can_harvest(self):
        key = (self.x, self.y, self.get_pos_z())
        return (self.x, self.y) in self.entities and key in self.planted and self.ripe(key)

    def harvest(self):
        grown = self.can_harvest()
        if self.entities.pop((self.x, self.y), None) is None:
            return False
        if grown:
            self.items["Items.Rice"] = self.num_items("Items.Rice") + PER_TILE
        return True

    def clear(self):
        super().clear()
        self.planted = {}


class FarmRice(unittest.TestCase):
    def setUp(self):
        self.w = game_mock.install(RiceWorld())

    def digs(self):
        return [a for a in self.w.actions if a[0] == "dig"]

    def assert_wrapped_in_clear(self):
        self.assertEqual(self.w.actions[0], ("clear",))
        self.assertEqual(self.w.actions[-1], ("clear",))

    def test_two_layers_harvested(self):
        self.w.bands = CLAY_SLAB
        bare = [(13, 13), (19, 13), (15, 17), (19, 19)]  # tiles of the 7x7 with no clay
        for x, y in bare:
            self.w.blocks[(x, y, -20)] = "Grounds.Dirt"
            self.w.blocks[(x, y, -21)] = "Grounds.Dirt"
        farm_rice.farm_rice()
        self.assertEqual(self.w.num_items("Items.Rice"), (49 - len(bare)) * PER_TILE * 2)
        for dig in self.digs():
            self.assertIn(dig[1], range(13, 20))
            self.assertIn(dig[2], range(13, 20))
        self.assert_wrapped_in_clear()

    def test_no_clay_leaves_after_45_digs(self):
        farm_rice.farm_rice()
        self.assertEqual(len(self.digs()), 45)
        self.assertEqual(self.w.num_items("Items.Rice"), 0)
        self.assert_wrapped_in_clear()

    def test_rice_that_never_ripens_is_abandoned(self):
        self.w.bands = CLAY_SLAB
        self.w.grow_seconds = 1000000.0
        farm_rice.farm_rice()
        self.assertEqual(self.w.num_items("Items.Rice"), 0)
        self.assert_wrapped_in_clear()


if __name__ == "__main__":
    unittest.main()
