"""Offline tests for farm_bamboo: rice budget, lane layout, early finish and refused spawns."""
import unittest
from unittest import mock

import game_mock

game_mock.install(game_mock.World())
import config
import farm_bamboo

FRUIT_GAIN = 2
HARVEST_GAIN = 289  # 295 per plant once all three fruits are plucked
PER_PLANT = 3 * FRUIT_GAIN + HARVEST_GAIN


class BambooWorld(game_mock.World):
    """Bamboo L2: fruits at 3, 7, 11; 1 block per second; the plant waits at each fruit."""

    def __init__(self):
        super().__init__()
        self.costs["Entities.Bamboo"] = {"Items.Rice": 2}
        self.bamboo = {}    # (x, y) -> [next fruit height, ripe at, plucks]
        self.planted = []
        self.trampled = []  # moves into a plant that were neither a pluck nor a harvest
        self.bumps = 0      # moves off the field
        self.flips = 0

    def clear(self):
        super().clear()
        self.bamboo = {}
        self.blocks = {}

    def do_a_flip(self):
        self.flips += 1
        super().do_a_flip()

    def plant(self, entity):
        if self.get_ground_type() != "Grounds.Soil" or not super().plant(entity):
            return False
        self.hover_height = 1
        self.bamboo[(self.x, self.y)] = [3, self.time + 3, 0]
        self.planted.append((self.x, self.y))
        return True

    def measure(self, direction=None):
        plant = self.bamboo.get(self._target(direction))
        if plant is None:
            return None
        return plant[0]

    def move(self, direction):
        target = self._target(direction)
        if target is None:
            self.bumps += 1
        plant = self.bamboo.get(target)
        if plant is not None:
            if self.hover_height == 0:
                gain = HARVEST_GAIN if plant[2] == 3 else 9
                self.items["Items.Bamboo"] = self.num_items("Items.Bamboo") + gain
                del self.bamboo[target]
                del self.entities[target]
            elif self.hover_height == plant[0] and plant[2] < 3:
                if self.time < plant[1]:
                    self.time += 0.03
                    return False
                self.items["Items.Bamboo"] = self.num_items("Items.Bamboo") + FRUIT_GAIN
                plant[2] += 1
                if plant[2] < 3:
                    plant[0] += 4
                    plant[1] = self.time + 4
            else:
                self.trampled.append(target)
        return super().move(direction)

    def spawn_drone(self, task, *args):
        back = self.hover_height
        self.hover_height = 1
        handle = super().spawn_drone(task, *args)
        self.hover_height = back
        return handle


class FarmBamboo(unittest.TestCase):
    def setUp(self):
        self.w = game_mock.install(BambooWorld())

    def run_farm(self, rice, shortfall):
        self.w.items["Items.Rice"] = rice
        farm_bamboo.farm_bamboo(shortfall)
        self.assertEqual(self.w.actions[0], ("clear",))
        self.assertEqual(self.w.actions[-1], ("clear",))
        self.assertEqual(self.w.trampled, [])
        self.assertEqual(self.w.bumps, 0)

    def assert_all_harvested(self, plants):
        self.assertEqual(len(self.w.planted), plants)
        self.assertEqual(len(set(self.w.planted)), plants)
        self.assertEqual(self.w.num_items("Items.Bamboo"), plants * PER_PLANT)

    def test_rice_needed_full_and_partial(self):
        self.assertEqual(farm_bamboo.rice_needed(0), 1024)
        self.assertEqual(farm_bamboo.rice_needed(-5), 1024)
        self.assertEqual(farm_bamboo.rice_needed(590), 32)
        self.assertEqual(farm_bamboo.rice_needed(16 * 295 + 1), 64)
        self.assertEqual(farm_bamboo.rice_needed(10 ** 6), 1024)

    def test_rice_needed_reads_cost_live(self):
        self.w.costs["Entities.Bamboo"] = {"Items.Rice": 4}
        self.assertEqual(farm_bamboo.rice_needed(590), 64)

    def test_drone_setting_caps_the_round(self):
        saved = config.BAMBOO_DRONES
        config.BAMBOO_DRONES = 4
        try:
            self.assertEqual(farm_bamboo.rice_needed(0), 128)
            self.run_farm(128, 0)
        finally:
            config.BAMBOO_DRONES = saved
        self.assertEqual(self.w.spawned, 3)
        self.assert_all_harvested(64)

    def test_full_round_fills_every_lane(self):
        self.run_farm(1024, 0)
        self.assertEqual(self.w.spawned, 31)
        self.assertEqual(set(self.w.planted), {(x, y) for x in range(0, 32, 2) for y in range(32)})
        self.assert_all_harvested(512)
        self.assertEqual(self.w.num_items("Items.Rice"), 0)

    def test_lanes_plant_from_the_middle_outward(self):
        # Drones walk to their lanes along row 0, so row 0 must be planted last.
        self.run_farm(64, 16 * 295 + 1)
        rows = [y for x, y in self.w.planted]
        self.assertEqual([y for y in rows if y < 16], list(range(15, -1, -1)))
        self.assertEqual([y for y in rows if y >= 16], list(range(16, 32)))

    def test_small_shortfall_uses_one_drone(self):
        self.run_farm(32, 590)
        self.assertEqual(self.w.spawned, 0)
        self.assert_all_harvested(16)

    def test_no_rice_returns_fast(self):
        self.run_farm(0, 295)
        self.assertLess(self.w.get_time(), 2)
        self.run_farm(1, 0)
        self.assertEqual(self.w.flips, 0)
        self.assertEqual(self.w.planted, [])
        self.assertLess(self.w.get_time(), 60)

    def test_rice_running_out_does_not_idle_to_timeout(self):
        self.run_farm(10, 0)
        self.assert_all_harvested(5)
        self.assertLess(self.w.get_time(), 100)

    def test_refused_spawn_runs_on_main(self):
        self.w.spawn_limit = 0
        self.run_farm(64, 16 * 295 + 1)
        self.assertEqual(self.w.spawned, 0)
        self.assert_all_harvested(32)

    def test_partly_refused_spawns_cover_every_segment(self):
        self.w.spawn_limit = 5
        self.run_farm(1024, 0)
        self.assertEqual(self.w.spawned, 5)
        self.assert_all_harvested(512)


    def test_unreachable_fruit_still_harvests_the_plant(self):
        hover = self.w.hover
        self.w.hover = lambda h: h <= 2 and hover(h)
        game_mock.install(self.w)
        self.run_farm(32, 590)
        self.assertEqual(self.w.num_items("Items.Bamboo"), 16 * 9)
        self.assertLess(self.w.get_time(), 100)

    def test_timed_out_lane_cuts_what_it_planted(self):
        with mock.patch.object(farm_bamboo, "LANE_TIMEOUT", 0.5):
            self.run_farm(32, 590)
        self.assertEqual(self.w.num_items("Items.Bamboo"), 16 * 9)


if __name__ == "__main__":
    unittest.main()
