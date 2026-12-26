# Project State — Farmer Bot

Last updated: 2026-12-26

---

## Current Project State

The bot is an **unlock-driven, set-and-forget** agent: it pours all effort into whatever
the next upgrade needs, and only balances resources once the tech tree is fully maxed. It
runs **32-drone monoculture** — the fast path. As of the 2026-06-19 session it was steering toward **Top_Hat** (live bottleneck Gold); the DLC memory notes record the base tree as fully maxed by 2026-11-12 (Top_Hat itself was not re-verified, and Gold now stands at ~24.4M). Polyculture keeps auto-leveling (now ×160).

**DLC mining module: built and committed (`793dfff`), NOT yet run live as `main.py` (2026-12-26).** New files: `dlc.py` (dispatch, prerequisites, time estimates, stall watchdog), `mine_common.py`, `mine_ore.py`, `farm_rice.py`, `farm_bamboo.py`, `mine_mushroom.py`, `mine_dynamite.py`, `tests/` (62 offline tests against a fake game API). Checked three ways: offline tests, in-game `bench` (PASS), and a live probe calling each routine through `dlc.run`: Block +100 in 24 game-s, Coal +242/59, Iron +28/17, Quartz +45/133, Rice +512/53 and +528/53, **Bamboo on 32 drones +150,582/29** (~294 per plant, 1,024 Rice), Mushroom +59 on the 4th world, Dynamite +255/47. Stock after that probe: Rice 99, Bamboo 230,012, Coal 1,075, Iron 312, Quartz 124, Block 5,102, Mushroom 64, Dynamite 744, Power 3,125. The files are in the game's Save0. **Blocked list: Explosive_Drill.**

**Previous session (2026-06-19)** parallelized the slow gold/maze path and started knocking out **game
achievements** (Achievements/Leaderboards are the new post-tree goal). Gold farming went
from a single drone wall-following one maze to **`MAZE_DRONES` solvers spread around the
field perimeter** racing the same maze — measured ~2× (4 drones) up to ~4.7× (14 drones)
faster, default now **32**. Five achievements were unlocked via throwaway `probe.py`
scripts (5 hats on drones, stack overflow, healer, circular import, wrong-order cacti) and
captured as the new `achievement-hunter` skill.

**What works:**
- **Decision core** (`plant_decision()`): `FOCUS_CROP` override → **Energy floor**
  (`power < MIN_POWER_STOCK`) → **unlock steering** → **lowest-stock balance** (only
  once all unlocks are maxed).
- **Unlock steering** (`get_next_unlock()`): finds the next non-maxed unlock and the
  single resource it's most short of (bottleneck), and farms *only* that until the
  unlock is affordable — dynamic for any resource (Bone→snake, Gold→maze/pumpkin-for-
  substance, crops→`check_stock`, mining→`dlc.run`), shifting the bottleneck as each fills.
  No throttling or balancing while unlocks remain. Since 2026-12-25 "next unlock" means the
  one needing the least estimated farming time (`dlc.RATES`), not the smallest raw shortfall.
- **`auto_unlocks()`**: buys ANY unlock whose full `get_cost()` is affordable
  (`can_afford`, multi-resource aware; skips `DLC_BLOCKED`) — fixed the old single-payment assumption that
  stranded Polyculture.
- **Bones** (`farm_bones()`): apple-targeted snake — counts apples via `measure()` on
  the safe Hamiltonian cycle and cashes out at exactly `BONES_TARGET_TAIL` (default 900
  → ~32M Bones). Live-calibrated: bones ≈ **40×tail²**, ~2.7 apples/lap, self-collision
  at tail ~1023, `move()` tick floor ~37. Origin-safe (`goto_sw()` first) + lap safety cap.
- **Pumpkin**: dead pumpkins are cleared by `plant()` (never `till()` — it poisons the
  soil); fertilizer check uses live `num_items`; water loop bounded. No more empty plots.
- Full crop cycle, multi-prerequisite chain, multi-drone column splitting (NUM_DRONES),
  sunflower, gold tracking, configurable watering.
- **Maze / Gold parallelism** (`farm_maze()`, `config.MAZE_DRONES`, default 32): places
  `MAZE_DRONES` solvers evenly around the field perimeter *before* growing the maze (walls
  block placement after), all wall-follow at once; nearest-to-treasure wins and harvests,
  losers bail the instant `num_items(Gold)` jumps (live-shared across drones — no slow
  tail). `=1` falls back to `farm_maze_single()`; `=4` reproduces the old four corners.
  Verified live: spawned drones start on the parent's tile, globals are COPIED per drone
  (coordinate via world state, not globals), drones don't block each other, walls are
  `Entities.Hedge`. **Throughput is power-bound** — see the power-confound decision below.
- Goal status line: `Current Goal: <crop> for Unlock: <unlock>` (or `Unlocks Complete!`).
- **Companion farming** (`get_companion()`/Polyculture) — fully built (triplet + chain +
  auto-routing), correct, and **committed but default OFF**. Measured ~19× slower than
  monoculture (single-drone can't beat 32-drone parallelism even at ×160); kept for the
  verified mechanic / a possible future multi-drone rebuild. NOT in use.
- **Tooling**: `simulate()` no-starvation bench harness; offline tests (`python3 -m unittest discover -s tests`); project skills (see below).

**In progress:** first live run of the mining module. A probe that prices every remaining unlock level is in place (`probe.py` + `probe_target_a.py`, both gitignored) and has not been run.

**Broken / not done:**
- **Pumpkin giant-merge** not optimized — dead pumpkins are now cleared, but the per-tile
  logic doesn't aim for the giant-pumpkin area bonus. Not blocking.
- **Companion farming** — RESOLVED as not-worth-running (measured slower); shelved, not a
  bug. Would need a multi-strip (multi-drone) chain or much higher Polyculture to win.

---

## Current Goals

### Short-term (next 1–3 sessions)
1. **Run `probe`** (cost probe): it buys every remaining level inside `simulate()` and prints `COST|unlock|level|cost`; the real farm is untouched.
2. **First live run of `main.py`**, then `/live-verify` and `/unlock-status`; watch the output for `DLC STALL`.
3. Tune `dlc.RATES` from longer runs (live samples so far: Quartz ~0.34/s, Mushroom ~0.26/s, Dynamite ~5.4/s, each from a single probe).
4. Optional probe D2 (Dynamite deduction solver), only if the Leaderboard's Dynamite is too slow with safe digs.
5. Carried over (low priority): `trade(Items.Fertilizer)` auto-trade; pumpkin giant-merge take 2.

### Long-term
- Fully hands-off completion of the tech tree with no manual levers, then steady-state balance forever.
- Companion farming only becomes worthwhile via a **multi-strip (multi-drone) chain** or
  once Polyculture climbs many more levels — revisit only if the throughput math flips.
- Harness v2: config auto-tuning / A/B strategy comparison (now have the `throughput-ab` skill).

---

## Recent Decisions

| Date | Decision | Rationale |
|---|---|---|
| 2026-12-25 | Rank unlocks by estimated farming time, not raw shortfall | Rates differ ~1000×; the review's simulation had the bot on Mushroom for 91 of 100 game-hours while quick Bamboo unlocks waited |
| 2026-12-25 | Surface Bamboo uses 32 drones (user's choice over a recommended 4) | Verified live: 512 plants, ~5,100 Bamboo/game-s vs 737 on 4 drones. Each drone farms half a column pair (16 rows) |
| 2026-12-25 | Built as shared helpers first, then five parallel agents for the resource files, then one reviewer | The five routines do not depend on each other |
| 2026-12-25 | The bot buys every affordable DLC level, unattended | That is the approved goal; the user was told before the build. Replaces the probe-phase "ask before buying cheap levels" |
| 2026-11-20 | Explosive_Drill (120k Mushroom + 12M Dynamite) goes on the blocked list | Its Mushroom cost alone is >= 27–111 game-h single-drone (<= ~3,072 merges per stratum world, so >= 40 worlds); user approved after seeing the measured rates |
| 2026-11-20 | Parallelize surface Bamboo across the existing 32-drone column split; "no multi-drone mining" stays for underground work only | Bamboo is a surface crop and gates the most unlocks (252k+ Bamboo); single drone ~12 game-h for the Leaderboard alone, 32 drones ~25 game-min |
| 2026-11-20 | Buy Dynamite L1 (4,000 Gold + 80 Mushroom), then probe it | Dynamite gates the Leaderboard (20k) and Explosive_Drill; its production mechanic was unknown until bought (docs page unlocks with it). Gold was already ~24.4M, so no maze step was needed |
| 2026-11-20 | Measure each Mushroom tile right before use (lazy per-well uncovering) instead of surveying a whole patch first | A full survey cost ~1.2 game-s/tile and 19% of its later pushes failed on stale types; measuring seconds before use gave 43/43 merges with 0 stale readings |
| 2026-11-20 | Treat 3-sample rates as provisional; re-measure before sizing | Coal L2 read 1.84/s over 3 attempts but 0.77/s over 7 (sheets appear in ~30–50% of worlds) |
| 2026-11-13 | Finish probing every DLC resource before writing any bot code; agree the blocked list from measured run-times | Avoids building routines around guessed mechanics; every verified mechanic is saved to memory first |
| 2026-06-18 | Steer to the next unlock's bottleneck resource, not lowest-stock, while unlocks remain | User's model: pour everything into the upgrade being chased; balance only after all unlocks are maxed |
| 2026-06-18 | While steering to an unlock, no throttle/no balance fallback | Falling back to balance farmed off-task resources (e.g. Gold) that weren't needed for the unlock |
| 2026-06-18 | `auto_unlocks` buys any affordable unlock (full cost dict) | Old single-`required_item` check silently skipped bones-cost/multi-resource unlocks (Polyculture, Top_Hat, Remains) |
| 2026-06-18 | Bones target = apple count (`BONES_TARGET_TAIL`), not laps; precise cash-out; default 900 | Deterministic yield (bones=40×tail²); a snake death halts the WHOLE bot, so stay clear of the ~1023 collision |
| 2026-06-18 | `farm_bones()` goes to origin before snaking | Snake path is origin-relative; the main loop left the drone mid-field → it tangled into its tail and halted the program |
| 2026-06-18 | Never `till()` a dead pumpkin; `plant()` clears it directly | Live-probed: `till()` reverts the dead-pumpkin Soil to Grassland, after which planting silently fails |
| 2026-06-18 | Removed `MIN_WEIRD_SUBSTANCE_STOCK`; maze dispatches via `Items.Gold` | The WS-threshold auto-maze left the goal stuck on "Weird_Substance"; Gold is now just a balanced/steered resource with a clear label |
| 2026-06-19 | Built companion farming (triplet + chain-random + auto-routing), then SHELVED it (default off) | Timed live A/B: single-drone companion ~19× SLOWER than 32-drone monoculture (~0.24M vs ~4.47M wood/sec). ×160 is only ~2.8×/drone, can't beat 32× parallelism |
| 2026-06-19 | Decide farming strategy by MEASURED throughput, not per-move analysis | My per-move "2.7× faster" claim was wrong — it ignored parallelism. Only wall-clock resources/sec (same clock both variants) tells the truth → `throughput-ab` skill |
| 2026-06-19 | `get_companion()` verified: returns `(type,(x,y))`, absolute+wrapping coords, stable-per-plant, ×160 | Live probes; saved to `companion_mechanic` memory. Only Grass/Bush/Tree/Carrot participate (Cactus/Pumpkin/Sunflower → None) |
| 2026-06-19 | Parallelize gold/maze: `MAZE_DRONES` solvers around the perimeter racing one maze; default 32 | Gold was the slowest goal (single-drone wall-follow). Measured ~2× (4) → ~4.7× (14) faster; coordinate via live-shared `num_items(Gold)` since drone globals are copied not shared |
| 2026-06-19 | Power confound: benchmark drone-count scaling ONLY with the energy floor active (`FOCUS_CROP=None`) | Under `FOCUS_CROP="Maze"` the energy floor is disabled, so 32 drones drained Power to 0 and ran at HALF speed → measured *slower* than 14 (an artifact). In production (None) 32 ties/edges 14 |
| 2026-06-19 | Unlock game achievements via throwaway `probe.py` scripts; built `achievement-hunter` skill | 5 achievements done this session; the popup (user-confirmed) is the real signal, code lives only in gitignored scratch (no commit). Hardened `throughput-ab`/`output-watcher` with the power + stale-variant gotchas |
| 2026-06-14 | `MIN_CARROT_FOR_PUMPKIN` reserve | Pumpkin planting costs 256 Carrot; without a floor the pumpkin path drains carrots to 0 |

---

## Known Issues / Tech Debt

- **Mining module unproven in `main.py`** — only the routines ran live, one at a time. The first loops buy several levels at once (the in-sandbox bench bought Pyramid ×5, Mushrooms ×4, Mining ×3, and Rice, Petrified_Pumpkins, Treasure_Map ×2), so the Bamboo spend is well above one level each and not yet priced.
- **Effect of Pyramid / Treasure_Map / Special_Soils on the underground is unknown** — the live probe ran without them. Routines are capped and leave if the ground looks wrong; add names to `DLC_BLOCKED` to hold a purchase.
- **`ship-change` skill hardcodes an old Co-Authored-By model name**; `.gitignore` lacks `.env` / `*.pem` / `*.key` (informational, no secrets in the repo).
- **DLC strata are random per world**: Mushroom stratum in ~30% of worlds (retry loop ~4 tries x ~30 game-s), Coal sheets in ~30–50% of scans, Dynamite stratum depth varies (-62 / -205 seen); handled by one attempt per call plus the time-based stall watchdog in `dlc.py`.
- **Unverified**: Mushrooms L2 / Dynamite L2 yield effects; Dynamite `measure()` edge wrapping (no solver written).
- **Probe tooling pitfalls**: the output watcher's quiet-period fallback must be >= 450 s (the game can run slow in real time, one 150 s fallback fired early); the user sometimes re-runs the loaded probe between steps, so check `output.txt` contents/mtime before assuming a result is yours; keep probe top-level names distinct from function locals (an earlier probe died silently otherwise).
- **No fertilizer auto-trade** — weird substance (→ Gold) only regenerates from spending
  the fertilizer stockpile (~1.54M); no `trade()` exists anywhere, so if fertilizer hits
  0 the Gold/substance path stalls (the gold-steer branch falls through rather than
  deadlocking). Plenty of runway for now; real fix is an auto-trade step.
- **Pumpkin giant-merge** — per-tile logic clears dead pumpkins but doesn't form giants
  for the area bonus. Distinct from the now-fixed growth-reset/empty-plot bugs.
- **Bones not bench-testable** — `change_hat` errors in `simulate()`, so `bench_main`
  skips bones; validate live only. (Steering-to-bones loops are no-ops in-sim.)
- **Stale-running-code trap** — editing `main.py`/`config.py` does nothing to a *running*
  script; it must be restarted (`import config` is cached). Apparent "bugs" are often just
  un-restarted old code. (The bot ran on `FOCUS_CROP=None` monoculture all session; the
  prior pending companion-restart is resolved. Config is `FOCUS_CROP=None`, `MAZE_DRONES=32`.)
- **Maze throughput is power-bound** — 32 maze drones drain `Items.Power` fast; the energy
  floor (`MIN_POWER_STOCK`) maintains it in `FOCUS_CROP=None`, but under `FOCUS_CROP="Maze"`
  power hits 0 and drones halve speed. Never benchmark drone-count scaling under maze-focus.
- **Stale `output.txt` trap** — a watcher (or a manual read) can match a *prior* run's
  content; byte-identical numbers across "two" runs is the tell. Freshness-gate on mtime.
  (Now a hardened gotcha in the `output-watcher` and `game-probe` skills.)
- **Companion code is dead weight** — built, correct, but off and slower. Don't re-enable
  without the multi-drone rebuild; see `companion_mechanic` memory for the full verdict.
- **`MAX_SUNFLOWER_SEED_COST = 6` is stale** — real cost is 1 Carrot now; harmless guard.
- **No class/OOP** — hard game constraint; all state is module-level globals.

---

## Next Steps

**Session 2026-12-26 next steps:**
1. Stop the live bot and run `probe` in-game (cost probe, sentinel `COSTS_DONE`). If it was overwritten, copies are in `~/farmer-save-backups/` (`output-watcher` can pick up the result).
2. Report the total spend per resource and a time estimate from it. If any level costs an item the bot cannot farm, decide whether it goes on the blocked list.
3. Start `main`; it will grow sunflowers first if Power is under 5,000. Then `/live-verify`, and later `/unlock-status` (only Explosive_Drill and unfinished grinds should remain).
4. Carried over: fertilizer auto-trade, pumpkin giant-merge take 2, achievements/Leaderboards as the post-tree goal.

---

## Skills (project-local, `.claude/skills/`)

`bench`, `config-set`, `farm-status`, `game-probe`, `syntax-check`, `probe-sweep`
(bisect a knob in-game), `output-watcher` (auto-read output.txt on run completion),
`ship-change` (syntax→bench→commit pipeline), `verify-mechanic` (confirm game behavior via
wiki/probe → memory), `diagnose-behavior` (trace `plant_decision`), `unlock-status` (dump
unlock progress), `live-verify` (restart + confirm a change took), `throughput-ab` (measure
wall-clock resources/sec to A/B two strategies), and new this session: **`achievement-hunter`**
(force a game achievement via a self-contained `probe.py` script + confirm the popup), plus
`secret-scan` (tree + history).
`throughput-ab` + `output-watcher` were hardened with the power-confound and stale-variant
(BOOT-marker gating) gotchas.
