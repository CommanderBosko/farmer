# DLC Mining Module Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** With `FOCUS_CROP = None`, the bot clears every automatable "Miner Was Replaced" unlock unattended.

**Architecture:** One new game file per resource routine, each ported from a probe that already ran in-game. A small `dlc.py` handles prerequisites, dispatch and a stall watchdog. `main.py` keeps its unlock steering and gains a DLC branch before the 32-drone `farm_grid` branch.

**Tech Stack:** The game's Python dialect; CPython `unittest` with a fake game API for offline tests; `sync_save.py` to copy files into Save0.

**Spec:** the approved brief and decisions in the Claude memory note `project_mining_module_status`; verified mechanics in `reference_mining_mechanics`.

## Global Constraints

- Game dialect: no classes, ternaries, keyword arguments, comprehensions, f-strings, `try`, or `lambda`.
- Module-level names must differ from every function's locals and parameters (a probe once died silently from this).
- Never call `farm_grid()` with a non-crop item.
- Surface and underground walking must not depend on `move()` wrapping.
- Every dig loop has a cap; every routine starts and ends with `clear()`.
- Mining is single-drone. Only surface Bamboo is multi-drone (32, user decision 2026-12-25).
- Blocked unlocks: `Explosive_Drill`.
- Done line: every automatable DLC unlock reads live `get_cost() == {}`.
- Out of scope: Dynamite deduction solver (probe D2), multi-drone mining, companion farming for DLC crops, retuning base crops.
- No commits or pushes until the user asks.

## Review Focus

1. An unlock that is affordable but refused by `unlock()`: steering must move on, not freeze (Task 7).
2. New ground types appearing after Special_Soils / Pyramid / Treasure_Map are bought: routines hit their cap and leave (Task 1).
3. Rice running out mid-round: Bamboo drones finish instead of idling to the 300 s timeout (Task 4).
4. `spawn_drone` returning `None`: the unspawned segments are still farmed (Task 4).
5. A resource that never yields: the watchdog skips it and the bot keeps working (Task 7).

---

Tasks 2-6 touch separate files and can run in parallel after Task 1. Probe sources are in `~/farmer-save-backups/`.

Test command for every task: `python3 -m unittest discover -s tests -v` (expect `OK`).

### Task 1: Test harness and shared mining helpers

**Files:** Create `tests/game_mock.py`, `tests/test_dialect.py`, `tests/test_mine_common.py`, `mine_common.py`

**Interfaces:**
- Produces: `game_mock.install(world)` (injects the game names into `builtins`; `world` holds per-column ground stacks, item counts, drone position)
- Produces: `mine_common.go_to(tx, ty)`, `mine_common.dig_to_ground(ground, cap)` -> bool (False on cap or 3 digs without descending), `mine_common.flood_mine(target, cap)` -> int tiles dug

- [ ] Write `test_dialect`: parse every game `*.py` (main, config, `mine_*`, `farm_*`, `dlc`) with `ast`; assert no node from the Global Constraints dialect list and no `Call` with keywords.
- [ ] Write `test_go_to_never_wraps` ((0,0) to (31,0) is 31 moves East), `test_dig_to_ground_gives_up` (undiggable column returns False), `test_flood_mine_takes_connected_patch` (3x3 patch plus one diagonal-only tile returns 9).
- [ ] Run tests; expect failure (no `mine_common`).
- [ ] Write `mine_common.py`: `flood_mine` is `mine_vein` from `probe-Z2-iron-ore-boost.py`; `dig_to_ground` is `dig_to_mushroom` from `probe-M5` generalised.
- [ ] Run tests; expect OK.

### Task 2: Block, Coal, Iron, Quartz

**Files:** Create `mine_ore.py`, `tests/test_mine_ore.py`

**Interfaces:**
- Consumes: Task 1 helpers
- Produces: `mine_ore.farm_block()`, `farm_coal()`, `farm_iron()`, `farm_quartz()`; each is one attempt and returns None

- [ ] Write tests: `test_block_digs_100`; `test_coal_attempt_mines_sheet` (5-tile sheet at z=-10 in the box is fully dug); `test_coal_dry_world_returns`; `test_iron_without_clay_stops_at_45_digs`; `test_quartz_mines_seen_vein`; each asserts `clear()` was the last world action.
- [ ] Run tests; expect failure.
- [ ] Implement: `farm_block` snakes a 10x10 box at the centre, one dig per tile. `farm_coal` = one attempt of `probe-Y3` (pit 10, scan 21x21, flood each seed). `farm_iron` = `run_world` of `probe-Z2` (caps: clay 45, rock 10, prospect 25, down 40). `farm_quartz` = `q_world` of `probe-W` (depth 72, radius 10, at most 8 veins).
- [ ] Run tests; expect OK.

### Task 3: Rice

**Files:** Create `farm_rice.py`, `tests/test_farm_rice.py`

**Interfaces:** Produces `farm_rice.farm_rice()`

- [ ] Write tests: `test_two_layers_harvested` (clay slab at z=-20: Rice gain = clay tiles x per-tile yield x 2); `test_no_clay_leaves_after_45_digs`.
- [ ] Run tests; expect failure.
- [ ] Implement as `rice_world` from `probe-X-rice-farm.py` (7x7, 2 layers).
- [ ] Run tests; expect OK.

### Task 4: Bamboo (32 drones)

**Files:** Create `farm_bamboo.py`, `tests/test_farm_bamboo.py`; add `BAMBOO_DRONES = 32` to `config.py`

**Interfaces:**
- Produces: `farm_bamboo.rice_needed(shortfall)` -> int, `farm_bamboo.farm_bamboo(shortfall)`; `shortfall <= 0` means a full round

**Layout:** drone `d` owns plant column `2 * (d // 2)`, lane column one East of it, rows `(d % 2) * 16` to `+15`. Plants = 512 for a full round, else `ceil(shortfall / 295)`; drones = `min(BAMBOO_DRONES, 32, ceil(plants / 16))`. Rice per plant = `get_cost(Entities.Bamboo)[Items.Rice]`.

- [ ] Write tests: `rice_needed(0) == 1024` and `rice_needed(590) == 32` (cost 2); `test_no_rice_returns_fast`; `test_refused_spawn_runs_on_main`.
- [ ] Run tests; expect failure.
- [ ] Implement `bamboo_lane` from `probe-B1-bamboo-multidrone.py` with one cycle; a row that cannot be planted is marked done at once.
- [ ] Run tests; expect OK.

### Task 5: Mushroom

**Files:** Create `mine_mushroom.py`, `tests/test_mine_mushroom.py`

**Interfaces:** Produces `mine_mushroom.farm_mushroom(target)`: one world; stops at `target` held Mushroom; `target <= 0` means no limit

- [ ] Write tests: `test_no_stratum_leaves_after_76_digs`; `test_matching_types_merge_once` (+1); `test_mismatched_live_top_not_pushed`.
- [ ] Run tests; expect failure.
- [ ] Implement from `probe-M5` (25 wells, live-top check), split into a per-well function; no Dynamite purchase.
- [ ] Run tests; expect OK.

### Task 6: Dynamite (safe moves only)

**Files:** Create `mine_dynamite.py`, `tests/test_mine_dynamite.py`

**Interfaces:** Produces `mine_dynamite.farm_dynamite()`: one world

- [ ] Write tests: `test_zero_flood_never_digs_a_mine`; `test_nonzero_first_reading_digs_once`; `test_missing_stratum_returns`.
- [ ] Run tests; expect failure.
- [ ] Implement from `probe-D1` (stratum cap 220, interior tiles only, dig budget raised from 300 to 900).
- [ ] Run tests; expect OK.

### Task 7: Steering, dispatch and watchdog

**Files:** Create `dlc.py`, `tests/test_dlc_steering.py`; modify `main.py`, `config.py`, `gen_bench_main.py`; regenerate `bench_main.py`

**Interfaces:**
- Consumes: the routines of Tasks 2-6
- Produces: `dlc.is_dlc(item)`, `dlc.can_farm(item)`, `dlc.resolve(item, shortfall)` -> item, `dlc.run(item, shortfall)`, `dlc.is_stalled(item)`; `main.run_choice(crop_choice)`

**config.py values:** `DLC_BLOCKED = ["Explosive_Drill"]`, `IRON_COAL_FLOOR = 25`, `DLC_STALL_SECONDS = 1200`, `DLC_STALL_COOLDOWN = 3600`, `DLC_CARROT_FLOOR = 1000000`, `DLC_PUMPKIN_FLOOR = 500000`, `DLC_GOLD_FLOOR = 100000`.

**Rules:**
- `resolve`: Bamboo becomes Rice while Rice < `rice_needed(shortfall)`; Iron becomes Coal while Coal < `IRON_COAL_FLOOR`.
- Watchdog: add up game seconds spent in a resource's routine without gain; reset on gain; past the limit the item is stalled for the cooldown.
- `run` passes `farm_mushroom` the held amount plus the shortfall.
- `get_amount` falls back to `num_items(item)` instead of 0.
- `get_next_unlock` skips blocked names, zero shortfall, items `can_farm` rejects, and items whose resolved resource is stalled; it stores the shortfall for dispatch. `auto_unlocks` skips blocked names.
- Floors apply only while a DLC unlock remains; the energy floor stays first.
- Add the 8 DLC resources to `FOCUS_CROP_MAP` and `ITEM_NAMES`.
- Move the whole dispatch into `run_choice`, above the `# --- Main Execution ---` marker, with the DLC branch before `farm_grid`. The bench calls it too, with a `dlc_enabled` global set False.

- [ ] Write tests (load `main.py` above the marker): `test_unmapped_item_counts_from_num_items`, `test_blocked_unlock_never_chosen_or_bought`, `test_affordable_but_refused_unlock_is_skipped`, `test_bamboo_resolves_to_rice_when_short`, `test_dlc_item_never_reaches_farm_grid`, `test_dry_resource_stalls_then_is_skipped`, `test_bench_mode_ignores_dlc_costs`.
- [ ] Run tests; expect failure.
- [ ] Implement the rules above.
- [ ] Run tests; expect OK. Run `/syntax-check`, then `python3 gen_bench_main.py`; expect `wrote bench_main.py`.

### Task 8: Live verification

**Files:** Modify `probe.py` (scratch), `CLAUDE.md` (Files and config tables)

- [ ] `python3 sync_save.py --add mine_common.py mine_ore.py farm_rice.py farm_bamboo.py mine_mushroom.py mine_dynamite.py dlc.py`; user reloads the save.
- [ ] Write `probe.py`: run each routine once, printing item gain and game seconds, with `farm_rice` twice before a full 32-drone Bamboo round; end with `DLC_VERIFY_DONE`.
- [ ] Arm `/output-watcher`; user runs `probe` with the bot stopped. Expect a positive gain per routine (a dry world is allowed for Coal, Mushroom and Dynamite: rerun those).
- [ ] User runs `bench`; expect `VERDICT: PASS`.
- [ ] Tell the user the bot buys every affordable unlock on its first loop, then `/live-verify`.
- [ ] After a long run, `/unlock-status`: only `Explosive_Drill` and unfinished grinds remain; check the log for stall warnings.
