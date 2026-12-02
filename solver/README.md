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

## Next: level 9, "The Heart" (not started - waiting for the layout)

3D but oddly shaped, large, 5 redstone lamps, **32 bamboo**.  New mechanic, concrete powder (all
colours), as agreed with the player:
- Powder obeys gravity and falls straight down until something is under it.  Every powder
  starts resting on something.
- Falling into a water cell: it takes that cell, becomes concrete there, and the water is used up.
- Before it falls, powder is a fixed obstacle: nothing can click it or move into it.  After it
  becomes concrete it behaves like normal concrete.
- Taking support out from under a stack: the player can drop only the bottom powder by
  clicking the block straight back, or let the whole stack fall.  Model both.
- Nothing else has gravity.
- Still to ask if it matters: can chains slide into water?  Does powder that passes next to
  water (not into it) harden?
