# Rice farm: one world per call, two layers of the underground clay sheet (verified by probe X).
# Planting Rice is free. A ripe terrace turns into Dry_Rice_Terrace; digging it away
# exposes the clay underneath for the second layer.
import mine_common

RICE_RADIUS = 3
RICE_CLAY_CAP = 45
RICE_LEVEL_CAP = 40
RICE_WAIT_CAP = 12

def rice_tile(mode, clay_z):
	# mode 0: dig the tile down to the clay level; 1: plant on Clay;
	# 2: harvest ripe Rice; 3: dig away the dry terrace
	if mode == 0:
		digs = 0
		while get_pos_z() > clay_z and get_ground_type() != Grounds.Clay and digs < RICE_LEVEL_CAP:
			dig()
			digs += 1
	elif mode == 1:
		if get_ground_type() == Grounds.Clay:
			plant(Entities.Rice)
	elif mode == 2:
		if get_entity_type() == Entities.Rice:
			waits = 0
			while not can_harvest() and waits < RICE_WAIT_CAP:
				do_a_flip()
				waits += 1
			if can_harvest():
				harvest()
	else:
		if get_ground_type() == Grounds.Dry_Rice_Terrace:
			dig()

def rice_sweep(mode, clay_z):
	# snake over the square around the centre
	mid = get_world_size() // 2
	width = 2 * RICE_RADIUS + 1
	row = 0
	while row < width:
		col = 0
		while col < width:
			if row % 2 == 0:
				tx = mid - RICE_RADIUS + col
			else:
				tx = mid + RICE_RADIUS - col
			mine_common.go_to(tx, mid - RICE_RADIUS + row)
			rice_tile(mode, clay_z)
			col += 1
		row += 1

def farm_rice():
	clear()
	mid = get_world_size() // 2
	mine_common.go_to(mid, mid)
	if mine_common.dig_to_ground(Grounds.Clay, RICE_CLAY_CAP):
		clay_z = get_pos_z()
		# layer 1: dig out, plant, harvest
		rice_sweep(0, clay_z)
		rice_sweep(1, clay_z)
		rice_sweep(2, clay_z)
		# layer 2: dig the dry terraces, plant, harvest
		rice_sweep(3, clay_z)
		rice_sweep(1, clay_z)
		rice_sweep(2, clay_z)
	clear()
