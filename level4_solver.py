"""
Level 4 automated solver (experimental beam search)
===================================================

Keep this file beside level4_simulator.py.

Run:
    python level4_solver.py

The solver searches for ANY collision-free legal solution using at most 60
bamboo. It does not optimize move count or bamboo usage. Because the puzzle's
state space is very large, this is an experimental heuristic search, not a
guarantee of finding a solution.

Coordinates: X column 1..8, Y row 1..9, Z layer 1..8.
"""

from __future__ import annotations

import argparse
import heapq
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from level4_simulator import Puzzle, WIDTH, HEIGHT, LAYERS, COLOR_CODES

Coord = Tuple[int, int, int]
VECTORS = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}
COLORS = sorted(COLOR_CODES)
# Compact byte encoding: 0 empty, 1 wall, 2 sea, then glass/concrete pairs.
TOKENS = [".", "#", "S"]
for color in COLORS:
    TOKENS.extend([color, color.upper()])
TO_ID = {token: i for i, token in enumerate(TOKENS)}
EMPTY, WALL, SEA = 0, 1, 2
GLASS_IDS = {TO_ID[c] for c in COLORS}
CONCRETE_IDS = {TO_ID[c.upper()] for c in COLORS}
COLOR_OF_ID = {}
for c in COLORS:
    COLOR_OF_ID[TO_ID[c]] = c
    COLOR_OF_ID[TO_ID[c.upper()]] = c


def coord_to_index(c: Coord) -> int:
    x, y, z = c
    return ((z - 1) * HEIGHT + (y - 1)) * WIDTH + (x - 1)


def index_to_coord(i: int) -> Coord:
    x = i % WIDTH + 1
    y = (i // WIDTH) % HEIGHT + 1
    z = i // (WIDTH * HEIGHT) + 1
    return x, y, z


def offset(i: int, dx: int, dy: int, dz: int) -> Optional[int]:
    x, y, z = index_to_coord(i)
    nx, ny, nz = x + dx, y + dy, z + dz
    if not (1 <= nx <= WIDTH and 1 <= ny <= HEIGHT and 1 <= nz <= LAYERS):
        return None
    return coord_to_index((nx, ny, nz))


def initial_state() -> bytes:
    p = Puzzle()
    flat = []
    for z in range(1, LAYERS + 1):
        for y in range(1, HEIGHT + 1):
            for x in range(1, WIDTH + 1):
                flat.append(TO_ID[p.get((x, y, z))])
    return bytes(flat)


SEA_INDEX = coord_to_index((6, 1, 7))
GOAL_INDICES = [
    i for i in (
        offset(SEA_INDEX, 1, 0, 0), offset(SEA_INDEX, -1, 0, 0),
        offset(SEA_INDEX, 0, 1, 0), offset(SEA_INDEX, 0, -1, 0),
        offset(SEA_INDEX, 0, 0, 1), offset(SEA_INDEX, 0, 0, -1),
    ) if i is not None
]


@dataclass(frozen=True)
class Action:
    kind: str                 # "b" bamboo or "c" click
    index: int

    def describe(self) -> str:
        x, y, z = index_to_coord(self.index)
        return f"{'BAMBOO' if self.kind == 'b' else 'CLICK'} ({x},{y},{z})"


@dataclass
class Node:
    board: bytes
    bamboo: int
    actions: Tuple[Action, ...]


def is_glass(v: int) -> bool:
    return v in GLASS_IDS


def is_concrete(v: int) -> bool:
    return v in CONCRETE_IDS


def chains_for_click(board: bytes, clicked: int):
    """Yield (cells, direction, color) for each chain ending at clicked."""
    if not is_concrete(board[clicked]):
        return
    color = COLOR_OF_ID[board[clicked]]
    for axis in ("x", "y", "z"):
        dx, dy, dz = VECTORS[axis]
        for sign in (-1, 1):
            sx, sy, sz = dx * sign, dy * sign, dz * sign
            cells = [clicked]
            pos = clicked
            while True:
                nxt = offset(pos, sx, sy, sz)
                if nxt is None:
                    break
                v = board[nxt]
                if is_glass(v) and COLOR_OF_ID[v] == color:
                    cells.append(nxt)
                    pos = nxt
                    continue
                if is_concrete(v) and COLOR_OF_ID[v] == color:
                    cells.append(nxt)
                    # Direction is away from the other endpoint, toward clicked side.
                    direction = (-sx, -sy, -sz)
                    yield tuple(cells), direction, color
                break


def apply_click(board: bytes, clicked: int):
    """Return (new_board, unsafe) or None if no chain moves."""
    found = list(chains_for_click(board, clicked))
    if not found:
        return None

    movable = []
    for cells, direction, color in found:
        dx, dy, dz = direction
        end = cells[0]  # cells are ordered clicked -> other endpoint
        # clicked endpoint is cells[0], and movement is away from other end.
        dest = offset(clicked, dx, dy, dz)
        if dest is not None and board[dest] == EMPTY:
            movable.append((cells, direction, color))
    if not movable:
        return None

    writes: Dict[int, List[int]] = {}
    clears = set()
    for cells, (dx, dy, dz), color in movable:
        for cell in cells:
            dest = offset(cell, dx, dy, dz)
            if dest is None:
                return None
            writes.setdefault(dest, []).append(board[cell])
            clears.add(cell)

    # Avoid observed cross-chain collisions: different block types/colors
    # trying to occupy the same destination.
    if any(len(set(vals)) > 1 for vals in writes.values()):
        return None

    new = bytearray(board)
    for cell in clears:
        new[cell] = EMPTY
    for dest, vals in writes.items():
        if new[dest] != EMPTY and dest not in clears:
            return None
        new[dest] = vals[0]
    return bytes(new)


def won(board: bytes) -> bool:
    return any(is_concrete(board[i]) and COLOR_OF_ID[board[i]] == "r" for i in GOAL_INDICES)


def heuristic(board: bytes, bamboo_used: int) -> float:
    """Lower is better. Deliberately rewards progress toward the lantern."""
    if won(board):
        return -100000.0
    red_concrete = [i for i, v in enumerate(board) if is_concrete(v) and COLOR_OF_ID[v] == "r"]
    red_glass = [i for i, v in enumerate(board) if is_glass(v) and COLOR_OF_ID[v] == "r"]

    # A red concrete next to the target is the goal. Concrete is strongly weighted.
    if red_concrete:
        d_conc = min(
            sum(abs(a - b) for a, b in zip(index_to_coord(i), index_to_coord(g)))
            for i in red_concrete for g in GOAL_INDICES
        )
    else:
        d_conc = 20

    # Red glass near the goal is a promising conversion candidate.
    if red_glass:
        d_glass = min(
            sum(abs(a - b) for a, b in zip(index_to_coord(i), index_to_coord(g)))
            for i in red_glass for g in GOAL_INDICES
        )
    else:
        d_glass = 20

    # Count concrete red blocks and nearby red material as a weak tie-breaker.
    red_count = len(red_concrete)
    nearby_red = sum(1 for i in red_concrete + red_glass
                     if sum(abs(a-b) for a,b in zip(index_to_coord(i), (6,1,7))) <= 4)
    return 8.0 * d_conc + 2.0 * d_glass - 0.15 * red_count - 0.05 * nearby_red + 0.02 * bamboo_used


def generate_successors(node: Node):
    board = node.board
    actions = node.actions

    # Bamboo conversion candidates: all glass can be converted, including loose glass.
    for i, v in enumerate(board):
        if is_glass(v) and node.bamboo > 0:
            new = bytearray(board)
            new[i] = TO_ID[COLOR_OF_ID[v].upper()]
            yield Node(bytes(new), node.bamboo - 1, actions + (Action("b", i),))

    # Click candidates: concrete cells that currently terminate at least one chain.
    for i, v in enumerate(board):
        if not is_concrete(v):
            continue
        new_board = apply_click(board, i)
        if new_board is not None and new_board != board:
            yield Node(new_board, node.bamboo, actions + (Action("c", i),))


def save_solution(node: Node, filename: str = "level4_solution.json") -> None:
    data = {
        "bamboo_used": 60 - node.bamboo,
        "remaining_bamboo": node.bamboo,
        "action_count": len(node.actions),
        "actions": [
            {"kind": a.kind, "coordinate": index_to_coord(a.index), "text": a.describe()}
            for a in node.actions
        ],
    }
    Path(filename).write_text(json.dumps(data, indent=2), encoding="utf-8")


def solve(width: int = 1200, max_depth: int = 100, max_seconds: int = 3600,
          checkpoint_every: int = 5):
    start_time = time.time()
    root = Node(initial_state(), 60, ())
    beam = [root]
    visited = {(root.board, root.bamboo)}
    best = root
    best_score = heuristic(root.board, 0)

    print(f"Starting beam search: width={width}, max_depth={max_depth}, time_limit={max_seconds}s")
    print(f"Initial heuristic score: {best_score:.2f}")
    for depth in range(1, max_depth + 1):
        next_nodes: List[Tuple[float, int, Node]] = []
        serial = 0
        for node in beam:
            if time.time() - start_time >= max_seconds:
                print("Time limit reached.")
                return best, False

            for child in generate_successors(node):
                key = (child.board, child.bamboo)
                if key in visited:
                    continue
                visited.add(key)

                if won(child.board):
                    print(f"\nSOLUTION FOUND at depth {depth}!")
                    save_solution(child)
                    return child, True

                score = heuristic(child.board, 60 - child.bamboo)
                if score < best_score:
                    best, best_score = child, score
                    print(f"Depth {depth}: best score {best_score:.2f}, "
                          f"bamboo used {60-child.bamboo}, actions {len(child.actions)}")

                heapq.heappush(next_nodes, (score, serial, child))
                serial += 1

        if not next_nodes:
            print("Search frontier exhausted.")
            break
        beam = [heapq.heappop(next_nodes)[2] for _ in range(min(width, len(next_nodes)))]

        if depth % checkpoint_every == 0:
            print(f"Depth {depth}: beam={len(beam):,}, visited={len(visited):,}, "
                  f"elapsed={time.time()-start_time:.1f}s, best={best_score:.2f}")
            # Save best-known path for recovery/inspection.
            save_solution(best, "level4_best_progress.json")

    print(f"Search ended without a proven solution. Best score: {best_score:.2f}")
    save_solution(best, "level4_best_progress.json")
    return best, False


def main():
    parser = argparse.ArgumentParser(description="Search for a legal Level 4 solution.")
    parser.add_argument("--width", type=int, default=1200, help="beam width (default 1200)")
    parser.add_argument("--depth", type=int, default=100, help="maximum action depth")
    parser.add_argument("--seconds", type=int, default=3600, help="time limit")
    args = parser.parse_args()
    node, success = solve(args.width, args.depth, args.seconds)
    print("\n" + ("SOLUTION" if success else "BEST PROGRESS"))
    print(f"Bamboo used: {60-node.bamboo}")
    print(f"Actions: {len(node.actions)}")
    for number, action in enumerate(node.actions, 1):
        print(f"{number:4}. {action.describe()}")


if __name__ == "__main__":
    main()
