"""Fake of the game's injected API, for offline tests only (not a game file).

World models the basics: a 32x32 field, terrain bands by depth, single-block overrides,
digging with yields, movement that does NOT wrap, inventory and a fake clock.
Subclass World in a test file to model a mechanic (rice growth, pushing mushrooms, ...).
It cannot prove how the real game behaves; only a live run can.
"""
import builtins
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MARKER = "# --- Main Execution ---"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

STEPS = {"North": (0, 1), "South": (0, -1), "East": (1, 0), "West": (-1, 0)}

API = [
    "move", "can_move", "dig", "clear", "get_ground_type", "get_entity_type",
    "get_pos_x", "get_pos_y", "get_pos_z", "get_world_size", "num_items",
    "num_unlocked", "get_cost", "unlock", "get_time", "get_tick_count",
    "do_a_flip", "quick_print", "spawn_drone", "wait_for", "has_finished",
    "measure", "plant", "harvest", "can_harvest", "till", "hover", "get_hover",
    "push", "can_push", "place", "prospect_iron", "get_hardness", "use_item",
    "change_hat", "get_water", "swap", "get_companion",
]

CURRENT = None


class Enum:
    """Items.Coal -> the string "Items.Coal". Iterating uses the current world."""

    def __init__(self, prefix):
        self._prefix = prefix

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return self._prefix + "." + name

    def __iter__(self):
        keys = list(CURRENT.costs) + list(CURRENT.items)
        return iter([k for k in keys if k.startswith(self._prefix + ".")])


class World:
    def __init__(self, size=32):
        self.size = size
        self.x = 0
        self.y = 0
        self.items = {}
        self.costs = {}        # "Unlocks.X" / "Entities.X" -> cost dict
        self.unlocked = {}     # "Unlocks.X" -> level
        self.refused = set()   # unlocks that unlock() refuses
        self.bands = [(0, "Grounds.Grassland"), (-1, "Grounds.Dirt")]  # (top z, ground)
        self.blocks = {}       # (x, y, z) -> ground
        self.dug = {}          # (x, y) -> blocks removed
        self.yields = {}       # ground -> (item, amount) per dig
        self.entities = {}     # (x, y) -> entity
        self.measures = {}     # (x, y, z) -> value
        self.actions = []      # ("move", dir) / ("dig", x, y, z) / ("clear",)
        self.printed = []
        self.time = 0.0
        self.hover_height = 1
        self.spawn_limit = 31  # extra drones beyond the main one
        self.spawned = 0

    # --- terrain ---
    def height(self, x, y):
        return 0 - self.dug.get((x, y), 0)

    def ground_at(self, x, y, z):
        if (x, y, z) in self.blocks:
            return self.blocks[(x, y, z)]
        ground = None
        for top, name in self.bands:
            if z <= top:
                ground = name
        return ground

    def _target(self, direction):
        if direction is None:
            return (self.x, self.y)
        dx, dy = STEPS[direction]
        x, y = self.x + dx, self.y + dy
        if 0 <= x < self.size and 0 <= y < self.size:
            return (x, y)
        return None

    def get_ground_type(self, direction=None):
        t = self._target(direction)
        if t is None:
            return None
        return self.ground_at(t[0], t[1], self.height(t[0], t[1]))

    def dig(self):
        ground = self.get_ground_type()
        self.time += 0.3
        self.actions.append(("dig", self.x, self.y, self.get_pos_z()))
        if ground == "Grounds.Bedrock":
            return False
        self.dug[(self.x, self.y)] = self.dug.get((self.x, self.y), 0) + 1
        self.items["Items.Block"] = self.num_items("Items.Block") + 1
        if ground in self.yields:
            item, amount = self.yields[ground]
            self.items[item] = self.num_items(item) + amount
        return True

    def clear(self):
        self.x = 0
        self.y = 0
        self.dug = {}
        self.entities = {}
        self.hover_height = 1
        self.actions.append(("clear",))

    # --- drone ---
    def can_move(self, direction):
        return self._target(direction) is not None

    def move(self, direction):
        t = self._target(direction)
        self.time += 0.03
        if t is None:
            return False
        self.x, self.y = t
        self.actions.append(("move", direction))
        return True

    def get_pos_x(self):
        return self.x

    def get_pos_y(self):
        return self.y

    def get_pos_z(self):
        return self.height(self.x, self.y)

    def get_world_size(self):
        return self.size

    def hover(self, h):
        self.hover_height = h
        return True

    def get_hover(self):
        return self.hover_height

    def do_a_flip(self):
        self.time += 1.0

    def spawn_drone(self, task, *args):
        if self.spawned >= self.spawn_limit:
            return None
        self.spawned += 1
        back = (self.x, self.y)
        task(*args)
        self.x, self.y = back
        return self.spawned

    def wait_for(self, handle):
        return None

    def has_finished(self, handle):
        return True

    # --- inventory and unlocks ---
    def num_items(self, item):
        return self.items.get(item, 0)

    def num_unlocked(self, u):
        return self.unlocked.get(u, 0)

    def get_cost(self, what):
        return dict(self.costs.get(what, {}))

    def unlock(self, u):
        cost = self.costs.get(u, {})
        if u in self.refused or not cost:
            return False
        if any(self.num_items(i) < n for i, n in cost.items()):
            return False
        for i, n in cost.items():
            self.items[i] -= n
        self.unlocked[u] = self.num_unlocked(u) + 1
        self.costs[u] = {}
        return True

    # --- plants and objects (override as needed) ---
    def get_entity_type(self, direction=None):
        t = self._target(direction)
        return self.entities.get(t)

    def till(self):
        z = self.get_pos_z()
        now = self.get_ground_type()
        self.blocks[(self.x, self.y, z)] = "Grounds.Grassland" if now == "Grounds.Soil" else "Grounds.Soil"

    def plant(self, entity):
        cost = self.costs.get(entity, {})
        if any(self.num_items(i) < n for i, n in cost.items()):
            return False
        for i, n in cost.items():
            self.items[i] -= n
        self.entities[(self.x, self.y)] = entity
        return True

    def harvest(self):
        return self.entities.pop((self.x, self.y), None) is not None

    def can_harvest(self):
        return (self.x, self.y) in self.entities

    def measure(self, direction=None):
        t = self._target(direction)
        if t is None:
            return None
        return self.measures.get((t[0], t[1], self.height(t[0], t[1])))

    def can_push(self, direction):
        return False

    def push(self, direction):
        return False

    def place(self, ground):
        return False

    def prospect_iron(self):
        return None

    def get_hardness(self, direction=None):
        return 1

    def use_item(self, item, count=1):
        return False

    def change_hat(self, hat):
        return None

    def get_water(self):
        return 1.0

    def swap(self, direction):
        return False

    def get_companion(self):
        return None

    # --- time and output ---
    def get_time(self):
        return self.time

    def get_tick_count(self):
        return int(self.time * 6070)

    def quick_print(self, text):
        self.printed.append(text)


def install(world):
    """Make `world` the live game. Call before importing any game file."""
    global CURRENT
    CURRENT = world
    for name in API:
        setattr(builtins, name, getattr(world, name))
    for prefix in ["Items", "Grounds", "Entities", "Unlocks", "Hats"]:
        setattr(builtins, prefix, Enum(prefix))
    for name in STEPS:
        setattr(builtins, name, name)
    return world


def load_main():
    """Execute main.py above its main loop and return that namespace."""
    head = (ROOT / "main.py").read_text().split(MARKER)[0]
    space = {"__name__": "main_head"}
    exec(compile(head, "main.py", "exec"), space)
    return space
