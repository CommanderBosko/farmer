# Dynamite: safe moves only on the buried Grounds.Dynamite stratum, one world per call.
# Ported from probe-D1 (verified in game). The first dig into the stratum is always a
# dud. measure() on Grounds.Soot = live dynamite among the 8 neighbours in the stratum
# above, so only neighbours of a 0 are dug. Never a guess, no deduction.
import mine_common

DYNAMITE_DEPTH_CAP = 220
DYNAMITE_DIG_BUDGET = 900
DYNAMITE_DX = [1, 1, 0, -1, -1, -1, 0, 1]
DYNAMITE_DY = [0, -1, -1, -1, 0, 1, 1, 1]

def reach_dynamite():
	# Dig until Grounds.Dynamite is under the drone, still intact. Gives up on Soot, at
	# the depth cap, or after 3 digs in a row that did not lower the drone.
	digs = 0
	stuck = 0
	while get_ground_type() != Grounds.Dynamite:
		if get_ground_type() == Grounds.Soot or digs >= DYNAMITE_DEPTH_CAP or stuck >= 3:
			return False
		before = get_pos_z()
		dig()
		digs += 1
		if get_pos_z() >= before:
			stuck += 1
		else:
			stuck = 0
	return True

def zero_flood():
	# Breadth-first from the 0 under the drone, over interior tiles 1..size-2.
	# Returns why it stopped and the stratum digs made, counting the first dud.
	size = get_world_size()
	seen = []
	for i in range(size * size):
		seen.append(False)
	seen[get_pos_y() * size + get_pos_x()] = True
	queue_x = [get_pos_x()]
	queue_y = [get_pos_y()]
	head = 0
	digs = 1
	while head < len(queue_x):
		for k in range(8):
			nx = queue_x[head] + DYNAMITE_DX[k]
			ny = queue_y[head] + DYNAMITE_DY[k]
			if nx >= 1 and nx <= size - 2 and ny >= 1 and ny <= size - 2:
				if not seen[ny * size + nx]:
					if digs >= DYNAMITE_DIG_BUDGET:
						return "budget", digs
					mine_common.go_to(nx, ny)
					# Short of the target, the tile underneath is not known to be safe.
					if get_pos_x() != nx or get_pos_y() != ny:
						return "walk failed", digs
					dig()
					digs += 1
					seen[ny * size + nx] = True
					if get_ground_type() != Grounds.Soot:
						return "not soot", digs
					reading = measure()
					if reading == None:
						return "solved", digs
					if reading == 0:
						queue_x.append(nx)
						queue_y.append(ny)
		head += 1
	return "no safe tile left", digs

def farm_dynamite():
	# Reach the stratum, take the free first dud, flood only if it reads 0.
	clear()
	held = num_items(Items.Dynamite)
	mine_common.go_to(get_world_size() // 2, get_world_size() // 2)
	stop = "no stratum"
	digs = 0
	if reach_dynamite():
		dig()
		digs = 1
		if get_ground_type() != Grounds.Soot:
			stop = "not soot"
		else:
			reading = measure()
			if reading == 0:
				stop, digs = zero_flood()
			else:
				stop = "first reading " + str(reading)
	clear()
	quick_print("DYNAMITE stop=" + stop + " digs=" + str(digs) + " gained=" + str(num_items(Items.Dynamite) - held))
