"""一个能下棋的五子棋引擎：形状打分 + alpha-beta。

它不追求强度。它追求三件事：无依赖、可读、每一步都能被测试解释。

已知的简化（写在代码里，不写在脚注里）：
  - 棋形用「落点 ±4 格的九格窗口」做字符串匹配，只认单缺口（.XXX.、.X.XX.、XX.XX）。
    双缺口、长连、以及需要两步才成立的双威胁，都不在表里。
  - 深度默认 4，宽度默认 8。它算不清超过 4 步的交换。
  - 没有禁手规则。先连成五者胜。
"""

from __future__ import annotations

from board import EMPTY, Board, other

MATE = 1_000_000_000

FIVE = 10_000_000
OPEN_FOUR = 1_000_000
FOUR = 100_000
OPEN_THREE = 20_000
THREE = 2_000
OPEN_TWO = 300
TWO = 60
ONE = 5


BROKEN_THREE = 12_000

# 以落点为中心、左右各 4 格的窗口。X = 己方，O = 对手或边界，. = 空。
# 表按分值从高到低排列，取窗口内命中的最高分。
PATTERNS: tuple[tuple[str, int], ...] = (
    ("XXXXX", FIVE),
    (".XXXX.", OPEN_FOUR),
    ("XXXX.", FOUR),
    (".XXXX", FOUR),
    ("XXX.X", FOUR),
    ("X.XXX", FOUR),
    ("XX.XX", FOUR),
    (".XXX.", OPEN_THREE),
    (".XX.X.", BROKEN_THREE),
    (".X.XX.", BROKEN_THREE),
    ("XXX", THREE),
    (".XX.", OPEN_TWO),
    ("XX", TWO),
    ("X.X", TWO),
    ("X", ONE),
)


def _window(board: Board, r: int, c: int, dr: int, dc: int, color: int) -> str:
    """把经过 (r, c) 的九格线写成字符串，落点记为 X。"""
    chars = []
    for k in range(-4, 5):
        if k == 0:
            chars.append("X")
            continue
        rr, cc = r + dr * k, c + dc * k
        if not board.in_bounds(rr, cc):
            chars.append("O")
        else:
            v = board.get(rr, cc)
            chars.append("X" if v == color else ("O" if v == other(color) else "."))
    return "".join(chars)


def _line_score(board: Board, r: int, c: int, dr: int, dc: int, color: int) -> int:
    window = _window(board, r, c, dr, dc, color)
    best = 0
    for pattern, value in PATTERNS:
        if pattern in window and value > best:
            best = value
    return best


def point_score(board: Board, r: int, c: int, color: int) -> int:
    """在空点 (r, c) 落 color 的形状价值。不改变棋盘。"""
    if not board.in_bounds(r, c) or board.get(r, c) != EMPTY:
        return 0
    total = sum(_line_score(board, r, c, dr, dc, color)
                for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)))
    # 中心倾向只值 1 分，纯为了同分时的稳定排序
    center = board.size // 2
    total += max(0, 7 - abs(r - center) - abs(c - center))
    return total


def move_score(board: Board, r: int, c: int, color: int) -> float:
    """进攻价值 + 0.85 × 防守价值。"""
    attack = point_score(board, r, c, color)
    defend = point_score(board, r, c, other(color))
    return attack + 0.85 * defend


def candidates(board: Board, color: int, width: int = 10) -> list[tuple[int, int]]:
    moves = board.neighbors(distance=2)
    moves.sort(key=lambda rc: move_score(board, rc[0], rc[1], color), reverse=True)
    return moves[:width]


def _winning_move(board: Board, color: int) -> tuple[int, int] | None:
    for r, c in board.neighbors(distance=1):
        if point_score(board, r, c, color) >= FIVE:
            return r, c
    return None


def evaluate(board: Board, color: int, sample: int = 12) -> int:
    """静态评估：双方各自最好的落点之差。"""
    moves = candidates(board, color, width=sample)
    if not moves:
        return 0
    mine = max(point_score(board, r, c, color) for r, c in moves)
    theirs = max(point_score(board, r, c, other(color)) for r, c in moves)
    return mine - int(1.1 * theirs)


def _negamax(board: Board, color: int, depth: int, alpha: int, beta: int,
             width: int, ply: int) -> int:
    if depth == 0:
        return evaluate(board, color)
    moves = candidates(board, color, width=width)
    if not moves:
        return 0
    best = -MATE
    for r, c in moves:
        board.play(r, c, color)
        if board.is_win(r, c, color):
            score = MATE - ply
        else:
            score = -_negamax(board, other(color), depth - 1, -beta, -alpha, width, ply + 1)
        board.undo()
        if score > best:
            best = score
        if best > alpha:
            alpha = best
        if alpha >= beta:
            break
    return best


def best_move(board: Board, color: int, depth: int = 4, width: int = 8) -> tuple[int, int] | None:
    """返回 (r, c)。棋盘已满返回 None。"""
    if board.full():
        return None

    # 1. 能赢就赢
    win = _winning_move(board, color)
    if win:
        return win

    # 2. 对手下一手能赢就挡。挡点取攻防分最高的那个。
    block = _winning_move(board, other(color))
    if block:
        ends = [rc for rc in board.neighbors(distance=1)
                if point_score(board, rc[0], rc[1], other(color)) >= FIVE]
        ends.sort(key=lambda rc: move_score(board, rc[0], rc[1], color), reverse=True)
        return ends[0]

    # 3. 搜索
    moves = candidates(board, color, width=width)
    if not moves:
        return None
    best, best_score = moves[0], -MATE
    alpha = -MATE
    for r, c in moves:
        board.play(r, c, color)
        score = -_negamax(board, other(color), depth - 1, -MATE, -alpha, width, 1)
        board.undo()
        if score > best_score:
            best, best_score = (r, c), score
        if score > alpha:
            alpha = score
    return best
