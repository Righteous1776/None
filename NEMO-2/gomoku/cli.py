"""命令行入口。

    python3 cli.py bench            # 测一下中局一步要多久
    python3 cli.py selfplay 20      # 引擎自我对弈 20 手
    python3 cli.py play             # 你执黑，和引擎下一盘
    python3 cli.py play white       # 你执白
"""

from __future__ import annotations

import sys
import time

from board import BLACK, WHITE, Board, other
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
        color = other(color)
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


def play(human_color: int = BLACK, depth: int = 4, width: int = 8) -> None:
    board = Board()
    turn = BLACK
    while not board.full():
        print()
        print(board)
        if turn == human_color:
            raw = input("你的落子（行 列，如 7 7；q 退出）：").strip()
            if raw.lower() in ("q", "quit", "exit"):
                print("已退出，棋盘不保存。")
                return
            try:
                r, c = (int(x) for x in raw.replace(",", " ").split())
                board.play(r, c, human_color)
            except ValueError as exc:
                print(f"无效输入：{exc}。示例：7 7")
                continue
        else:
            move = best_move(board, other(human_color), depth=depth, width=width)
            if move is None:
                break
            board.play(*move, other(human_color))
            print(f"引擎落子：{move[0]} {move[1]}")

        r, c, color = board.moves[-1]
        if board.is_win(r, c, color):
            print()
            print(board)
            print("\n你赢了。" if color == human_color else "\n引擎赢了。")
            return
        turn = other(turn)
    print("棋盘已满，和棋。")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "bench"
    if command == "selfplay":
        selfplay(int(sys.argv[2]) if len(sys.argv) > 2 else 20)
    elif command == "bench":
        bench()
    elif command == "play":
        color = WHITE if len(sys.argv) > 2 and sys.argv[2].lower() == "white" else BLACK
        play(color)
    else:
        print(__doc__)
        raise SystemExit(2)
