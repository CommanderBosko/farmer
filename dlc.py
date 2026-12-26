# DLC glue for main.py: which items come from mining, what to farm first, dispatch,
# and a watchdog that sets a resource aside when it stops yielding.

import config
import farm_bamboo
import farm_rice
import mine_dynamite
import mine_mushroom
import mine_ore

DLC_ITEMS = [Items.Block, Items.Coal, Items.Iron, Items.Quartz, Items.Rice, Items.Mushroom, Items.Dynamite, Items.Bamboo]
BASE_FARMABLE = [Items.Hay, Items.Wood, Items.Carrot, Items.Pumpkin, Items.Cactus, Items.Bone, Items.Gold, Items.Power]
# Rough units per game second from the in-game probes, only used to rank unlocks so that
# a huge but quick cost is not put behind a smaller, slow one.
RATES = {Items.Block: 3, Items.Coal: 2, Items.Iron: 1.8, Items.Quartz: 0.15, Items.Rice: 10, Items.Mushroom: 0.16, Items.Dynamite: 2, Items.Bamboo: 700, Items.Gold: 2000}
BASE_RATE = 100000	# crops grown by 32 drones
DRY_SECONDS = {}	# item -> game seconds spent farming it without any gain
STALLED_UNTIL = {}	# item -> get_time() until which it is skipped

def is_dlc(item):
	return item in DLC_ITEMS

def can_farm(item):
	return item in DLC_ITEMS or item in BASE_FARMABLE

def seconds_for(item, gap):
	if item in RATES:
		return gap / RATES[item]
	return gap / BASE_RATE

def resolve(item, shortfall):
	# What to farm to make progress on item: Bamboo is planted with Rice, and
	# prospecting for Iron costs Coal.
	if item == Items.Bamboo and num_items(Items.Rice) < farm_bamboo.rice_needed(shortfall):
		return Items.Rice
	if item == Items.Iron and num_items(Items.Coal) < config.IRON_COAL_FLOOR:
		return Items.Coal
	return item

def is_stalled(item):
	if item in STALLED_UNTIL:
		return get_time() < STALLED_UNTIL[item]
	return False

def farm_once(item, shortfall):
	if item == Items.Block:
		mine_ore.farm_block()
	elif item == Items.Coal:
		mine_ore.farm_coal()
	elif item == Items.Iron:
		mine_ore.farm_iron()
	elif item == Items.Quartz:
		mine_ore.farm_quartz()
	elif item == Items.Rice:
		farm_rice.farm_rice()
	elif item == Items.Bamboo:
		farm_bamboo.farm_bamboo(shortfall)
	elif item == Items.Mushroom:
		goal = 0
		if shortfall > 0:
			goal = num_items(Items.Mushroom) + shortfall
		mine_mushroom.farm_mushroom(goal)
	elif item == Items.Dynamite:
		mine_dynamite.farm_dynamite()

def run(item, shortfall):
	held = num_items(item)
	started = get_time()
	farm_once(item, shortfall)
	if num_items(item) > held:
		DRY_SECONDS[item] = 0
		return
	if item in DRY_SECONDS:
		DRY_SECONDS[item] = DRY_SECONDS[item] + get_time() - started
	else:
		DRY_SECONDS[item] = get_time() - started
	if DRY_SECONDS[item] > config.DLC_STALL_SECONDS:
		DRY_SECONDS[item] = 0
		STALLED_UNTIL[item] = get_time() + config.DLC_STALL_COOLDOWN
		quick_print("DLC STALL: no " + str(item) + " gained for a long time, skipping it for now")
