"""一个能下棋的五子棋引擎：形状打分 + alpha-beta。

它不追求强度。它追求三件事：无依赖、可读、每一步都能被测试解释。

已知的简化（写在代码里，不写在脚注里）：
  - 只认连续棋形，不认跳三（X.XX）与跳四（XX.X）。这会让它在复杂局面下变弱。
  - 深度默认 4，宽度默认 8。它算不清超过 4 步的交换。
  - 没有禁手规则。先连成五者胜。
"""

from __future__ import annotations

from board import BLACK, EMPTY, WHITE, Board, other

MATE = 1_000_000_000

FIVE = 10_000_000
OPEN_FOUR = 1_000_000
FOUR = 100_000
OPEN_THREE = 20_000
THREE = 2_000
OPEN_TWO = 300
TWO = 60
ONE = 5


def _shape(board: Board, r: int, c: int, dr: int, dc: int, color: int) -> tuple[int, int]:
    """假设 (r, c) 落 color，返回（连子数, 开放端数）。"""
    total = 1
    open_ends = 2
    for sign in (1, -1):
        rr, cc = r + dr * sign, c + dc * sign
        while board.in_bounds(rr, cc) and board.get(rr, cc) == color:
            total += 1
            rr += dr * sign
            cc += dc * sign
        if not board.in_bounds(rr, cc) or board.get(rr, cc) != EMPTY:
            open_ends -= 1
    return total, open_ends


def _shape_score(total: int, open_ends: int) -> int:
    if total >= 5:
        return FIVE
    if total == 4:
        return {2: OPEN_FOUR, 1: FOUR}.get(open_ends, 0)
    if total == 3:
        return {2: OPEN_THREE, 1: THREE}.get(open_ends, 0)
    if total == 2:
        return {2: OPEN_TWO, 1: TWO}.get(open_ends, 0)
    if total == 1:
        return {2: ONE, 1: ONE}.get(open_ends, 0)
    return 0


def point_score(board: Board, r: int, c: int, color: int) -> int:
    """在空点 (r, c) 落 color 的形状价值。不改变棋盘。"""
    if not board.in_bounds(r, c) or board.get(r, c) != EMPTY:
        return 0
    total = 0
    for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
        total += _shape_score(*_shape(board, r, c, dr, dc, color))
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
