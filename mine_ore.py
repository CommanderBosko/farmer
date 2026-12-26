# Single-drone ore routines: Block, Coal, Iron, Quartz (ported from the in-game probes).
# Each farm_* call is one attempt. It starts and ends with clear(), which restores the
# farm and regenerates the underground.
import mine_common

BLOCK_SIDE = 10
COAL_PIT_DEPTH = 10
COAL_SCAN_RADIUS = 10
COAL_SHEET_CAP = 300
IRON_CLAY_CAP = 45
IRON_ROCK_CAP = 10
IRON_PROSPECT_CAP = 25
IRON_DOWN_CAP = 40
IRON_VEIN_CAP = 80
QUARTZ_PIT_DEPTH = 72
QUARTZ_PIT_CAP = 100
QUARTZ_SCAN_RADIUS = 10
QUARTZ_MAX_VEINS = 8
QUARTZ_VEIN_CAP = 200

def scan_box(target, radius):
	# Snake the square of side 2 * radius + 1 around the centre. Returns the [x, y] of
	# every tile whose top block is `target`.
	centre = get_world_size() // 2
	mine_common.go_to(centre - radius, centre - radius)
	found = []
	for row in range(2 * radius + 1):
		for col in range(2 * radius + 1):
			if get_ground_type() == target:
				found.append([get_pos_x(), get_pos_y()])
			if col < 2 * radius:
				if row % 2 == 0:
					move(East)
				else:
					move(West)
		if row < 2 * radius:
			move(North)
	return found

def mine_seeds(target, seeds, vein_cap, max_veins):
	# Flood-mine from each seen tile that still reads `target` (an earlier flood may
	# already have taken it).
	veins = 0
	i = 0
	while i < len(seeds) and veins < max_veins:
		mine_common.go_to(seeds[i][0], seeds[i][1])
		if get_ground_type() == target:
			mine_common.flood_mine(target, vein_cap)
			veins += 1
		i += 1

def follow_prospect():
	# prospect_iron() costs 1 Coal and gives the direction to the closest iron, or
	# None when the drone is directly above it.
	heading = prospect_iron()
	calls = 1
	moved = True
	while heading != None and calls < IRON_PROSPECT_CAP and moved:
		px = get_pos_x()
		py = get_pos_y()
		move(heading)
		if get_pos_x() == px and get_pos_y() == py:
			moved = False
		else:
			heading = prospect_iron()
			calls += 1

def farm_block():
	# One dig per tile over a square at the centre: +100 Block.
	clear()
	corner = get_world_size() // 2 - BLOCK_SIDE // 2
	mine_common.go_to(corner, corner)
	for row in range(BLOCK_SIDE):
		for col in range(BLOCK_SIDE):
			dig()
			if col < BLOCK_SIDE - 1:
				if row % 2 == 0:
					move(East)
				else:
					move(West)
		if row < BLOCK_SIDE - 1:
			move(North)
	clear()

def farm_coal():
	# A shallow pit leaves a cave-in cone that exposes buried layers; walking around it
	# finds coal sheets. Many worlds show none.
	clear()
	centre = get_world_size() // 2
	mine_common.go_to(centre, centre)
	for i in range(COAL_PIT_DEPTH):
		dig()
	seeds = scan_box(Grounds.Coal, COAL_SCAN_RADIUS)
	mine_seeds(Grounds.Coal, seeds, COAL_SHEET_CAP, len(seeds))
	clear()

def farm_iron():
	# Dig to the clay sheet, then to rock, follow the prospector, dig down to the iron
	# and take the whole vein. A world without shallow clay is abandoned.
	clear()
	centre = get_world_size() // 2
	mine_common.go_to(centre, centre)
	if mine_common.dig_to_ground(Grounds.Clay, IRON_CLAY_CAP):
		mine_common.dig_to_ground(Grounds.Rock, IRON_ROCK_CAP)
		follow_prospect()
		if mine_common.dig_to_ground(Grounds.Iron, IRON_DOWN_CAP):
			mine_common.flood_mine(Grounds.Iron, IRON_VEIN_CAP)
	clear()

def farm_quartz():
	# A deep pit exposes quartz veins on the slope of its cone.
	clear()
	centre = get_world_size() // 2
	mine_common.go_to(centre, centre)
	digs = 0
	while get_pos_z() > 0 - QUARTZ_PIT_DEPTH and digs < QUARTZ_PIT_CAP:
		dig()
		digs += 1
	seeds = scan_box(Grounds.Quartz, QUARTZ_SCAN_RADIUS)
	mine_seeds(Grounds.Quartz, seeds, QUARTZ_VEIN_CAP, QUARTZ_MAX_VEINS)
	clear()
