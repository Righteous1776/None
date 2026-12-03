"""让引擎和随机走子对局，验证它不只是能通过单元测试。

    python3 tournament.py 10        # 10 局，黑白各半
    python3 tournament.py 10 4      # 指定搜索深度

随机一方只做一件事：从所有合法点里等概率选一个。它不会堵四，也不会连五。
这个对手很弱，所以结果只有两种意义：
  - 全胜：引擎至少在「把棋下完」这件事上没有坏。
  - 输了：有 bug，而且能被复现。
"""

from __future__ import annotations

import random
import sys

from board import BLACK, WHITE, Board, other
from engine import best_move


def random_move(board: Board, rng: random.Random) -> tuple[int, int]:
    return rng.choice(board.neighbors(distance=2))


def one_game(engine_color: int, depth: int, seed: int) -> tuple[int, int]:
    """返回（胜者, 手数）。胜者 0 表示和棋。"""
    rng = random.Random(seed)
    board = Board()
    color = BLACK
    while not board.full():
        if color == engine_color:
            move = best_move(board, color, depth=depth, width=8)
        else:
            move = random_move(board, rng)
        board.play(*move, color)
        if board.is_win(*move, color):
            return color, len(board.moves)
        color = other(color)
    return 0, len(board.moves)


def main() -> None:
    games = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    depth = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    wins = draws = losses = 0
    total_moves = 0
    for i in range(games):
        engine_color = BLACK if i % 2 == 0 else WHITE
        winner, moves = one_game(engine_color, depth, seed=1000 + i)
        total_moves += moves
        if winner == engine_color:
            wins += 1
            mark = "胜"
        elif winner == 0:
            draws += 1
            mark = "和"
        else:
            losses += 1
            mark = "负"
        side = "黑" if engine_color == BLACK else "白"
        print(f"第 {i + 1:2d} 局  引擎执{side}  {mark}  共 {moves} 手")
    print(f"\n{games} 局：{wins} 胜 {draws} 和 {losses} 负，平均 {total_moves / games:.1f} 手")


if __name__ == "__main__":
    main()
