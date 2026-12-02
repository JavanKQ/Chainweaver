"""
Minecraft Level 4 cube puzzle simulator
======================================

Coordinates:
    x = column, 1..8 (left to right)
    y = row, 1..9 (row 1 is the sea-lantern wall)
    z = layer, 1..8 (layer 1 is the TOP; layer 8 is the BOTTOM)

Symbols:
    .   empty
    #   fixed wall
    S   sea lantern
    lowercase color = stained glass
    uppercase color = concrete

Run:
    python level4_simulator.py

The script loads the supplied board, validates it, and opens a small
command-line interface. Commands:
    show
    click X Y Z
    bamboo X Y Z
    reset
    chains X Y Z
    quit

Example:
    click 3 4 2
"""

from __future__ import annotations

from dataclasses import dataclass
from copy import deepcopy
from typing import Dict, Iterable, List, Optional, Tuple

Coord = Tuple[int, int, int]  # (x, y, z)

WIDTH = 8
HEIGHT = 9
LAYERS = 8
BAMBOO_START = 60

# One-character colors plus the two-character color codes in the supplied map.
COLOR_CODES = {"y", "p", "r", "g", "l", "bk", "bn", "bl", "w", "pk", "o", "a"}
SPECIAL_CODES = {"SEA"}

RAW_LAYERS = [
    [
        "########",
        "........",
        "..blpr...",
        "....p...",
        ".p.p....",
        "...bn....",
        "........",
        "...r....",
        "........",
    ],
    [
        "########",
        "...p....",
        "......r.",
        "........",
        ".....p..",
        ".g.bn....",
        ".....gg.",
        "...a....",
        "........",
    ],
    [
        "########",
        ".g......",
        "......bl.",
        "bl.......",
        "........",
        "...bn..o.",
        "o.......",
        "...a....",
        ".o.o....",
    ],
    [
        "########",
        "......p.",
        "..g.....",
        "...g....",
        ".....p..",
        "blg.bng..o",
        ".....g.pk",
        "...a....",
        "...r....",
    ],
    [
        "########",
        "...p....",
        "...r.bl..",
        "...r....",
        ".blggbl..o",
        "...bn...o",
        ".pkpkpkpkpkgpk",
        "...ar...",
        "........",
    ],
    [
        "########",
        ".......p",
        "bl..bl....",
        ".p....r.",
        ".....bl..",
        ".bl.bl....",
        "......g.",
        "...a...r",
        "........",
    ],
    [
        "#####SEA##",
        ".pg..g..",
        "blbl...r..",
        "r......p",
        "pp......",
        ".p......",
        ".....r..",
        ".r.a....",
        "........",
    ],
    [
        "########",
        "........",
        "........",
        "........",
        "ppp.....",
        "........",
        "........",
        "........",
        "........",
    ],
]


def tokenize_row(row: str) -> List[str]:
    """Tokenize compact notation, preferring known two/three-char tokens."""
    tokens: List[str] = []
    i = 0
    while i < len(row):
        if row.startswith("SEA", i):
            tokens.append("S")
            i += 3
        elif row.startswith("bl", i) or row.startswith("bn", i) or row.startswith("bk", i) or row.startswith("pk", i):
            tokens.append(row[i:i + 2])
            i += 2
        else:
            tokens.append(row[i])
            i += 1
    return tokens


def parse_board() -> List[List[List[str]]]:
    """Return board[z][y][x], with z=0 being the top layer."""
    if len(RAW_LAYERS) != LAYERS:
        raise ValueError(f"Expected {LAYERS} layers, got {len(RAW_LAYERS)}")

    board: List[List[List[str]]] = []
    for z, raw_layer in enumerate(RAW_LAYERS, start=1):
        if len(raw_layer) != HEIGHT:
            raise ValueError(f"Layer {z}: expected {HEIGHT} rows, got {len(raw_layer)}")
        layer: List[List[str]] = []
        for y, raw_row in enumerate(raw_layer, start=1):
            row = tokenize_row(raw_row)
            if len(row) != WIDTH:
                raise ValueError(
                    f"Layer {z}, row {y}: expected {WIDTH} cells, got {len(row)} "
                    f"after tokenizing {raw_row!r}: {row}"
                )
            for token in row:
                if token not in {".", "#", "S"} and token.lower() not in COLOR_CODES:
                    raise ValueError(f"Unknown cell token {token!r} at layer {z}, row {y}")
            layer.append(row)
        board.append(layer)
    return board


@dataclass(frozen=True)
class Chain:
    color: str
    axis: str
    cells: Tuple[Coord, ...]  # ordered from the non-clicked end to clicked end
    clicked_end: Coord
    direction: Coord          # unit vector in movement direction

    @property
    def destination(self) -> Coord:
        x, y, z = self.clicked_end
        dx, dy, dz = self.direction
        return (x + dx, y + dy, z + dz)


class Puzzle:
    def __init__(self) -> None:
        self.initial_board = parse_board()
        self.board = deepcopy(self.initial_board)
        self.bamboo = BAMBOO_START
        self.move_number = 0
        self.sea = self._find_sea()
        self._validate_initial()

    def _find_sea(self) -> Coord:
        found = []
        for z in range(LAYERS):
            for y in range(HEIGHT):
                for x in range(WIDTH):
                    if self.initial_board[z][y][x] == "S":
                        found.append((x + 1, y + 1, z + 1))
        if len(found) != 1:
            raise ValueError(f"Expected exactly one sea lantern, found {len(found)}")
        return found[0]

    def _validate_initial(self) -> None:
        # Walls and sea lantern are fixed blockers; the sea lantern is in layer 7,
        # row 1, column 6 according to the supplied notation.
        if self.sea != (6, 1, 7):
            raise ValueError(f"Unexpected sea lantern coordinate: {self.sea}")
        if self.bamboo != 60:
            raise ValueError("Unexpected bamboo count")

    def inside(self, c: Coord) -> bool:
        x, y, z = c
        return 1 <= x <= WIDTH and 1 <= y <= HEIGHT and 1 <= z <= LAYERS

    def get(self, c: Coord) -> str:
        x, y, z = c
        if not self.inside(c):
            return "#"
        return self.board[z - 1][y - 1][x - 1]

    def set(self, c: Coord, value: str) -> None:
        x, y, z = c
        if not self.inside(c):
            raise IndexError(c)
        self.board[z - 1][y - 1][x - 1] = value

    @staticmethod
    def is_glass(value: str) -> bool:
        return value in COLOR_CODES

    @staticmethod
    def is_concrete(value: str) -> bool:
        return len(value) > 0 and value != "." and value not in {"#", "S"} and value.lower() in COLOR_CODES and value.isupper()

    @staticmethod
    def color_of(value: str) -> str:
        return value.lower()

    def bamboo_convert(self, c: Coord) -> None:
        value = self.get(c)
        if not self.inside(c) or not self.is_glass(value):
            raise ValueError(f"{c} is not stained glass")
        if self.bamboo <= 0:
            raise ValueError("No bamboo remaining")
        self.set(c, value.upper())
        self.bamboo -= 1
        self.move_number += 1

    def _scan_chain(self, clicked: Coord, axis: str, sign: int) -> Optional[Chain]:
        """Find a chain for which clicked is one endpoint, scanning one direction."""
        vectors = {
            "x": (1, 0, 0),
            "y": (0, 1, 0),
            "z": (0, 0, 1),
        }
        vx, vy, vz = vectors[axis]
        step = (vx * sign, vy * sign, vz * sign)
        clicked_value = self.get(clicked)
        if not self.is_concrete(clicked_value):
            return None
        color = self.color_of(clicked_value)

        cells = [clicked]
        pos = clicked
        while True:
            nxt = (pos[0] + step[0], pos[1] + step[1], pos[2] + step[2])
            value = self.get(nxt)
            if value == color:  # matching stained glass
                cells.append(nxt)
                pos = nxt
                continue
            if value == color.upper():  # matching concrete: other endpoint
                cells.append(nxt)
                # Movement is away from the other endpoint, toward clicked-end side.
                # The clicked endpoint moves in the opposite direction to scan.
                direction = (-step[0], -step[1], -step[2])
                # Store cells in order from far endpoint to clicked endpoint.
                ordered = tuple(reversed(cells))
                return Chain(color, axis, ordered, clicked, direction)
            return None

    def chains_for_click(self, c: Coord) -> List[Chain]:
        if not self.is_concrete(self.get(c)):
            return []
        found: List[Chain] = []
        for axis in ("x", "y", "z"):
            for sign in (-1, 1):
                chain = self._scan_chain(c, axis, sign)
                if chain is not None:
                    found.append(chain)
        # A chain can only be found once per axis, but keep a defensive de-duplication.
        unique = {}
        for chain in found:
            key = (chain.axis, frozenset(chain.cells), chain.clicked_end, chain.direction)
            unique[key] = chain
        return list(unique.values())

    def _cell_is_empty_air(self, c: Coord) -> bool:
        return self.inside(c) and self.get(c) == "."

    def click(self, c: Coord, reject_collisions: bool = True) -> Dict[str, object]:
        chains = self.chains_for_click(c)
        if not chains:
            return {"moved": [], "blocked": [], "unsafe": [], "message": "No chain ends at that concrete."}

        movable: List[Chain] = []
        blocked: List[Chain] = []
        for chain in chains:
            if self._cell_is_empty_air(chain.destination):
                movable.append(chain)
            else:
                blocked.append(chain)

        # Snapshot-based simultaneous translation. A corner junction is legal:
        # two chains can write the SAME color/type into their shared pivot while
        # the clicked pivot block itself branches into both movement directions.
        # Only conflicting block types/colors writing to one destination are
        # treated as the known unpredictable collision case.
        before = deepcopy(self.board)
        writes: Dict[Coord, str] = {}
        incoming: Dict[Coord, List[str]] = {}
        clears = set()
        for chain in movable:
            for cell in chain.cells:
                value = self.get(cell)
                dx, dy, dz = chain.direction
                dest = (cell[0] + dx, cell[1] + dy, cell[2] + dz)
                incoming.setdefault(dest, []).append(value)
                # Preserve the first value for now; conflicts are checked below.
                writes.setdefault(dest, value)
                clears.add(cell)

        conflicting_destinations = {
            dest for dest, values in incoming.items() if len(set(values)) > 1
        }
        unsafe = [
            chain for chain in movable
            if any(
                (cell[0] + chain.direction[0],
                 cell[1] + chain.direction[1],
                 cell[2] + chain.direction[2]) in conflicting_destinations
                for cell in chain.cells
            )
        ]
        if unsafe and reject_collisions:
            return {
                "moved": [],
                "blocked": blocked,
                "unsafe": unsafe,
                "message": "Rejected: different block types/colors would write to the same cell. No changes made.",
            }

        # Apply all clears, then all writes. In a safe move, every destination
        # should either be empty or be vacated by the same movement.
        for cell in clears:
            self.set(cell, ".")
        for dest, value in writes.items():
            if self.get(dest) != "." and dest not in clears:
                if reject_collisions:
                    self.board = before
                    return {
                        "moved": [],
                        "blocked": blocked,
                        "unsafe": movable,
                        "message": "Rejected: destination became occupied. No changes made.",
                    }
            self.set(dest, value)

        self.move_number += 1
        return {
            "moved": movable,
            "blocked": blocked,
            "unsafe": unsafe,
            "message": f"Moved {len(movable)} chain(s); {len(blocked)} chain(s) blocked.",
        }

    def is_won(self) -> bool:
        x, y, z = self.sea
        for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            c = (x + dx, y + dy, z + dz)
            if self.is_concrete(self.get(c)) and self.color_of(self.get(c)) == "r":
                return True
        return False

    def show(self) -> None:
        print(f"\nBamboo: {self.bamboo}/{BAMBOO_START} | actions: {self.move_number} | won: {self.is_won()}")
        print(f"Sea lantern: {self.sea} (x, y, z)")
        for z in range(1, LAYERS + 1):
            print(f"\n--- Layer {z} ---")
            for y in range(1, HEIGHT + 1):
                print(" ".join(f"{self.get((x, y, z)):>2}" for x in range(1, WIDTH + 1)))

    def describe_chains(self, c: Coord) -> None:
        chains = self.chains_for_click(c)
        if not chains:
            print("No chains end at that coordinate.")
            return
        for i, chain in enumerate(chains, 1):
            print(
                f"{i}. {chain.color.upper()} axis={chain.axis} "
                f"cells={chain.cells} clicked_end={chain.clicked_end} "
                f"direction={chain.direction} destination={chain.destination} "
                f"{'MOVABLE' if self._cell_is_empty_air(chain.destination) else 'BLOCKED'}"
            )

    def reset(self) -> None:
        self.board = deepcopy(self.initial_board)
        self.bamboo = BAMBOO_START
        self.move_number = 0


def main() -> None:
    puzzle = Puzzle()
    print("Level 4 simulator loaded.")
    print("Coordinates are X Y Z: columns, rows, layers (layer 1 is TOP).")
    print("Type 'help' for commands.")
    puzzle.show()

    while True:
        try:
            raw = input("\nlevel4> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break
        if not raw:
            continue
        parts = raw.split()
        command = parts[0].lower()

        if command in {"quit", "exit", "q"}:
            break
        if command in {"help", "h", "?"}:
            print("Commands:")
            print("  show")
            print("  click X Y Z")
            print("  bamboo X Y Z")
            print("  chains X Y Z")
            print("  reset")
            print("  quit")
            continue
        if command == "show":
            puzzle.show()
            continue
        if command == "reset":
            puzzle.reset()
            print("Board and bamboo reset.")
            continue
        if command in {"click", "bamboo", "chains"}:
            if len(parts) != 4:
                print(f"Usage: {command} X Y Z")
                continue
            try:
                c = tuple(map(int, parts[1:4]))
                if not puzzle.inside(c):
                    raise ValueError("Coordinates are outside the cube.")
                if command == "bamboo":
                    puzzle.bamboo_convert(c)
                    print(f"Converted {c}; bamboo remaining: {puzzle.bamboo}.")
                elif command == "chains":
                    puzzle.describe_chains(c)
                else:
                    result = puzzle.click(c, reject_collisions=True)
                    print(result["message"])
                    if result["moved"]:
                        for chain in result["moved"]:
                            print(f"  moved {chain.color.upper()} {chain.axis}-chain: {chain.cells}")
                    if result["blocked"]:
                        for chain in result["blocked"]:
                            print(f"  blocked {chain.color.upper()} {chain.axis}-chain: {chain.cells}")
                    if result["unsafe"]:
                        print(f"  unsafe chains: {len(result['unsafe'])}")
                    if puzzle.is_won():
                        print("WIN CONDITION REACHED! Click the sea lantern in Minecraft to submit.")
                continue
            except Exception as exc:
                print(f"Error: {exc}")
                continue
        print("Unknown command. Type 'help'.")


if __name__ == "__main__":
    main()
