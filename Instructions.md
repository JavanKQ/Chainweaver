Bamboo:
Clicking a stained glass block with bamboo in hand will change the block into that color concrete, consuming a bamboo. Resetting the puzzle will refresh your bamboo.
Puzzle Info:
In each level, your goal is to get a block of red concrete touching the sea lantern, and then click that sea lantern to submit your answer. You click concrete blocks to move chains around.
A "chain" is two blocks of the same color concrete separated by any number of stained glass of the same color (2 concrete next to each other is still a chain). If a single click could make a move in more than one direction, all possible moves will take place.

Clarified Rules (confirmed in-game):

Chains
- A chain is a straight line (one row or one column): concrete, then zero or more stained glass of the same color, then concrete of the same color.
- An empty cell or a different-colored block breaks a chain.
- Three same-color concrete in a row (R R R) is two overlapping chains: left+middle and middle+right. It is not one chain.
- Chains are re-detected after every move, so a move can create new chains or break old ones. (Believed true, not yet 100% confirmed.)

Clicking / Movement
- Clicking a concrete block makes every chain that ends at that block try to slide one cell in the direction of the clicked end (away from the chain's other end).
  - Example: a horizontal 1x2 chain; clicking the right block moves the whole chain one cell right.
- The whole chain moves together, including its glass.
- A chain moves only if the cell just past the clicked end is empty air.
- Blocked by: any other block (concrete or glass, any color), the edge of the grid, and the sea lantern.
- Each chain is checked on its own. If a click would move two chains and only one is blocked, the free one still moves.
- Corner case: A and B side by side, C directly below B. Clicking B moves chain A-B right and chain C-B up. The corner cell stays filled, one block appears to the right of it, one appears above it, and A's and C's old cells become empty. The block count stays the same.
  Before:   . . .      After:   . X .
            A B .               . X X
            . C .               . . .
- Middle-of-three case: clicking the middle of R R R does nothing. Each chain's next cell is filled by the other chain's far end, so both are blocked.
- Collision case (observed in-game): if one click moves two chains and both try to move a DIFFERENT block into the same cell, the result is not intuitive. Observed: a vertical chain's glass and a horizontal chain's concrete both moved into one cell; the glass ended up there and the concrete was lost. Plans should avoid these clicks entirely.
- Clicking glass (without bamboo) or a concrete block that isn't the end of any chain does nothing.

Bamboo
- Bamboo works on any stained glass, including loose glass that isn't part of a chain.
- It turns that glass into concrete of the SAME color (you cannot change colors).
- Each level gives a fixed number of bamboo. Resetting the puzzle refreshes it.

Winning
- Red CONCRETE (not red glass) must be directly up, down, left, or right of the sea lantern. Diagonals do not count.
- Then click the sea lantern to submit.
- There is no penalty for extra moves or for clicking the sea lantern too early. The only limit is the bamboo count.

Bi-Plane Puzzles
- Two flat 2D grids that cross in a "+" shape (seen from the side). One grid stands up like a wall (vertical plane); the other lies on its back (flat plane, not on the floor).
- They share exactly one horizontal line of cells (the intersection). Each cell in that line is ONE physical block/space that belongs to both planes at once.
- The intersection runs through the middle of both planes: the vertical plane continues above and below it, and the flat plane continues in front of and behind it.
- The intersection is mapped as a horizontal row in BOTH grids.
- Chains are still strictly straight. A chain can never bend from one plane into the other.
- Blocks DO transfer between planes, but only through the intersection. Example: a red chain of 2 slides through the flat plane until its front block sits in the intersection, directly under a red concrete in the vertical plane. That vertical pair is now a chain. Clicking the upper red moves the vertical chain up, carrying the intersection block with it (into the vertical plane). The same works going down.
- An intersection block can be a chain end in both planes at once. Clicking it moves every chain that can move (same multi-move rule as everywhere else).
- Plane edges block movement as usual.

Grid Notation (for sending layouts)
- Lowercase = stained glass, Capitalized = concrete, SEA = sea lantern, . = empty, # = wall (fixed, blocks movement).
- Colors: y = yellow, p = purple, r = red, g = green, l = lime, bk = black, bn = brown, bl = blue, w = white, pk = pink, o = orange.
- Grid is on a wall in front of the player; top row is written first.
- Bi-plane: send two grids (vertical plane and flat plane) and mark the intersection row in each.
  - Flat grid: top row = farthest from the player; rows move toward the player going down (passing through the intersection).
  - Both grids are the same width and their columns line up: column N of the intersection is column N in both grids.
- Cells may sit outside the main rectangle (for example, the sea lantern may be past the wall with an empty cell between it and the grid). Note these explicitly.

Future levels will introduce new rules/blocks. Add them here as they are confirmed.
