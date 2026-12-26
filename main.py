import config
import dlc

# --- Configuration ---
FOCUS_CROP_MAP = {
	"Hay": Items.Hay,
	"Wood": Items.Wood,
	"Carrot": Items.Carrot,
	"Pumpkin": Items.Pumpkin,
	"Cactus": Items.Cactus,
	"Maze": Items.Gold,
	"Sunflower": Items.Power,
	"Bones": Items.Bone,
	"Block": Items.Block,
	"Coal": Items.Coal,
	"Iron": Items.Iron,
	"Quartz": Items.Quartz,
	"Rice": Items.Rice,
	"Mushroom": Items.Mushroom,
	"Dynamite": Items.Dynamite,
	"Bamboo": Items.Bamboo,
}

# config.COMPANION_CROP -> the primary plant we harvest for that resource. Only these
# three plants expose a get_companion() preference (Cactus/Pumpkin/Sunflower return
# None), so only these three can be companion-farmed.
COMPANION_ENTITY_MAP = {
	"Hay": Entities.Grass,
	"Wood": Entities.Tree,
	"Carrot": Entities.Carrot,
}

# --- Global State ---
hay = 0
wood = 0
carrot = 0
pumpkin = 0
cactus = 0
weird_substance = 0
fertilizer = 0
water = 0
power = 0
gold = 0
bones = 0
loop_counter = 0 # New: Global counter for loop iterations
last_bones_loop = 0 # Loop index of the last bones run (throttle for farm_bones)
dlc_enabled = True # Mining unlocks are pursued; the bench sets this False
next_shortfall = 0 # Amount missing of the current bottleneck, set by get_next_unlock()

# Bone snake state: tail length (= apples eaten) and the current apple position,
# updated per move by bones_step() so farm_bones() can stop at an exact tail length.
bone_tail = 0
bone_apple_x = 0
bone_apple_y = 0

# Map Items enum to readable names for printing
ITEM_NAMES = {
	Items.Hay: "Hay",
	Items.Wood: "Wood",
	Items.Carrot: "Carrot",
	Items.Pumpkin: "Pumpkin",
	Items.Cactus: "Cactus",
	Items.Weird_Substance: "Weird_Substance",
	Items.Power: "Power",
	Items.Gold: "Gold",
	Items.Bone: "Bones",
	Items.Block: "Block",
	Items.Coal: "Coal",
	Items.Iron: "Iron",
	Items.Quartz: "Quartz",
	Items.Rice: "Rice",
	Items.Mushroom: "Mushroom",
	Items.Dynamite: "Dynamite",
	Items.Bamboo: "Bamboo",
}
# New: Map Unlocks enum to readable names
UNLOCK_NAMES = {
	# Tier 1 – Hay-cost unlocks
	Unlocks.Loops: "Loops",
	Unlocks.Plant: "Plant",
	Unlocks.Hats: "Hats",
	Unlocks.Speed: "Speed",
	Unlocks.Senses: "Senses",
	Unlocks.Grass: "Grass",
	# Tier 2 – Wood-cost unlocks
	Unlocks.Carrots: "Carrots",
	Unlocks.Fertilizer: "Fertilizer",
	Unlocks.Watering: "Watering",
	# Tier 3 – Carrot-cost unlocks
	Unlocks.Variables: "Variables",
	Unlocks.Functions: "Functions",
	Unlocks.Import: "Import",
	Unlocks.Lists: "Lists",
	Unlocks.Sunflowers: "Sunflowers",
	Unlocks.Trees: "Trees",
	Unlocks.Pumpkins: "Pumpkins",
	# Tier 4 – Pumpkin-cost unlocks
	Unlocks.Expand: "Expand",
	Unlocks.Utilities: "Utilities",
	Unlocks.Timing: "Timing",
	Unlocks.Costs: "Costs",
	Unlocks.Dictionaries: "Dictionaries",
	Unlocks.Polyculture: "Polyculture",
	Unlocks.Auto_Unlock: "Auto_Unlock",
	Unlocks.Cactus: "Cactus",
	# Tier 5 – Cactus-cost unlocks
	Unlocks.Dinosaurs: "Dinosaurs",
	Unlocks.Mazes: "Mazes",
}

# New: Prerequisite mapping for stock checks
PREREQUISITES = {
	Items.Wood: [(Items.Hay, config.MIN_PREREQ_STOCK)],
	Items.Carrot: [(Items.Hay, config.MIN_PREREQ_STOCK), (Items.Wood, config.MIN_PREREQ_STOCK)],
	Items.Pumpkin: [(Items.Carrot, config.MIN_PREREQ_STOCK)],
	Items.Cactus: [(Items.Pumpkin, config.MIN_PREREQ_STOCK)],
	Items.Weird_Substance: [(Items.Cactus, config.MIN_PREREQ_STOCK)],
}


# --- Functions ---

def get_amount(item):
	if item == Items.Hay:
		return hay
	if item == Items.Wood:
		return wood
	if item == Items.Carrot:
		return carrot
	if item == Items.Pumpkin:
		return pumpkin
	if item == Items.Cactus:
		return cactus
	if item == Items.Weird_Substance:
		return weird_substance
	if item == Items.Fertilizer:
		return fertilizer
	if item == Items.Water:
		return water
	if item == Items.Power:
		return power
	if item == Items.Gold:
		return gold
	if item == Items.Bone:
		return bones
	return num_items(item) # everything else (mining resources) is read live

def is_blocked(u):
	return str(u)[8:] in config.DLC_BLOCKED

def needs_dlc(cost):
	for item in cost:
		if dlc.is_dlc(item):
			return True
	return False

def dlc_unlocks_remain():
	for u in Unlocks:
		cost = get_cost(u)
		if cost and not is_blocked(u) and needs_dlc(cost):
			return True
	return False

def get_next_unlock():
	# The unlock we're progressing toward = the reachable, non-maxed unlock that needs
	# the least farming time (dlc.seconds_for each missing item). Returns
	# (name, bottleneck_item) with the "Unlocks." prefix stripped, the bottleneck being
	# the item that takes longest, and stores its missing amount in next_shortfall.
	# Returns (None, None) when nothing is left to work toward.
	global next_shortfall
	best_name = None
	best_item = None
	best_short = 0
	best_seconds = 0
	for u in Unlocks:
		cost = get_cost(u)
		if not cost or is_blocked(u):
			continue  # maxed, or on the agreed blocked list
		if not dlc_enabled and needs_dlc(cost):
			continue
		short = 0
		short_item = None
		slowest = 0
		total = 0
		usable = True
		for item in cost:
			gap = cost[item] - get_amount(item)
			if gap > 0:
				if not dlc.can_farm(item) or dlc.is_stalled(dlc.resolve(item, gap)):
					usable = False
				seconds = dlc.seconds_for(item, gap)
				total += seconds
				if seconds > slowest:
					slowest = seconds
					short = gap
					short_item = item
		# short == 0: already affordable, so auto_unlocks() handles it. If unlock()
		# refused it, steering at it would freeze all progress.
		if not usable or short == 0:
			continue
		if best_name == None or total < best_seconds:
			best_seconds = total
			best_short = short
			best_name = str(u)[8:]  # drop the "Unlocks." prefix
			best_item = short_item
	next_shortfall = best_short
	return best_name, best_item

def plant_decision():
	# Helper to check prerequisite stock
	def check_stock(crop_to_plant):
		progress = True
		while progress:
			progress = False
			if crop_to_plant in PREREQUISITES:
				for prereq_item, required_amount in PREREQUISITES[crop_to_plant]:
					if get_amount(prereq_item) < required_amount:
						crop_to_plant = prereq_item
						progress = True
						break
		return crop_to_plant

	if config.FOCUS_CROP and config.FOCUS_CROP in FOCUS_CROP_MAP:
		focus = FOCUS_CROP_MAP[config.FOCUS_CROP]
		if dlc.is_dlc(focus):
			return dlc.resolve(focus, 0) # no Rice, no Bamboo: prerequisites still apply
		return focus # Focus mode bypasses stock checks

	# Energy floor (always first): power doubles drone speed, so keep it topped up to
	# MIN_POWER_STOCK before anything else. Guard with a carrot buffer so sunflower mode
	# can't deadlock (seeds cost carrots: no carrots -> no sunflowers -> no power).
	if num_unlocked(Unlocks.Sunflowers) > 0 and power < config.MIN_POWER_STOCK and carrot >= config.MIN_CARROT_FOR_SUNFLOWER:
		return Items.Power

	# Optional manual gold push: when MIN_GOLD_STOCK is set, prioritize mazes until met.
	if config.MIN_GOLD_STOCK > 0 and gold < config.MIN_GOLD_STOCK and num_unlocked(Unlocks.Mazes) > 0:
		n_substance = get_world_size() * 2 ** (num_unlocked(Unlocks.Mazes) - 1)
		if weird_substance >= n_substance:
			return Items.Gold

	# While mining unlocks remain, keep base stocks healthy: mining takes long stretches
	# away from the farm.
	if dlc_enabled and dlc_unlocks_remain():
		if carrot < config.DLC_CARROT_FLOOR:
			return check_stock(Items.Carrot)
		if pumpkin < config.DLC_PUMPKIN_FLOOR:
			return check_stock(Items.Pumpkin)
		if gold < config.DLC_GOLD_FLOOR and num_unlocked(Unlocks.Mazes) > 0:
			n_substance = get_world_size() * 2 ** (num_unlocked(Unlocks.Mazes) - 1)
			if weird_substance >= n_substance:
				return Items.Gold

	# Steer toward the next unlock: farm ONLY the resource it's most short of, so all
	# effort goes to the upgrade we're chasing (matches the "for Unlock:" status line).
	# No throttling and no balancing while unlocks remain - balancing is the post-unlock
	# fallback only. The single gate is each resource's real prerequisite:
	#  - Bones: build the cactus buffer first if low (apples cost cactus); else run the
	#    snake every loop (no throttle) until the unlock is affordable.
	#  - Gold: run a maze if there's enough weird substance; otherwise farm pumpkins
	#    (fertilizing them regenerates substance) while fertilizer lasts.
	#  - Any crop: farm it through check_stock (so a prerequisite is built first).
	# When all unlocks are maxed, get_next_unlock() returns (None, None) -> pure balance.
	unlock_name, target_item = get_next_unlock()
	if target_item != None:
		if dlc.is_dlc(target_item):
			return dlc.resolve(target_item, next_shortfall)
		elif target_item == Items.Bone:
			if num_unlocked(Unlocks.Dinosaurs) > 0:
				if cactus < config.MIN_CACTUS_FOR_BONES:
					return check_stock(Items.Cactus)
				return Items.Bone
		elif target_item == Items.Gold:
			if num_unlocked(Unlocks.Mazes) > 0:
				n_substance = get_world_size() * 2 ** (num_unlocked(Unlocks.Mazes) - 1)
				if weird_substance >= n_substance:
					return Items.Gold
				# Not enough substance for a maze. Weird_Substance is a side effect of
				# fertilizing, so farm pumpkins to regenerate it - but only while we hold
				# fertilizer (no auto-trade exists, so with 0 fertilizer this can't make
				# more; fall through to the balance then rather than deadlock on pumpkins).
				if fertilizer > 0:
					return check_stock(Items.Pumpkin)
		else:
			return check_stock(target_item)

	# Steady state: farm whichever resource is lowest. Bones and Gold only enter the
	# race when they're actually farmable right now (bones: throttled + cactus buffer;
	# gold: enough weird substance for one maze run). Crops still go through check_stock
	# so a lowest crop can't be planted below its prerequisite (e.g. pumpkin vs carrot).
	amounts = []
	actions = []
	amounts.append(hay)
	actions.append(Items.Hay)
	amounts.append(wood)
	actions.append(Items.Wood)
	amounts.append(carrot)
	actions.append(Items.Carrot)
	amounts.append(pumpkin)
	actions.append(Items.Pumpkin)
	amounts.append(cactus)
	actions.append(Items.Cactus)
	if num_unlocked(Unlocks.Dinosaurs) > 0 and cactus >= config.MIN_CACTUS_FOR_BONES and loop_counter - last_bones_loop >= config.BONES_LOOP_INTERVAL:
		amounts.append(bones)
		actions.append(Items.Bone)
	if num_unlocked(Unlocks.Mazes) > 0:
		n_substance = get_world_size() * 2 ** (num_unlocked(Unlocks.Mazes) - 1)
		if weird_substance >= n_substance:
			amounts.append(gold)
			actions.append(Items.Gold)

	best = 0
	i = 1
	while i < len(amounts):
		if amounts[i] < amounts[best]:
			best = i
		i += 1
	choice = actions[best]

	if choice == Items.Bone:
		return Items.Bone
	if choice == Items.Gold:
		return Items.Gold
	return check_stock(choice)

def can_afford(cost):
	# True only if the cost dict is non-empty and we hold enough of EVERY item in it.
	# Handles multi-resource costs (e.g. Top_Hat) and any payment item, unlike the old
	# single-required_item check that silently skipped bones-cost unlocks (Polyculture).
	if not cost:
		return False
	for item in cost:
		if get_amount(item) < cost[item]:
			return False
	return True

def auto_unlocks():
	# Buy any unlock we can fully afford. get_cost() returns the next level's cost (an
	# empty dict once maxed), so this both closes the Polyculture/Top_Hat/Remains gap and
	# keeps repeatable unlocks leveling. update_amounts() resyncs after each purchase.
	for u in Unlocks:
		if is_blocked(u):
			continue
		cost = get_cost(u)
		if can_afford(cost):
			if unlock(u):
				print("Unlocked " + str(u))
				update_amounts()

def update_amounts():
	global hay
	global wood
	global carrot
	global pumpkin
	global cactus
	global weird_substance
	global fertilizer
	global water
	global power
	global gold
	global bones
	hay = num_items(Items.Hay)
	wood = num_items(Items.Wood)
	carrot = num_items(Items.Carrot)
	pumpkin = num_items(Items.Pumpkin)
	cactus = num_items(Items.Cactus)
	weird_substance = num_items(Items.Weird_Substance)
	fertilizer = num_items(Items.Fertilizer)
	water = num_items(Items.Water)
	power = num_items(Items.Power)
	gold = num_items(Items.Gold)
	# Items.Bone only exists once Dinosaurs is unlocked; guard to avoid an error.
	if num_unlocked(Unlocks.Dinosaurs) > 0:
		bones = num_items(Items.Bone)
	else:
		bones = 0

def farm(crop_choice, x, y):
	if crop_choice == Items.Hay:
		harvest()
		if get_ground_type() != Grounds.Grassland:
			till()

	elif crop_choice == Items.Wood:
		harvest()
		if (x % 2 == 0 and y % 2 == 0) or (x % 2 == 1 and y % 2 == 1):
			if get_ground_type() != Grounds.Soil:
				till()
			if config.MIN_WATER_LEVEL > 0 and get_water() < config.MIN_WATER_LEVEL and get_amount(Items.Water) > 0:
				use_item(Items.Water)
			if get_entity_type() != Entities.Tree:
				till()
				if get_ground_type() != Grounds.Soil:
					till()
				plant(Entities.Tree)
		else:
			if get_amount(Items.Hay) <= get_amount(Items.Carrot):
				if get_ground_type() != Grounds.Grassland:
					till()
			else:
				if get_ground_type() != Grounds.Soil:
					till()
				if config.MIN_WATER_LEVEL > 0 and get_water() < config.MIN_WATER_LEVEL and get_amount(Items.Water) > 0:
					use_item(Items.Water)
				if get_entity_type() != Entities.Carrot:
					till()
					if get_ground_type() != Grounds.Soil:
						till()
					plant(Entities.Carrot)

	elif crop_choice == Items.Carrot:
		if can_harvest():
			harvest()
		if get_ground_type() != Grounds.Soil:
			till()
		if config.MIN_WATER_LEVEL > 0 and get_water() < config.MIN_WATER_LEVEL and get_amount(Items.Water) > 0:
			use_item(Items.Water)
		if get_entity_type() != Entities.Carrot:
			till()
			if get_ground_type() != Grounds.Soil:
				till()
			plant(Entities.Carrot)

	elif crop_choice == Items.Pumpkin:
		# Collect anything that ripened since the last pass.
		if can_harvest():
			harvest()
		if get_ground_type() != Grounds.Soil:
			till()
		# Sweep: an empty plot AND a dead pumpkin both fail this check (a dead pumpkin
		# is Entities.Dead_Pumpkin, not Entities.Pumpkin). plant() auto-replaces a dead
		# or ungrown pumpkin, so this single branch both fills empties and clears the
		# ~20% that die at maturity - every visit, so dead pumpkins can't pile up.
		# NEVER plant on a living pumpkin: that resets its growth (see pumpkin mega
		# mechanic). Gated by the carrot reserve - pumpkins cost 256 Carrot each.
		if get_entity_type() != Entities.Pumpkin:
			while get_water() < 1 and num_items(Items.Water) > 0:
				use_item(Items.Water)
			if num_items(Items.Carrot) >= config.MIN_CARROT_FOR_PUMPKIN:
				plant(Entities.Pumpkin)
		# Only block-wait while we HAVE fertilizer: a few +2s uses ripen a tile fast,
		# so neighbours finish together and merge into giants. With no fertilizer we do
		# NOT idle here - do_a_flip growth is far too slow, and idling makes the whole
		# pass crawl so dead pumpkins linger between sweeps. Instead we leave the tile
		# to grow on its own across passes and harvest/sweep it on a later visit.
		if num_items(Items.Fertilizer) > 0:
			pumpkin_iter = 0
			while not can_harvest():
				if pumpkin_iter >= config.PUMPKIN_MAX_WAIT:
					break
				if num_items(Items.Fertilizer) <= 0:
					break
				pumpkin_iter += 1
				use_item(Items.Fertilizer)
				# If it died mid-grow, replace it so we don't leave a dead tile.
				if get_entity_type() != Entities.Pumpkin:
					if num_items(Items.Carrot) >= config.MIN_CARROT_FOR_PUMPKIN:
						plant(Entities.Pumpkin)

def goto_sw():
	while get_pos_y() > 0:
		move(South)
	while get_pos_x() > 0:
		move(West)

def farm_grid(crop_choice, start_x, end_x):
	update_amounts()
	world_size = get_world_size()
	goto_sw()
	for i in range(start_x):
		move(East)
	for x in range(start_x, end_x):
		if (x - start_x) % 2 == 0:
			for y in range(world_size):
				farm(crop_choice, x, y)
				if y < world_size - 1:
					move(North)
		else:
			for y in range(world_size - 1, -1, -1):
				farm(crop_choice, x, y)
				if y > 0:
					move(South)
		if x < end_x - 1:
			move(East)

def plant_cactus_strip(start_x, end_x):
	world_size = get_world_size()
	goto_sw()
	for _ in range(start_x):
		move(East)
	for x in range(start_x, end_x):
		if (x - start_x) % 2 == 0:
			for y in range(world_size):
				if can_harvest():
					harvest()
				if get_ground_type() != Grounds.Soil:
					till()
				if get_entity_type() != Entities.Cactus:
					plant(Entities.Cactus)
				if y < world_size - 1:
					move(North)
		else:
			for y in range(world_size - 1, -1, -1):
				if can_harvest():
					harvest()
				if get_ground_type() != Grounds.Soil:
					till()
				if get_entity_type() != Entities.Cactus:
					plant(Entities.Cactus)
				if y > 0:
					move(South)
		if x < end_x - 1:
			move(East)

def wait_cactus_strip(start_x, end_x):
	world_size = get_world_size()
	all_ready = False
	while not all_ready:
		all_ready = True
		goto_sw()
		for _ in range(start_x):
			move(East)
		for x in range(start_x, end_x):
			if (x - start_x) % 2 == 0:
				for y in range(world_size):
					if not can_harvest():
						all_ready = False
					if y < world_size - 1:
						move(North)
			else:
				for y in range(world_size - 1, -1, -1):
					if not can_harvest():
						all_ready = False
					if y > 0:
						move(South)
			if x < end_x - 1:
				move(East)

def sort_cactus_rows(start_row, end_row):
	world_size = get_world_size()
	goto_sw()
	for _ in range(start_row):
		move(North)
	for row in range(start_row, end_row):
		for _ in range(world_size - 1):
			swapped = False
			for col in range(world_size - 1):
				if measure() > measure(East):
					swap(East)
					swapped = True
				move(East)
			for col in range(world_size - 1):
				move(West)
			if not swapped:
				break
		if row < end_row - 1:
			move(North)

def sort_cactus_cols(start_col, end_col):
	world_size = get_world_size()
	goto_sw()
	for _ in range(start_col):
		move(East)
	for col in range(start_col, end_col):
		for _ in range(world_size - 1):
			swapped = False
			for row in range(world_size - 1):
				if measure() > measure(North):
					swap(North)
					swapped = True
				move(North)
			for row in range(world_size - 1):
				move(South)
			if not swapped:
				break
		if col < end_col - 1:
			move(East)

def farm_cactus():
	world_size = get_world_size()
	num_drones = min(config.NUM_DRONES, world_size)
	base = world_size // num_drones
	remainder = world_size % num_drones

	# Plant
	drones = []
	cur = 0
	for i in range(num_drones - 1):
		if i < remainder:
			width = base + 1
		else:
			width = base
		drones.append(spawn_drone(plant_cactus_strip, cur, cur + width))
		cur = cur + width
	plant_cactus_strip(cur, world_size)
	for d in drones:
		wait_for(d)

	# Wait until all harvestable
	drones = []
	cur = 0
	for i in range(num_drones - 1):
		if i < remainder:
			width = base + 1
		else:
			width = base
		drones.append(spawn_drone(wait_cactus_strip, cur, cur + width))
		cur = cur + width
	wait_cactus_strip(cur, world_size)
	for d in drones:
		wait_for(d)

	# Sort rows
	drones = []
	cur = 0
	for i in range(num_drones - 1):
		if i < remainder:
			width = base + 1
		else:
			width = base
		drones.append(spawn_drone(sort_cactus_rows, cur, cur + width))
		cur = cur + width
	sort_cactus_rows(cur, world_size)
	for d in drones:
		wait_for(d)

	# Sort columns
	drones = []
	cur = 0
	for i in range(num_drones - 1):
		if i < remainder:
			width = base + 1
		else:
			width = base
		drones.append(spawn_drone(sort_cactus_cols, cur, cur + width))
		cur = cur + width
	sort_cactus_cols(cur, world_size)
	for d in drones:
		wait_for(d)

	# Harvest cascade from SW corner
	goto_sw()
	harvest()

def maze_goto(tx, ty):
	# Plain directional walk to (tx, ty). Used BEFORE the maze is grown, when the
	# whole grid is open ground, so move() never overshoots (it stops at the edge)
	# and no wall blocks it. Guarded against an infinite loop just in case.
	n = get_world_size()
	guard = 0
	while get_pos_x() != tx and guard < 4 * n:
		guard += 1
		if get_pos_x() < tx:
			move(East)
		else:
			move(West)
	guard = 0
	while get_pos_y() != ty and guard < 4 * n:
		guard += 1
		if get_pos_y() < ty:
			move(North)
		else:
			move(South)

def maze_solver(gold_start):
	# Left-hand wall-follow from the drone's current tile to the single Treasure.
	# Spawned at a perimeter point BEFORE the maze grows: pre-maze it harmlessly
	# circles on open ground, then follows walls once they appear (verified live).
	# Bails the instant another solver harvests the treasure — num_items(Items.Gold)
	# is a LIVE SHARED inventory across drones (verified), so the loser tail is ~0.
	# Directions cycle: North=0, East=1, South=2, West=3.
	n = get_world_size()
	DIRS = [North, East, South, West]
	facing = 0
	max_steps = n * n * 4
	steps = 0
	while steps < max_steps:
		if get_entity_type() == Entities.Treasure:
			harvest()
			return
		if num_items(Items.Gold) > gold_start:
			return  # another corner drone already won this maze
		steps += 1
		left = (facing - 1) % 4
		if move(DIRS[left]):
			facing = left
		elif move(DIRS[facing]):
			pass  # moved straight, keep facing
		else:
			facing = (facing + 1) % 4

def farm_maze_single(n_substance):
	# Original single-drone solve: grow the maze from a bush and wall-follow it.
	clear()
	if get_entity_type() != Entities.Bush:
		if get_ground_type() != Grounds.Grassland:
			till()
		plant(Entities.Bush)
	use_item(Items.Weird_Substance, n_substance)

	DIRS = [North, East, South, West]
	facing = 0  # start facing North
	max_steps = get_world_size() * get_world_size() * 4
	steps = 0

	while get_entity_type() != Entities.Treasure:
		if steps >= max_steps:
			break  # safety valve — bail out if maze takes too long
		steps += 1
		left = (facing - 1) % 4
		if move(DIRS[left]):
			facing = left
		elif move(DIRS[facing]):
			pass  # moved straight, keep facing
		else:
			facing = (facing + 1) % 4

	if get_entity_type() == Entities.Treasure:
		harvest()

	clear()

def maze_perimeter_pos(t, n):
	# Map perimeter index t in [0, 4*(n-1)) to an (x, y) edge tile, walking the
	# border: bottom W->E, right S->N, top E->W, left N->S. Index 0 is the origin
	# (0, 0). Used to spread solver drones evenly around the field edge.
	side = n - 1
	if t < side:
		return [t, 0]
	if t < 2 * side:
		return [side, t - side]
	if t < 3 * side:
		return [side - (t - 2 * side), side]
	return [0, side - (t - 3 * side)]

def farm_maze():
	# Determine how much Weird_Substance to use for this maze
	n_substance = get_world_size() * 2 ** (num_unlocked(Unlocks.Mazes) - 1)

	# Only attempt if we have enough Weird_Substance
	if get_amount(Items.Weird_Substance) < n_substance:
		return

	n = get_world_size()
	perimeter = 4 * (n - 1)
	num_solvers = config.MAZE_DRONES
	if num_solvers > 32:
		num_solvers = 32
	if num_solvers > perimeter:
		num_solvers = perimeter
	if num_solvers < 2 or n < 2:
		farm_maze_single(n_substance)
		return

	# Parallel perimeter solve. Drop a solver at num_solvers points evenly spaced
	# around the field edge (on open ground, BEFORE the maze exists — walls would
	# block placement afterwards), then grow the maze from the origin and solve from
	# there too. Every solver wall-follows the one maze; whichever's entry point sits
	# nearest the treasure on the wall-following circuit wins and harvests, and the
	# rest bail the instant num_items(Gold) jumps. More points = shorter worst-case
	# arc = faster, with diminishing returns. (num_solvers == 4 lands on the corners.)
	gold_start = num_items(Items.Gold)
	clear()

	drones = []
	for i in range(1, num_solvers):
		t = i * perimeter // num_solvers
		p = maze_perimeter_pos(t, n)
		maze_goto(p[0], p[1])
		drones.append(spawn_drone(maze_solver, gold_start))

	# Parent: origin (perimeter index 0), grow the maze from a bush, then solve here
	maze_goto(0, 0)
	if get_entity_type() != Entities.Bush:
		if get_ground_type() != Grounds.Grassland:
			till()
		plant(Entities.Bush)
	use_item(Items.Weird_Substance, n_substance)
	maze_solver(gold_start)

	for d in drones:
		wait_for(d)

	# Reset farm to a clean farmable state regardless of outcome
	clear()

def bones_step(direction):
	# One snake move along the Hamiltonian cycle, counting apples as we go: if the
	# head lands on the tracked apple it was eaten, so grow the tail and re-measure
	# the next one. measure() returns the next apple position (one apple at a time).
	global bone_tail
	global bone_apple_x
	global bone_apple_y
	# Precise stop: once the target tail is reached, stop moving so the rest of the
	# lap is no-ops and we cash out at EXACTLY the target. Without this the per-lap
	# target check overshoots by a whole lap (~40+ apples near a full board), which
	# can blow past the ~1023 self-collision point and kill the bot.
	if bone_tail >= config.BONES_TARGET_TAIL:
		return
	move(direction)
	if get_pos_x() == bone_apple_x and get_pos_y() == bone_apple_y:
		bone_tail += 1
		bone_apple_x, bone_apple_y = measure()

def farm_bones():
	# Single-drone snake: wear the Dinosaur hat and sweep the field eating apples
	# (each costs 64 Cactus) until the tail reaches config.BONES_TARGET_TAIL, then
	# unequip to cash out ~Polyculture_multiplier * tail**2 as Items.Bone (live-
	# calibrated ~40x: tail 500 -> ~10M bones). Validated live (bench can't equip hats).
	#
	# Path = a Hamiltonian cycle with the bottom row (y=0) reserved as a return lane,
	# so it covers every tile and returns to (0,0); repeated laps grow the snake. The
	# tail trails behind on the cycle, so there is no self-collision until the tail
	# nearly fills the field (~1024 tiles). Requires an EVEN world size.
	global bone_tail
	global bone_apple_x
	global bone_apple_y
	n = get_world_size()
	if n % 2 != 0:
		return  # odd size: skip (would need set_world_size to make it even)
	clear()
	# The snake path is relative to the origin (0,0). In the main loop the drone is
	# left mid-field by the previous farm pass, so without this the snake starts
	# offset, tangles into its own tail, and dies (halting the whole bot).
	goto_sw()
	change_hat(Hats.Dinosaur_Hat)
	bone_apple_x, bone_apple_y = measure()
	bone_tail = 0
	# Safety valve: cap laps so a counter glitch can never grow the tail into the
	# collision zone (~380 laps fills the field). Reaching the target takes far fewer
	# laps (~2.7 apples/lap, so ~185 laps for tail 500); the cap only matters if the
	# apple count stalls. tail ~2.7*cap stays well under the field at cap=300.
	lap = 0
	while bone_tail < config.BONES_TARGET_TAIL and lap < 300:
		lap += 1
		bones_step(North)                # (0,0) -> (0,1): enter the comb
		for x in range(n):
			if x % 2 == 0:
				for k in range(n - 2):
					bones_step(North)
			else:
				for k in range(n - 2):
					bones_step(South)
			if x < n - 1:
				bones_step(East)
		bones_step(South)                # drop to the return lane (y=0)
		for k in range(n - 1):
			bones_step(West)             # run home along row 0 to (0,0)
	change_hat(Hats.Pumpkin_Hat)         # unequip -> cash out tail**2 (* multiplier)
	clear()                              # leave a clean field for the next crop

# A Sunflower_Seed costs up to 6 Carrots (see GetItemCosts in-game); plant() auto-buys
# the seed from Carrots. Only plant when we can afford the most expensive seed level —
# otherwise the game warns "Didn't have the required items to plant Entities.Sunflower"
# and the tile is left empty. num_items reads live inventory so it stays accurate as the
# strip consumes carrots cell by cell across drones.
MAX_SUNFLOWER_SEED_COST = 6

def plant_sunflower_cell():
	if num_items(Items.Carrot) >= MAX_SUNFLOWER_SEED_COST:
		plant(Entities.Sunflower)

def farm_sunflower_strip(start_x, end_x):
	world_size = get_world_size()
	goto_sw()
	for _ in range(start_x):
		move(East)
	for x in range(start_x, end_x):
		if (x - start_x) % 2 == 0:
			for y in range(world_size):
				if get_ground_type() != Grounds.Soil:
					till()
				if config.MIN_WATER_LEVEL > 0 and get_water() < config.MIN_WATER_LEVEL and get_amount(Items.Water) > 0:
					use_item(Items.Water)
				if get_entity_type() != Entities.Sunflower:
					if can_harvest():
						harvest()
					till()
					if get_ground_type() != Grounds.Soil:
						till()
					plant_sunflower_cell()
				elif can_harvest():
					harvest()
					if get_ground_type() != Grounds.Soil:
						till()
					plant_sunflower_cell()
				if y < world_size - 1:
					move(North)
		else:
			for y in range(world_size - 1, -1, -1):
				if get_ground_type() != Grounds.Soil:
					till()
				if config.MIN_WATER_LEVEL > 0 and get_water() < config.MIN_WATER_LEVEL and get_amount(Items.Water) > 0:
					use_item(Items.Water)
				if get_entity_type() != Entities.Sunflower:
					if can_harvest():
						harvest()
					till()
					if get_ground_type() != Grounds.Soil:
						till()
					plant_sunflower_cell()
				elif can_harvest():
					harvest()
					if get_ground_type() != Grounds.Soil:
						till()
					plant_sunflower_cell()
				if y > 0:
					move(South)
		if x < end_x - 1:
			move(East)

def farm_sunflower():
	world_size = get_world_size()
	num_drones = min(config.NUM_DRONES, world_size)
	base = world_size // num_drones
	remainder = world_size % num_drones
	drones = []
	cur = 0
	for i in range(num_drones - 1):
		if i < remainder:
			width = base + 1
		else:
			width = base
		drones.append(spawn_drone(farm_sunflower_strip, cur, cur + width))
		cur = cur + width
	farm_sunflower_strip(cur, world_size)
	for d in drones:
		wait_for(d)

# --- Companion (Polyculture) farming ---
# Stage 1: deterministic "triplet" — for each tile, ensure the primary plant, read its
# companion preference, place that companion at the requested tile, return, and harvest
# the primary for the Polyculture multiplier. Single-drone. Companion preference is
# known immediately at plant and is stable per plant, so we measure once per visit.
# Coordinates from get_companion() are ABSOLUTE and WRAP at grid edges, so navigation
# uses goto_xy() (wrap-aware shortest path), NOT the no-wrap strip guards used elsewhere.

# Per-sweep movement counter, so triplet vs chain can be compared on moves/harvest.
companion_moves = 0

def companion_item(primary):
	# The Items resource harvested from each primary plant (for yield reporting).
	if primary == Entities.Grass:
		return Items.Hay
	if primary == Entities.Carrot:
		return Items.Carrot
	return Items.Wood

def cmove(d):
	# move() with a counter, so we can measure moves-per-harvest live.
	global companion_moves
	companion_moves += 1
	move(d)

def goto_xy(tx, ty):
	# Move to absolute (tx, ty) by the shorter wrap-aware direction on each axis.
	# move() wraps around the field edges, so eastward distance dx = (tx-x) mod n and
	# westward = n-dx; pick whichever is shorter. Guarded against an infinite loop in
	# case a move is ever blocked (companion fields have no obstacles, but be safe).
	n = get_world_size()
	guard = 0
	while get_pos_x() != tx and guard < 2 * n:
		guard += 1
		dx = (tx - get_pos_x()) % n
		if dx * 2 <= n:
			cmove(East)
		else:
			cmove(West)
	guard = 0
	while get_pos_y() != ty and guard < 2 * n:
		guard += 1
		dy = (ty - get_pos_y()) % n
		if dy * 2 <= n:
			cmove(North)
		else:
			cmove(South)

def place(entity):
	# Ensure the tile under the drone holds `entity`. Early-return if it already does so
	# we never reset a growing plant or pay a seed twice (companion growth stage doesn't
	# matter, so a freshly-placed companion is enough). Grass = bare grassland (free, no
	# seed); Bush/Tree/Carrot = clear to soil and plant (costs the seed).
	if get_entity_type() == entity:
		return
	if entity == Entities.Grass:
		if can_harvest():
			harvest()
		if get_ground_type() != Grounds.Grassland:
			till()
		if get_ground_type() != Grounds.Grassland:
			till()
	else:
		if can_harvest():
			harvest()
		till()
		if get_ground_type() != Grounds.Soil:
			till()
		plant(entity)

def companion_cell(primary):
	# Triplet for one tile: ensure primary -> read its companion -> place it nearby ->
	# return -> harvest the primary (with the multiplier) if it's ready. For Grass the
	# primary is always harvestable; Carrot/Tree ripen over passes (companion already set
	# up, so a later pass harvests it boosted).
	place(primary)
	comp = get_companion()
	if comp != None:
		cx = get_pos_x()
		cy = get_pos_y()
		comp_type = comp[0]
		comp_pos = comp[1]
		# Companion is always a different type than the plant and never its own tile.
		goto_xy(comp_pos[0], comp_pos[1])
		place(comp_type)
		goto_xy(cx, cy)
	if can_harvest():
		harvest()
		place(primary)

def farm_companion(primary):
	# Stage 1 — single-drone boustrophedon sweep running the triplet per tile. Reports
	# gain + moves so it can be compared against the chain optimizer (Stage 2).
	global companion_moves
	update_amounts()
	world_size = get_world_size()
	item = companion_item(primary)
	before = num_items(item)
	companion_moves = 0
	cells = 0
	goto_sw()
	for x in range(world_size):
		if x % 2 == 0:
			for y in range(world_size):
				companion_cell(primary)
				cells += 1
				if y < world_size - 1:
					cmove(North)
		else:
			for y in range(world_size - 1, -1, -1):
				companion_cell(primary)
				cells += 1
				if y > 0:
					cmove(South)
		if x < world_size - 1:
			cmove(East)
	if config.PRINT_GOAL_INTERVAL:
		gained = num_items(item) - before
		quick_print("COMPANION " + str(config.COMPANION_CROP) + " triplet: +" + str(gained) + " over " + str(cells) + " cells moves=" + str(companion_moves))

# Stage 2 — chain-random. Following each plant's companion to the next plant cuts the
# triplet's walk-back: we advance ONTO the companion tile and continue, harvesting old
# satisfied links opportunistically when the wandering chain crosses them (tracked in a
# dict). Because each link's companion is a DIFFERENT type, this is a MIXED-resource
# optimizer (Hay+Wood+Carrot at once), unlike the single-crop triplet. A final cleanup
# pass guarantees every still-pending satisfied tile is collected. First-cut + instrumented:
# the marker reports gains, harvest count, moves and steps to compare against the triplet.

def farm_companion_chain(seed_entity):
	global companion_moves
	update_amounts()
	n = get_world_size()
	companion_moves = 0
	harvested = 0
	# pend[x*n + y] = True means that tile holds a plant whose companion is now present
	# (satisfied) and is awaiting a boosted harvest. Plain list (built with append) to
	# avoid dict ops the game parser is finicky about.
	size = n * n
	pend = []
	i = 0
	while i < size:
		pend.append(False)
		i += 1
	h0 = num_items(Items.Hay)
	w0 = num_items(Items.Wood)
	c0 = num_items(Items.Carrot)
	goto_sw()
	place(seed_entity)
	budget = size * 4
	steps = 0
	while steps < budget:
		steps += 1
		ck = get_pos_x() * n + get_pos_y()
		# Standing on a previously-satisfied link: collect it (boosted) if ripe.
		if pend[ck]:
			if can_harvest():
				harvest()
				harvested += 1
			pend[ck] = False
		comp = get_companion()
		if comp == None:
			# No plant here (e.g. just harvested a non-grass link) - reseed and retry once.
			place(seed_entity)
			comp = get_companion()
			if comp == None:
				break
		comp_type = comp[0]
		comp_pos = comp[1]
		# The plant under us is now satisfied once we place its companion at comp_pos.
		pend[ck] = True
		goto_xy(comp_pos[0], comp_pos[1])
		# Crossed an old satisfied link at the companion tile: collect before overwriting.
		pk = get_pos_x() * n + get_pos_y()
		if pend[pk]:
			if can_harvest():
				harvest()
				harvested += 1
			pend[pk] = False
		place(comp_type)
		# Advance: this tile (now comp_type) is the next link; loop reads its companion.

	# Cleanup: harvest any satisfied tiles the chain never crossed again (guaranteed collect).
	idx = 0
	while idx < size:
		if pend[idx]:
			goto_xy(idx // n, idx % n)
			if can_harvest():
				harvest()
				harvested += 1
		idx += 1
	if config.PRINT_GOAL_INTERVAL:
		dh = num_items(Items.Hay) - h0
		dw = num_items(Items.Wood) - w0
		dc = num_items(Items.Carrot) - c0
		quick_print("COMPANION chain: hay+" + str(dh) + " wood+" + str(dw) + " carrot+" + str(dc) + " harvested=" + str(harvested) + " moves=" + str(companion_moves) + " steps=" + str(steps))

# --- Auto companion routing (decides WHEN/HOW to use companion farming) ---

def companion_favorable():
	# Companion farming beats monoculture only above a multiplier threshold (see
	# config.COMPANION_MIN_LEVEL). num_unlocked() returns the Polyculture level.
	return num_unlocked(Unlocks.Polyculture) >= config.COMPANION_MIN_LEVEL

def is_companion_crop(item):
	# Only these three resources come from plants that expose a companion preference.
	return item == Items.Hay or item == Items.Wood or item == Items.Carrot

def companion_entity_for(item):
	# The plant whose boosted harvest yields this resource.
	if item == Items.Hay:
		return Entities.Grass
	if item == Items.Wood:
		return Entities.Tree
	return Entities.Carrot

def companion_should_chain():
	# Cost-driven triplet-vs-chain: chain when the unlock we're steering toward needs
	# >=2 of {Hay,Wood,Carrot} (mixed output serves them at once, e.g. Top_Hat), or when
	# every unlock is maxed (steady-state balance). Otherwise the targeted single-crop
	# triplet. Mirrors get_next_unlock()'s "closest-to-affordable non-maxed" selection.
	best_u = None
	best_short = 0
	found = False
	for u in Unlocks:
		cost = get_cost(u)
		if not cost:
			continue
		short = 0
		for item in cost:
			gap = cost[item] - get_amount(item)
			if gap > short:
				short = gap
		if not found or short < best_short:
			best_short = short
			best_u = u
			found = True
	if not found:
		return True  # all unlocks maxed -> steady-state balance, use the mixed chain
	cost = get_cost(best_u)
	count = 0
	for item in cost:
		if item == Items.Hay or item == Items.Wood or item == Items.Carrot:
			count += 1
	return count >= 2

def run_choice(crop_choice):
	# Farm one round of whatever plant_decision() picked. Shared with the bench twin.
	global last_bones_loop
	if dlc.is_dlc(crop_choice):
		amount = next_shortfall
		if config.FOCUS_CROP:
			amount = 0  # focus mode: a full round, not tied to any unlock
		dlc.run(crop_choice, amount)
	elif crop_choice == Items.Cactus:
		farm_cactus()
	elif crop_choice == Items.Gold:
		farm_maze()
	elif crop_choice == Items.Power:
		farm_sunflower()
	elif crop_choice == Items.Bone:
		farm_bones()
		last_bones_loop = loop_counter
	elif config.COMPANION_AUTO and is_companion_crop(crop_choice) and companion_favorable():
		# Auto companion farming for a Hay/Wood/Carrot goal (single-drone, ×multiplier).
		# This sits AFTER plant_decision()'s energy floor + prereq gating, so the goal was
		# already chosen normally; only the farming METHOD changes. Method is cost-driven.
		if companion_should_chain():
			farm_companion_chain(companion_entity_for(crop_choice))
		else:
			farm_companion(companion_entity_for(crop_choice))
	else:
		world_size = get_world_size()
		num_drones = min(config.NUM_DRONES, world_size)
		if num_drones > 1:
			base = world_size // num_drones
			remainder = world_size % num_drones
			drones = []
			cur = 0
			for i in range(num_drones - 1):
				if i < remainder:
					width = base + 1
				else:
					width = base
				drones.append(spawn_drone(farm_grid, crop_choice, cur, cur + width))
				cur = cur + width
			farm_grid(crop_choice, cur, world_size)
			for d in drones:
				wait_for(d)
		else:
			farm_grid(crop_choice, 0, world_size)

		if crop_choice == Items.Pumpkin:
			harvest()

# --- Main Execution ---

clear()
change_hat(Hats.Pumpkin_Hat)

while True:
	loop_counter += 1

	update_amounts()
	auto_unlocks()

	# Companion (Polyculture) mode: a single-drone companion-planting sweep that bypasses
	# normal monoculture/unlock-steering. Off unless config.COMPANION_CROP is set AND
	# Polyculture is unlocked (get_companion() needs it).
	if config.COMPANION_CROP in COMPANION_ENTITY_MAP and num_unlocked(Unlocks.Polyculture) > 0:
		if config.PRINT_GOAL_INTERVAL and loop_counter % config.PRINT_GOAL_INTERVAL == 0:
			quick_print('--------------------------------------------------------------------')
			quick_print("Current Goal: Companion " + config.COMPANION_CROP)
			quick_print('--------------------------------------------------------------------')
		if config.COMPANION_CHAIN:
			farm_companion_chain(COMPANION_ENTITY_MAP[config.COMPANION_CROP])
		else:
			farm_companion(COMPANION_ENTITY_MAP[config.COMPANION_CROP])
		continue

	crop_choice = plant_decision()

	# Print goal occasionally based on config
	if config.PRINT_GOAL_INTERVAL and loop_counter % config.PRINT_GOAL_INTERVAL == 0:
		# Get the unlock we're working toward for printing
		unlock_name, unlock_item = get_next_unlock()

		if crop_choice in ITEM_NAMES:
			current_goal_name = ITEM_NAMES[crop_choice]
		else:
			current_goal_name = "Unknown Goal"

		if unlock_name == None:
			status_message = "Current Goal: " + current_goal_name + " for Unlock: Unlocks Complete!"
		else:
			status_message = "Current Goal: " + current_goal_name + " for Unlock: " + unlock_name

		quick_print('--------------------------------------------------------------------')
		quick_print(status_message)
		quick_print('--------------------------------------------------------------------')
	elif config.PRINT_GOAL_INTERVAL:
		quick_print('--------------------------------------------------------------------')


	run_choice(crop_choice)
