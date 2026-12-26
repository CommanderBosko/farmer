# Shared helpers for the single-drone mining routines (verified by probes M5 and Z2).

DIRS = [East, North, West, South]

def go_to(tx, ty):
	# Walk inside the field; never relies on move() wrapping. Guarded against blocks.
	budget = 2 * get_world_size()
	while budget > 0 and (get_pos_x() != tx or get_pos_y() != ty):
		budget -= 1
		if get_pos_x() < tx:
			move(East)
		elif get_pos_x() > tx:
			move(West)
		elif get_pos_y() < ty:
			move(North)
		else:
			move(South)

def dig_to_ground(ground, cap):
	# Dig until the block under the drone is `ground`. Gives up after `cap` digs or
	# 3 digs in a row that did not lower the drone.
	digs = 0
	stuck = 0
	while get_ground_type() != ground:
		if digs >= cap or stuck >= 3:
			return False
		before = get_pos_z()
		dig()
		digs += 1
		if get_pos_z() >= before:
			stuck += 1
		else:
			stuck = 0
	return True

def flood_mine(target, cap):
	# Depth-first dig of every orthogonally connected `target` block, starting under the
	# drone. `path` holds the moves taken so it can backtrack. Returns blocks dug.
	path = []
	tiles = 0
	steps = 0
	while tiles < cap and steps < 600:
		steps += 1
		while get_ground_type() == target and tiles < cap:
			dig()
			tiles += 1
		nxt = -1
		k = 0
		while k < 4 and nxt < 0:
			if get_ground_type(DIRS[k]) == target:
				nxt = k
			k += 1
		if nxt >= 0:
			px = get_pos_x()
			py = get_pos_y()
			move(DIRS[nxt])
			if get_pos_x() == px and get_pos_y() == py:
				return tiles
			path.append(nxt)
		else:
			if len(path) == 0:
				return tiles
			back = path[len(path) - 1]
			move(DIRS[(back + 2) % 4])
			shorter = []
			j = 0
			while j < len(path) - 1:
				shorter.append(path[j])
				j += 1
			path = shorter
	return tiles
