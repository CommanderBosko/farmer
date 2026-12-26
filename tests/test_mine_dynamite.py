import unittest

import game_mock

game_mock.install(game_mock.World())
import mine_dynamite

NEAR = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]


class DynamiteWorld(game_mock.World):
    """Dynamite stratum at z=-depth with Soot under it. A pit reaching it exposes it on
    every tile (probe D1: each neighbour yielded a dud on its own first dig)."""

    def __init__(self, mines=(), depth=5, size=32):
        game_mock.World.__init__(self, size)
        self.depth = depth
        self.bands = [(0, "Grounds.Grassland"), (-1, "Grounds.Dirt"), (-depth, "Grounds.Dynamite"),
                      (-depth - 1, "Grounds.Soot"), (-depth - 2, "Grounds.Rock")]
        self.mines = set(mines)
        self.stratum_digs = []  # (x, y) of every Dynamite block dug
        self.exploded = False
        self.solve_after = None  # stratum digs after which measure() reads None

    def count(self, x, y):
        return len([1 for dx, dy in NEAR if (x + dx, y + dy) in self.mines])

    def dig(self):
        tile = (self.x, self.y)
        ground = self.get_ground_type()
        result = game_mock.World.dig(self)
        if ground == "Grounds.Dynamite":
            if not self.stratum_digs:
                self.mines.discard(tile)  # the first dig is always a dud
            self.stratum_digs.append(tile)
            if tile in self.mines:
                self.exploded = True
                for x in range(self.size):
                    for y in range(self.size):
                        self.blocks[(x, y, -self.depth - 1)] = "Grounds.Rock"
            else:
                self.items["Items.Dynamite"] = self.num_items("Items.Dynamite") + 1
        elif self.get_ground_type() == "Grounds.Dynamite":
            for x in range(self.size):
                for y in range(self.size):
                    self.dug.setdefault((x, y), self.depth)
        return result

    def measure(self, direction=None):
        if self.get_ground_type() != "Grounds.Soot":
            return None
        if self.solve_after is not None and len(self.stratum_digs) >= self.solve_after:
            return None
        return self.count(self.x, self.y)


def safe_region(world, start):
    """The start tile, plus every interior neighbour of every zero reached from it."""
    reached = {start}
    queue = [start]
    for x, y in queue:
        for dx, dy in NEAR:
            tile = (x + dx, y + dy)
            if tile not in reached and all(1 <= c <= world.size - 2 for c in tile):
                reached.add(tile)
                if world.count(*tile) == 0:
                    queue.append(tile)
    return reached


class MineDynamite(unittest.TestCase):
    def run_in(self, world):
        self.w = game_mock.install(world)
        mine_dynamite.farm_dynamite()
        self.assertEqual(self.w.actions[0], ("clear",))
        self.assertEqual(self.w.actions[-1], ("clear",))
        self.assertEqual(len(self.w.printed), 1)
        return self.w

    def digs(self):
        return [a for a in self.w.actions if a[0] == "dig"]

    def test_zero_flood_never_digs_a_mine(self):
        mines = [(x, y) for x in range(32) for y in range(32) if (x * 7 + y * 13) % 29 == 0]
        world = DynamiteWorld(mines)
        self.assertEqual(world.count(16, 16), 0)
        expected = safe_region(world, (16, 16))
        self.assertGreater(len(expected), 100)
        self.run_in(world)
        self.assertFalse(world.exploded)
        self.assertEqual(sorted(world.stratum_digs), sorted(expected))
        self.assertEqual(world.num_items("Items.Dynamite"), len(expected))

    def test_nonzero_first_reading_digs_once(self):
        world = self.run_in(DynamiteWorld([(17, 17)]))
        self.assertEqual(world.stratum_digs, [(16, 16)])
        self.assertEqual(len(self.digs()), 6)  # 5 down to the stratum, then the dud
        self.assertEqual(self.digs()[-1], ("dig", 16, 16, -5))
        self.assertIn("gained=1", world.printed[0])

    def test_missing_stratum_returns(self):
        world = self.run_in(game_mock.World())
        self.assertEqual(len(self.digs()), 220)
        self.assertEqual(world.num_items("Items.Dynamite"), 0)

    def test_soot_before_dynamite_is_not_dug(self):
        world = game_mock.World()
        world.bands.append((-5, "Grounds.Soot"))
        self.run_in(world)
        self.assertEqual(len(self.digs()), 5)

    def test_gives_up_when_digging_stops_descending(self):
        world = game_mock.World()
        world.bands = [(0, "Grounds.Bedrock")]
        self.run_in(world)
        self.assertEqual(len(self.digs()), 3)

    def test_clean_stratum_digs_only_interior_tiles(self):
        world = self.run_in(DynamiteWorld())
        self.assertEqual(len(world.stratum_digs), 900)
        self.assertEqual(set(world.stratum_digs), {(x, y) for x in range(1, 31) for y in range(1, 31)})

    def test_dig_budget_stops_the_flood(self):
        world = self.run_in(DynamiteWorld(size=40))
        self.assertEqual(len(world.stratum_digs), 900)
        self.assertIn("stop=budget", world.printed[0])

    def test_centre_follows_world_size(self):
        world = self.run_in(DynamiteWorld(size=8))
        self.assertEqual(world.stratum_digs[0], (4, 4))
        self.assertEqual(len(world.stratum_digs), 36)

    def test_non_soot_ground_stops_the_flood(self):
        world = DynamiteWorld()
        world.blocks[(17, 16, -6)] = "Grounds.Rock"  # first neighbour tried
        self.run_in(world)
        self.assertEqual(world.stratum_digs, [(16, 16), (17, 16)])

    def test_measure_none_means_solved(self):
        world = DynamiteWorld()
        world.solve_after = 4
        self.run_in(world)
        self.assertEqual(len(world.stratum_digs), 4)
        self.assertIn("stop=solved", world.printed[0])

    def test_blocked_walk_never_digs_the_wrong_tile(self):
        world = DynamiteWorld()
        walk = world.move

        def stuck_after_first_dud(direction):
            if world.stratum_digs:
                return False
            return walk(direction)

        world.move = stuck_after_first_dud
        self.run_in(world)
        self.assertEqual(world.stratum_digs, [(16, 16)])
        self.assertEqual(len(self.digs()), 6)


if __name__ == "__main__":
    unittest.main()
