# Mushroom farming, one world per call (ported from probe M5).
# About 30% of worlds hold a flat mushroom stratum at a random depth. push(direction) moves
# the mushroom block below the drone into the neighbour column, where it falls onto the next
# block; equal types both vanish for +1 Mushroom. A "well" is a tile dug one layer below its
# 4 neighbours, so their tops can be pushed into it.

import mine_common

MUSH_PIT_CAP = 76
MUSH_TILE_SLACK = 20
MUSH_WELL_ITERS = 8
MUSH_OFFSETS = [1, 4, 7, 10, 13]
MUSH_DX = [1, 0, -1, 0]
MUSH_DY = [0, 1, 0, -1]

def mushroom_done(target):
	return target > 0 and num_items(Items.Mushroom) >= target

def mushroom_top():
	# Type (0-5) of the mushroom block under the drone, or -1 if it is not mushroom.
	if get_ground_type() == Grounds.Mushroom:
		return measure()
	return -1

def mushroom_uncover(tx, ty, cap):
	# Dig (tx, ty) down to the stratum and return its top type, or -1.
	mine_common.go_to(tx, ty)
	if get_pos_x() != tx or get_pos_y() != ty:
		return -1
	if not mine_common.dig_to_ground(Grounds.Mushroom, cap):
		return -1
	return measure()

def mushroom_step(direction):
	# One move. False if the drone was blocked.
	x = get_pos_x()
	y = get_pos_y()
	move(direction)
	return get_pos_x() != x or get_pos_y() != y

def mushroom_well(wx, wy, cap, target):
	# Farm the well at (wx, wy). Returns False if a move was blocked (end the hunt).
	if mushroom_uncover(wx, wy, cap) < 0:
		return True
	tops = []
	for k in range(4):
		tops.append(mushroom_uncover(wx + MUSH_DX[k], wy + MUSH_DY[k], cap))
	mine_common.go_to(wx, wy)
	if get_pos_x() != wx or get_pos_y() != wy:
		return False
	dig()
	iters = 0
	while iters < MUSH_WELL_ITERS and not mushroom_done(target) and get_ground_type() == Grounds.Mushroom:
		iters += 1
		kind = measure()
		side = -1
		k = 0
		while k < 4 and side < 0:
			if tops[k] == kind:
				side = k
			k += 1
		if side < 0:
			dig()
		else:
			back = mine_common.DIRS[(side + 2) % 4]
			if not mushroom_step(mine_common.DIRS[side]):
				return False
			# Surveyed types go stale, so re-read the live top before pushing.
			live = mushroom_top()
			if live == kind:
				before = num_items(Items.Mushroom)
				if can_push(back):
					push(back)
				if num_items(Items.Mushroom) > before:
					live = mushroom_top()
				else:
					live = -1
			tops[side] = live
			if not mushroom_step(back):
				return False
	return True

def farm_mushroom(target):
	# One world. Stops once `target` Mushroom are held; target <= 0 means no limit.
	clear()
	size = get_world_size()
	mid = size // 2
	start = num_items(Items.Mushroom)
	note = "target already held"
	if not mushroom_done(target):
		mine_common.go_to(mid, mid)
		if mine_common.dig_to_ground(Grounds.Mushroom, MUSH_PIT_CAP):
			note = "stratum z=" + str(get_pos_z())
			cap = MUSH_TILE_SLACK - get_pos_z()
			hunting = True
			for oy in MUSH_OFFSETS:
				for ox in MUSH_OFFSETS:
					fits = mid + ox + 1 < size and mid + oy + 1 < size
					if hunting and fits and not mushroom_done(target):
						hunting = mushroom_well(mid + ox, mid + oy, cap, target)
			if not hunting:
				note = note + ", move blocked"
		else:
			note = "no stratum down to z=" + str(get_pos_z())
	held = num_items(Items.Mushroom)
	quick_print("MUSHROOM +" + str(held - start) + " held=" + str(held) + " " + note)
	clear()
