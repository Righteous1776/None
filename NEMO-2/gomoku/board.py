"""15×15 五子棋棋盘。零依赖。

坐标一律用 (row, col)，左上角是 (0, 0)。
棋色：0 空、1 黑、2 白。
"""

from __future__ import annotations

SIZE = 15
EMPTY, BLACK, WHITE = 0, 1, 2
DIRECTIONS = ((0, 1), (1, 0), (1, 1), (1, -1))


class Board:
    def __init__(self, size: int = SIZE):
        self.size = size
        self.cells = [[EMPTY] * size for _ in range(size)]
        self.moves: list[tuple[int, int, int]] = []

    # --- 基本读写 ---------------------------------------------------------

    def in_bounds(self, r: int, c: int) -> bool:
        return 0 <= r < self.size and 0 <= c < self.size

    def get(self, r: int, c: int) -> int:
        return self.cells[r][c]

    def play(self, r: int, c: int, color: int) -> None:
        if color not in (BLACK, WHITE):
            raise ValueError(f"bad color: {color}")
        if not self.in_bounds(r, c):
            raise ValueError(f"off board: {(r, c)}")
        if self.cells[r][c] != EMPTY:
            raise ValueError(f"occupied: {(r, c)}")
        self.cells[r][c] = color
        self.moves.append((r, c, color))

    def undo(self) -> tuple[int, int, int]:
        r, c, color = self.moves.pop()
        self.cells[r][c] = EMPTY
        return r, c, color

    def copy(self) -> "Board":
        b = Board(self.size)
        b.cells = [row[:] for row in self.cells]
        b.moves = list(self.moves)
        return b

    # --- 胜负 -------------------------------------------------------------

    def is_win(self, r: int, c: int, color: int | None = None) -> bool:
        """(r, c) 这一子是否让 color 连成五。不改变棋盘。"""
        color = self.cells[r][c] if color is None else color
        if color == EMPTY:
            return False
        for dr, dc in DIRECTIONS:
            n = 1
            for sign in (1, -1):
                rr, cc = r + dr * sign, c + dc * sign
                while self.in_bounds(rr, cc) and self.cells[rr][cc] == color:
                    n += 1
                    rr += dr * sign
                    cc += dc * sign
            if n >= 5:
                return True
        return False

    def winner(self) -> int:
        if not self.moves:
            return EMPTY
        r, c, color = self.moves[-1]
        return color if self.is_win(r, c, color) else EMPTY

    # --- 候选点 -----------------------------------------------------------

    def neighbors(self, distance: int = 2) -> list[tuple[int, int]]:
        """所有距已有棋子切比雪夫距离 ≤ distance 的空点。空盘返回天元。"""
        if not self.moves:
            return [(self.size // 2, self.size // 2)]
        seen: set[tuple[int, int]] = set()
        for r, c, _ in self.moves:
            for dr in range(-distance, distance + 1):
                for dc in range(-distance, distance + 1):
                    rr, cc = r + dr, c + dc
                    if self.in_bounds(rr, cc) and self.cells[rr][cc] == EMPTY:
                        seen.add((rr, cc))
        return sorted(seen)

    def stones(self, color: int | None = None) -> list[tuple[int, int]]:
        return [(r, c) for r, c, col in self.moves if color is None or col == color]

    def full(self) -> bool:
        return len(self.moves) == self.size * self.size

    def __str__(self) -> str:
        marks = {EMPTY: "·", BLACK: "X", WHITE: "O"}
        header = "    " + " ".join(f"{c:2d}" for c in range(self.size))
        rows = [header]
        for r in range(self.size):
            line = f"{r:3d} " + " ".join(f" {marks[self.cells[r][c]]}" for c in range(self.size))
            rows.append(line)
        return "\n".join(rows)


def other(color: int) -> int:
    return WHITE if color == BLACK else BLACK
