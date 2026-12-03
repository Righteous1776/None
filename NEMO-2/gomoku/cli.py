"""命令行入口。

    python3 cli.py selfplay 20      # 引擎自我对弈 20 手，打印每 5 手的局面
    python3 cli.py bench            # 测一下中局一步要多久
"""

from __future__ import annotations

import sys
import time

from board import BLACK, WHITE, Board
from engine import best_move


def selfplay(plies: int = 20, depth: int = 4, width: int = 8) -> Board:
    board = Board()
    color = BLACK
    start = time.perf_counter()
    for i in range(plies):
        move = best_move(board, color, depth=depth, width=width)
        if move is None:
            print("棋盘已满")
            break
        board.play(*move, color)
        if board.is_win(*move, color):
            print(f"第 {i + 1} 手，{'黑' if color == BLACK else '白'}胜于 {move}")
            break
        if (i + 1) % 5 == 0:
            print(f"\n第 {i + 1} 手，轮到{'白' if color == BLACK else '黑'}")
            print(board)
        color = WHITE if color == BLACK else BLACK
    print(f"\n{plies} 手共用 {time.perf_counter() - start:.2f}s")
    return board


def bench(depth: int = 4, width: int = 8) -> None:
    board = Board()
    opening = [(7, 7, BLACK), (7, 8, WHITE), (8, 8, BLACK), (6, 8, WHITE), (8, 7, BLACK)]
    for r, c, color in opening:
        board.play(r, c, color)
    start = time.perf_counter()
    move = best_move(board, WHITE, depth=depth, width=width)
    elapsed = time.perf_counter() - start
    print(board)
    print(f"\n白方选择 {move}，depth={depth} width={width}，用时 {elapsed * 1000:.0f} ms")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "bench"
    if command == "selfplay":
        selfplay(int(sys.argv[2]) if len(sys.argv) > 2 else 20)
    elif command == "bench":
        bench()
    else:
        print(__doc__)
        raise SystemExit(2)
