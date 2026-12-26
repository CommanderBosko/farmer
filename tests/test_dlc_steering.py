import unittest
from unittest import mock

import game_mock

game_mock.install(game_mock.World())
import config
import dlc


class Steering(unittest.TestCase):
    def setUp(self):
        self.w = game_mock.install(game_mock.World())
        dlc.DRY_SECONDS.clear()
        dlc.STALLED_UNTIL.clear()
        self.main = game_mock.load_main()
        self.main["update_amounts"]()

    def next_unlock(self):
        return self.main["get_next_unlock"]()

    def test_unmapped_item_counts_from_num_items(self):
        self.w.items["Items.Coal"] = 7
        self.assertEqual(self.main["get_amount"]("Items.Coal"), 7)

    def test_blocked_unlock_never_chosen_or_bought(self):
        self.w.costs["Unlocks.Explosive_Drill"] = {"Items.Mushroom": 1}
        self.w.items["Items.Mushroom"] = 5
        self.main["auto_unlocks"]()
        self.assertEqual(self.w.num_unlocked("Unlocks.Explosive_Drill"), 0)
        self.w.items["Items.Mushroom"] = 0
        self.assertEqual(self.next_unlock(), (None, None))

    def test_affordable_but_refused_unlock_is_skipped(self):
        self.w.costs = {"Unlocks.A": {"Items.Gold": 1}, "Unlocks.B": {"Items.Coal": 50}}
        self.w.items["Items.Gold"] = 10
        self.w.refused.add("Unlocks.A")
        self.main["update_amounts"]()
        self.assertEqual(self.next_unlock(), ("B", "Items.Coal"))
        self.assertEqual(self.main["next_shortfall"], 50)

    def test_bamboo_resolves_to_rice_when_short(self):
        self.w.costs["Entities.Bamboo"] = {"Items.Rice": 2}
        self.assertEqual(dlc.resolve("Items.Bamboo", 590), "Items.Rice")
        self.w.items["Items.Rice"] = 100
        self.assertEqual(dlc.resolve("Items.Bamboo", 590), "Items.Bamboo")

    def test_iron_resolves_to_coal_when_short(self):
        self.assertEqual(dlc.resolve("Items.Iron", 10), "Items.Coal")

    def test_dlc_item_never_reaches_farm_grid(self):
        grid = mock.Mock()
        self.main["farm_grid"] = grid
        self.main["next_shortfall"] = 9
        with mock.patch.object(dlc, "run") as run:
            self.main["run_choice"]("Items.Coal")
        run.assert_called_once_with("Items.Coal", 9)
        grid.assert_not_called()

    def test_dry_resource_stalls_then_is_skipped(self):
        self.w.costs = {"Unlocks.Iron": {"Items.Coal": 50}}

        def dry(item, shortfall):
            self.w.time += 700

        with mock.patch.object(dlc, "farm_once", dry):
            dlc.run("Items.Coal", 50)
            self.assertFalse(dlc.is_stalled("Items.Coal"))
            dlc.run("Items.Coal", 50)
        self.assertTrue(dlc.is_stalled("Items.Coal"))
        self.assertEqual(self.next_unlock(), (None, None))

    def test_bench_mode_ignores_dlc_costs(self):
        self.w.costs = {"Unlocks.Iron": {"Items.Coal": 50}}
        self.main["dlc_enabled"] = False
        self.assertEqual(self.next_unlock(), (None, None))

    def test_plant_decision_farms_dlc_bottleneck(self):
        self.w.costs = {"Unlocks.Rice": {"Items.Block": 2000}}
        self.w.items = {"Items.Carrot": 10 ** 7, "Items.Pumpkin": 10 ** 7, "Items.Gold": 10 ** 7, "Items.Power": 10 ** 5}
        self.main["update_amounts"]()
        self.assertEqual(self.main["plant_decision"](), "Items.Block")

    def test_floor_comes_before_mining(self):
        self.w.costs = {"Unlocks.Rice": {"Items.Block": 2000}}
        self.w.items = {"Items.Hay": 10 ** 7, "Items.Wood": 10 ** 7, "Items.Carrot": 0, "Items.Power": 10 ** 5}
        self.main["update_amounts"]()
        self.assertEqual(self.main["plant_decision"](), "Items.Carrot")


    def test_slow_resource_does_not_outrank_a_quick_one(self):
        self.w.costs = {"Unlocks.Dynamite": {"Items.Mushroom": 50000},
                        "Unlocks.Underground_Leaderboard": {"Items.Bamboo": 200000},
                        "Entities.Bamboo": {"Items.Rice": 2}}
        self.assertEqual(self.next_unlock(), ("Underground_Leaderboard", "Items.Bamboo"))
        self.assertEqual(self.main["next_shortfall"], 200000)

    def test_refused_unlock_is_not_reported_as_bought(self):
        self.w.costs = {"Unlocks.A": {"Items.Gold": 1}}
        self.w.items["Items.Gold"] = 10
        self.w.refused.add("Unlocks.A")
        self.main["update_amounts"]()
        with mock.patch("builtins.print") as said:
            self.main["auto_unlocks"]()
        said.assert_not_called()

    def test_focus_on_dlc_item_still_gets_its_prerequisite(self):
        with mock.patch.object(config, "FOCUS_CROP", "Iron"):
            self.assertEqual(self.main["plant_decision"](), "Items.Coal")


if __name__ == "__main__":
    unittest.main()
