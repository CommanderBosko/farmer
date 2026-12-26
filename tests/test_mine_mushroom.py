"""mine_mushroom against a fake mushroom stratum."""
import unittest

import game_mock

game_mock.install(game_mock.World())
import mine_mushroom

SHROOM = "Grounds.Mushroom"
HELD = "Items.Mushroom"


class MushroomWorld(game_mock.World):
    """Stratum from z=-3 down to `bottom`. Well tiles are type 0 and all others type 1, so
    nothing matches unless a test sets a type. push() drops the top block into the
    neighbour column, where equal types both vanish for +1 Mushroom."""

    def __init__(self, size=32, bottom=-4):
        game_mock.World.__init__(self, size)
        self.bands = [(0, "Grounds.Grassland"), (-1, "Grounds.Dirt"), (-3, SHROOM),
                      (bottom - 1, "Grounds.Dirt")]
        self.kinds = {}      # (x, y, z) -> type
        self.readings = {}   # (x, y) -> types the next measure() calls there return
        self.pushes = []
        self.bumps = 0       # moves that did not move

    def kind_at(self, x, y, z):
        if (x, y, z) in self.kinds:
            return self.kinds[(x, y, z)]
        mid = self.size // 2
        if (x - mid) % 3 == 1 and (y - mid) % 3 == 1:
            return 0
        return 1

    def move(self, direction):
        moved = game_mock.World.move(self, direction)
        if not moved:
            self.bumps += 1
        return moved

    def measure(self, direction=None):
        if self.get_ground_type() != SHROOM:
            return None
        queued = self.readings.get((self.x, self.y))
        if queued:
            return queued.pop(0)
        return self.kind_at(self.x, self.y, self.get_pos_z())

    def can_push(self, direction):
        t = self._target(direction)
        if t is None or self.get_ground_type() != SHROOM:
            return False
        return self.height(t[0], t[1]) < self.get_pos_z()

    def push(self, direction):
        if not self.can_push(direction):
            return False
        here = (self.x, self.y)
        kind = self.kind_at(self.x, self.y, self.get_pos_z())
        self.pushes.append((self.x, self.y, direction))
        self.dug[here] = self.dug.get(here, 0) + 1
        t = self._target(direction)
        z = self.height(t[0], t[1])
        if self.ground_at(t[0], t[1], z) == SHROOM and self.kind_at(t[0], t[1], z) == kind:
            self.dug[t] = self.dug.get(t, 0) + 1
            self.items[HELD] = self.num_items(HELD) + 1
        else:
            self.dug[t] = self.dug.get(t, 0) - 1
            self.blocks[(t[0], t[1], z + 1)] = SHROOM
            self.kinds[(t[0], t[1], z + 1)] = kind
        return True


class AllAlike(MushroomWorld):
    def kind_at(self, x, y, z):
        return 2


class BlockedAfterDig(MushroomWorld):
    """The step from the first well onto its East neighbour fails once the well is dug."""

    def move(self, direction):
        if (self.x, self.y) == (17, 17) and direction == "East" and self.height(17, 17) <= -4:
            return False
        return MushroomWorld.move(self, direction)


def digs(world):
    return [a for a in world.actions if a[0] == "dig"]


class Mushroom(unittest.TestCase):
    def run_in(self, world, target):
        game_mock.install(world)
        mine_mushroom.farm_mushroom(target)
        self.assertEqual(world.actions[0], ("clear",))
        self.assertEqual(world.actions[-1], ("clear",))
        self.assertEqual(len(world.printed), 1)
        return world

    def test_no_stratum_leaves_after_76_digs(self):
        w = self.run_in(game_mock.World(), 0)
        self.assertEqual(len(digs(w)), 76)
        self.assertEqual(set((a[1], a[2]) for a in digs(w)), {(16, 16)})
        self.assertEqual(w.num_items(HELD), 0)

    def test_matching_types_merge_once(self):
        w = MushroomWorld()
        w.kinds[(18, 17, -3)] = 0
        self.run_in(w, 0)
        self.assertEqual(w.pushes, [(18, 17, "West")])
        self.assertEqual(w.num_items(HELD), 1)

    def test_mismatched_live_top_not_pushed(self):
        w = MushroomWorld()
        w.readings[(18, 17)] = [0, 3]   # surveyed as a match, different when revisited
        self.run_in(w, 0)
        self.assertEqual(w.readings[(18, 17)], [])
        self.assertEqual(w.pushes, [])
        self.assertEqual(w.num_items(HELD), 0)

    def test_stops_at_target(self):
        w = self.run_in(AllAlike(32, -10), 3)
        self.assertEqual(w.num_items(HELD), 3)

    def test_no_limit_hunts_all_25_wells(self):
        w = self.run_in(AllAlike(32, -10), 0)
        wells = set()
        for x, y, direction in w.pushes:
            dx, dy = game_mock.STEPS[direction]
            wells.add((x + dx, y + dy))
        offsets = [17, 20, 23, 26, 29]
        self.assertEqual(wells, set((x, y) for x in offsets for y in offsets))
        self.assertEqual(w.num_items(HELD), len(w.pushes))

    def test_target_already_held_digs_nothing(self):
        w = AllAlike()
        w.items[HELD] = 5
        self.run_in(w, 5)
        self.assertEqual(digs(w), [])

    def test_small_world_stays_inside_the_field(self):
        w = self.run_in(AllAlike(16, -10), 0)
        self.assertEqual(w.bumps, 0)
        self.assertTrue(w.num_items(HELD) > 0)

    def test_blocked_move_ends_the_hunt(self):
        w = BlockedAfterDig()
        w.kinds[(18, 17, -3)] = 0
        self.run_in(w, 0)
        self.assertEqual(w.pushes, [])
        self.assertNotIn((20, 17), set((a[1], a[2]) for a in digs(w)))
        self.assertIn("blocked", w.printed[0])


if __name__ == "__main__":
    unittest.main()
