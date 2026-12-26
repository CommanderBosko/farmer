# Surface Bamboo round (ported from probe B1), one drone per half column.
# Drone d plants column 2 * (d // 2), flies in the lane one East of it, and owns the
# lower (d even) or upper (d odd) half of that column.

import config
import mine_common

MARGIN = 2.0
LANE_TIMEOUT = 300
MAX_PLUCKS = 8
MAX_MISSES = 3
PLANT_YIELD = 295

def drone_count(shortfall):
	# Drones needed to cover the shortfall; shortfall <= 0 means a full round.
	ws = get_world_size()
	half = ws // 2
	plants = ws * half
	if shortfall > 0:
		plants = (shortfall + PLANT_YIELD - 1) // PLANT_YIELD
	count = (plants + half - 1) // half
	limit = config.BAMBOO_DRONES
	if limit > 32:
		limit = 32
	if limit > ws:
		limit = ws
	if count > limit:
		count = limit
	if count < 1:
		count = 1
	return count

def rice_per_plant():
	cost = get_cost(Entities.Bamboo)
	return cost[Items.Rice]

def rice_needed(shortfall):
	# Every drone plants its whole half column.
	return drone_count(shortfall) * (get_world_size() // 2) * rice_per_plant()

def lane_go(ty):
	cy = get_pos_y()
	while cy < ty:
		move(North)
		cy += 1
	while cy > ty:
		move(South)
		cy -= 1

def cut_plant():
	# From the lane: fly into the plant West of the drone at ground level, which
	# harvests it (harvest() is then a no-op), and step back.
	hover(0)
	move(West)
	harvest()
	move(East)

def bamboo_lane(d):
	# Plant drone d's half column, pluck each plant as its fruit comes up, then harvest.
	# Planting starts at the middle of the field and works outward: drones walk to their
	# lanes along row 0, so row 0 must stay bare until they have all passed.
	half = get_world_size() // 2
	xp = 2 * (d // 2)
	base = (d % 2) * half
	rows = []
	stage = []
	ready = []
	done = []
	misses = []
	j = 0
	while j < half:
		if base == 0:
			rows.append(half - 1 - j)
		else:
			rows.append(base + j)
		stage.append(0)
		ready.append(0.0)
		done.append(0)
		misses.append(0)
		j += 1
	cost = rice_per_plant()
	mine_common.go_to(xp + 1, rows[0])
	started = get_time()
	left = half
	while left > 0 and get_time() - started < LANE_TIMEOUT:
		acted = False
		j = 0
		while j < half:
			if done[j] == 0:
				if stage[j] == 0:
					if num_items(Items.Rice) >= cost:
						lane_go(rows[j])
						move(West)
						if get_ground_type() != Grounds.Soil:
							till()
						plant(Entities.Bamboo)
						if get_entity_type() == Entities.Bamboo:
							stage[j] = 1
							ready[j] = get_time() + measure() + 1 + MARGIN
						move(East)
						acted = True
					if stage[j] == 0:
						# Out of Rice (or planting failed): do not wait for this row.
						done[j] = 1
						left -= 1
				elif get_time() >= ready[j]:
					lane_go(rows[j])
					acted = True
					h = measure(West)
					if h == None:
						done[j] = 1
						left -= 1
					else:
						reached = False
						if hover(h):
							reached = move(West)
						if reached:
							misses[j] = 0
							move(East)
							nxt = measure(West)
							more = False
							if nxt != None:
								more = nxt > h and stage[j] < MAX_PLUCKS
							if more:
								stage[j] += 1
								ready[j] = get_time() + (nxt - h) + MARGIN
							else:
								cut_plant()
								done[j] = 1
								left -= 1
						else:
							misses[j] += 1
							if misses[j] < MAX_MISSES:
								ready[j] = get_time() + 1.0
							else:
								# Fruit out of reach: take what has grown.
								cut_plant()
								done[j] = 1
								left -= 1
			j += 1
		if not acted and left > 0:
			do_a_flip()
	# Timed out: cut what is still growing rather than let clear() destroy it.
	j = 0
	while j < half:
		if done[j] == 0 and stage[j] > 0:
			lane_go(rows[j])
			cut_plant()
		j += 1

def farm_bamboo(shortfall):
	clear()
	count = drone_count(shortfall)
	handles = []
	refused = []
	d = 1
	while d < count:
		handle = spawn_drone(bamboo_lane, d)
		if handle == None:
			refused.append(d)
		else:
			handles.append(handle)
		d += 1
	bamboo_lane(0)
	i = 0
	while i < len(handles):
		wait_for(handles[i])
		i += 1
	# Refused segments run only now, when walking across the other lanes is safe.
	i = 0
	while i < len(refused):
		bamboo_lane(refused[i])
		i += 1
	clear()
