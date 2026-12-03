# Chainweaver solver

A command-line toolkit for working out Chainweaver puzzles. It needs only Python 3, nothing to install. The game rules it follows are in [../Instructions.md](../Instructions.md).

Every search has hard caps: a maximum number of positions, a time limit and a memory limit (`--max-states`, `--max-seconds`, `--max-mem` in MB). When a cap is reached, the search stops and reports which one was hit, so it can't run the machine out of memory. Run one search at a time.

## Level files

Level files are in `levels/`. They use the same notation as in-game: lowercase = glass, Uppercase = concrete, `.` = empty, `#` = wall, `SEA` = sea lantern.

```
bamboo 49
grid A flat shared=6        // flat plane; row 6 is the intersection
<rows>
grid B vertical shared=7    // standing plane; write its row 7 as just  *
<rows>
```

- For an ordinary single wall grid, use `grid R` and list its rows.
- If a row starts left of column 1, add `N|` in front of it to give the column of its first cell. For example, `-1|SEA.bk...` puts the sea lantern in column -1.
- Text after `//` is a comment.
- `show` warns you when rows have different widths, which usually means a misread row.

## Plan files

Put one action per line: `b CELL` uses bamboo on a cell, and `c CELL` clicks it. A line starting with `==` is a checkpoint label. Cells are named the way we name them while playing, for example `R7C3`, `A6C5*` or `B8C5` (`B7C5` also works for the shared row).

## Commands

```
py cw.py LEVEL show                              # print the grid and check for mistakes
py cw.py LEVEL verify PLAN [--partial]           # replay a plan; show where it fails, the bamboo used, and whether it wins
py cw.py LEVEL steps PLAN                        # print a plan as in-game steps
py cw.py LEVEL route [--prefix PLAN]             # cheapest red route and the blocks it needs cleared
py cw.py LEVEL clear --need A2C8 [--prefix PLAN] [--protect ...] [--max-bamboo N]
py cw.py LEVEL solve [--prefix PLAN] [--out FILE]   # route plus automatic clearing
py cw.py LEVEL improve PLAN [--window i:j | --sizes 1,2,3] [--out FILE]
```

`--prefix PLAN` starts a command from the position after that plan, which is useful partway through a level.

`improve` takes a winning plan and re-solves short stretches of it with fewer bamboo. A replacement is only accepted if the rest of the original plan still plays through to a win from where it leaves off, so any improvement it reports is guaranteed to work.

## Tested so far

- `levels/level1_solution.txt` and `levels/level2_solution.txt`: solutions confirmed in-game. They're kept as regression tests, so `verify` must report a win for both.
- `levels/level3_forced_start.txt`: the opening of level 3, confirmed in-game.
- `levels/level3_solution.txt`: level 3 solved in 49 of 49 bamboo. The player found the stage-9 fix, and the solver confirmed it.
- `levels/level3_plan50.txt`: an earlier level 3 plan that wins but uses 50 bamboo. Kept for comparison.
- `test_engine.py`: checks that the compiled engine (`engine.py`, run it with `.venv`) agrees with the reference simulator, move by move and in an exhaustive search.

## Pre-clear solver (solved level 4: 60 / 60)

    .venv/Scripts/python preclear.py levels/level4.txt levels/level4_route.txt --out levels/level4_solution.txt \
        --order "CL1R3C4+CL1R5C4,CL5R5C4+CL6R7C7,CL7R2C6,CL1R6C4+CL5R6C4,CL3R9C4,CL3R3C7,CL5R7C4,CL5R8C4"
    .venv/Scripts/python shorten.py levels/level4.txt levels/level4_solution.txt levels/level4_solution_short.txt
    .venv/Scripts/python cube_walkthrough.py levels/level4.txt levels/level4_solution_short.txt levels/level4_walkthrough.txt

- `preclear.py`: clears every blocker on a fixed red route, one colour group at a time (scarce groups
  first via `--order`; without it, cheapest first), keeping every empty red-path cell empty; groups
  their own colour cannot clear get a chain reaction (the other-colour cells their plan enters are
  cleared first, recursively).  Then walks the red and verifies the win.
- `macro_nb.progressive`: leg-by-leg search - when one compiled search cannot reach the goal, it
  restarts from the most advanced positions it reached, each with a freshly computed compass.
- The compass (`macro_nb.goal_maps`): per goal, the cheapest relay route (slides + joins, priced in
  bamboo) from every cell and direction; for "empty these cells" goals, each block's cost to get out
  (needing a partner on its line first) plus the carrier's distance to it.
- `shorten.py` removes detours (click runs that can go, alone or as a push and push-back pair)
  while the plan still wins with no more bamboo.  `cube_walkthrough.py` writes the plain steps:
  blocks named by what you see (clumps, "the same chain", "1 up from where that chain's end stopped"),
  with the exact cells on a line under each step (`--coords` gives the old cells-only list).

## Click-only levels (solved level 5: 0 bamboo, 176 clicks)

`subgoals.py` chains small goals ("this cell empty", "a red here"), each found by a capped IW(2)
novelty search (`iw2.py`) and then a capped breadth-first search; `|rows,cols` limits clicks to a box
so a goal doesn't drown in unrelated chains.  The level 5 solution was found with goals like
`R4C13=.`, `R4C4=.&R4C5=.&R4C6=.&R4C7=.|1-7,1-7`, `R4C4=r`, ..., `R16C12=r`; then
`shorten.py` and `cube_walkthrough.py` (which also handles flat grids) as for level 4.

## Picture walkthroughs (flat levels)

    py grid_walkthrough.py LEVEL WALKTHROUGH PLAN OUT

Draws the board before every step of a `cube_walkthrough.py` walkthrough, with `@` on the block to
click (used for level 8: `levels/level8_pictures.txt`).  Single-letter colours, so it suits
red-only lamp levels best.

## Setting up on a new machine

    py -3.12 -m venv .venv
    .venv/Scripts/python -m pip install -r requirements.txt
    .venv/Scripts/python test_regressions.py        # should end with ALL REGRESSION TESTS PASS

## Lamp levels (6, 7, 8)

Redstone lamps (`LAMP` in a level file): red concrete must touch every lamp at once, then press
check answer.  A `// view: above` comment makes `cube_walkthrough.py` word steps for a player
looking down (front wall ahead, empty wall behind).  Level 7 and 8 were found with
`lamp_search.py` (see its docstring).  Key fact: a click moves one red exactly 2 cells, so the
number of reds in each parity class never changes - check that first; it often pins down
exactly which cells must end red.

## Level 9, "The Heart" (in progress)

Layout: `levels/level9.txt` (cells `HL{layer}R{filerow}C{col}`).
- `levels/level9_four_lamps.txt` lights front, left, back and right (128 actions, 29 bamboo) but
  not the floor.  Played in-game; it confirmed the powder rules.
- `levels/f/r2.txt` (new route) lights front, left and floor in 156 actions and 25 bamboo.
  Right and back don't fit in the remaining 7 bamboo from there; see the notes below.
- `levels/f/s4.txt` (best so far) lights front, right, left and floor in 192 actions and 31
  bamboo.  It is `rt.txt` (front + right + floor blue, 23), then the L9 pair walks back west for
  the left pop-up (`s3.txt`, 24), then r2's D3, yellow and floor-red steps.  The back is still
  missing: from s4 no back lamp with 1 bamboo, and none with 3 in layers 7-9 either (the reds left
  there can't move).
- Bamboo in s4: front 6, right 6 (blocker 4, extra C3 1, pop-up 1), left 1, floor 15 (C-stack
  blue 8, D3 3, yellow 4), shared opening 3.  The back needs material reserved earlier, for
  example the left lamp's leftover L9 pair (the old route's back, 5 bamboo), which D3 also uses.
- `levels/f/p3x.txt`: p3 without its C-stack section still lights the front, at 9 bamboo; that
  4-bamboo section only serves the floor blue.

Tools, all memory-capped (`--mem`):
- `heart_nb.py` exact search by bamboo, `heart_nb2.py` the same with compact states (about 10x
  more states), `heart_iw.py` novelty search (IW(1)/IW(2)), `heart_best.py` best-first; all take
  a plan prefix, a goal and a box `L a-b,R a-b,C a-b` (R = file row).  `heart_nb2.py` also takes
  a union of boxes joined by `+`, and a single number means one layer/row/column, for example
  `L8,R10,C9-17+L6-12,R6-14,C7-13`.

Route notes (typed rows):
- The left lamp pop-up (L9 row-9 pair at (9,1),(9,2) plus bamboo on L10 r(9,1)) costs 1 bamboo
  and leaves the pair in place for later use.
- Right lamp: either clear L9 bl(9,17) and pop up through L10 r(9,17), or get a red to L8 (9,10)
  or (9,12) and bamboo L8 r(9,11), then walk east.  Capped exact searches from `qt.txt` and
  `r2.txt` found no way with 4 or fewer bamboo using the reds near the centre.
- Right lamp with no blue: a red pair in L10's row-9 corridor at (9,15),(9,16), with the L9 pair
  walking east above it, gives L8 (9,15),(9,16) by two pop-ups (click L9 (9,14), (9,15), (9,16));
  then click L8 (9,16) to light the lamp.  Checked in `cw.py` with hand-placed reds.  The hard
  part is building that L10 pair: pop-ups and pop-downs only move a red between L8 and L10 in
  the same column, so two reds in adjacent columns have to come from elsewhere.
- Back lamp: a red at L8 (12,9) or (14,9) plus bamboo on L8 r(13,9), then walk south.  No way
  with 3 or fewer bamboo from `r2.txt` in layers 4-9.
- `heart_shorten.py LEVEL PLAN GOALCELLS OUT` shortens a plan that only lights some lamps,
  keeping its `== Title` parts.
- `heart_walkthrough.py LEVEL PLAN OUT` writes the picture walkthrough seen from above, with
  per-layer row numbers as the player typed the map
  (`levels/level9_four_lamps_walkthrough.txt`).

### Powder rules (level 9)

3D but oddly shaped, large, 5 redstone lamps, **32 bamboo**.  New mechanic, concrete powder (all
colours), as agreed with the player:
- Powder obeys gravity and falls straight down until something is under it.  Every powder
  starts resting on something.
- Falling into a water cell: it takes that cell, becomes concrete there, and the water is used up.
- Before it falls, powder is a fixed obstacle: nothing can click it or move into it.  After it
  becomes concrete it behaves like normal concrete.
- A whole stack of powder falls together when its support moves away.
- Water is an obstacle for chains; only falling powder can enter it.
- Nothing else has gravity.
- The four-lamp walkthrough is meant to check these rules in the game.
