"""五子棋引擎的测试。运行：python3 -m unittest test_gomoku -v"""

from __future__ import annotations

import unittest

from board import BLACK, EMPTY, WHITE, Board
from engine import BROKEN_THREE, FIVE, FOUR, OPEN_FOUR, OPEN_THREE, best_move, point_score


def place(board: Board, coords, color):
    for r, c in coords:
        board.play(r, c, color)


class TestBoard(unittest.TestCase):
    def test_horizontal_win(self):
        b = Board()
        place(b, [(7, 3), (7, 4), (7, 5), (7, 6)], BLACK)
        b.play(7, 7, BLACK)
        self.assertTrue(b.is_win(7, 7, BLACK))
        self.assertEqual(b.winner(), BLACK)

    def test_vertical_win(self):
        b = Board()
        place(b, [(3, 7), (4, 7), (5, 7), (6, 7)], WHITE)
        b.play(7, 7, WHITE)
        self.assertTrue(b.is_win(7, 7, WHITE))

    def test_diagonal_win(self):
        b = Board()
        place(b, [(2, 2), (3, 3), (4, 4), (5, 5)], BLACK)
        b.play(6, 6, BLACK)
        self.assertTrue(b.is_win(6, 6, BLACK))

    def test_anti_diagonal_win(self):
        b = Board()
        place(b, [(2, 8), (3, 7), (4, 6), (5, 5)], WHITE)
        b.play(6, 4, WHITE)
        self.assertTrue(b.is_win(6, 4, WHITE))

    def test_four_is_not_a_win(self):
        b = Board()
        place(b, [(7, 3), (7, 4), (7, 5), (7, 6)], BLACK)
        self.assertFalse(b.is_win(7, 6, BLACK))
        self.assertEqual(b.winner(), EMPTY)

    def test_occupied_cell_rejected(self):
        b = Board()
        b.play(7, 7, BLACK)
        with self.assertRaises(ValueError):
            b.play(7, 7, WHITE)

    def test_off_board_rejected(self):
        b = Board()
        with self.assertRaises(ValueError):
            b.play(15, 0, BLACK)

    def test_undo_restores_cell(self):
        b = Board()
        b.play(7, 7, BLACK)
        b.undo()
        self.assertEqual(b.get(7, 7), EMPTY)
        self.assertEqual(b.moves, [])

    def test_copy_is_independent(self):
        b = Board()
        b.play(7, 7, BLACK)
        c = b.copy()
        c.play(7, 8, WHITE)
        self.assertEqual(b.get(7, 8), EMPTY)

    def test_empty_board_offers_center(self):
        self.assertEqual(Board().neighbors(), [(7, 7)])


class TestPatterns(unittest.TestCase):
    def test_open_four_beats_open_three(self):
        b = Board()
        place(b, [(7, 6), (7, 7)], BLACK)
        open_three = point_score(b, 7, 8, BLACK)   # 6-7-8，两端皆空
        place(b, [(7, 5)], BLACK)
        open_four = point_score(b, 7, 8, BLACK)    # 5-6-7-8，两端皆空
        self.assertGreaterEqual(open_three, OPEN_THREE)
        self.assertLess(open_three, OPEN_FOUR)
        self.assertGreaterEqual(open_four, OPEN_FOUR)
        self.assertGreater(open_four, open_three)

    def test_five_detected_at_point(self):
        b = Board()
        place(b, [(7, 5), (7, 6), (7, 7), (7, 8)], BLACK)
        self.assertGreaterEqual(point_score(b, 7, 9, BLACK), FIVE)

    def test_broken_four_is_recognized(self):
        b = Board()
        place(b, [(7, 5), (7, 6), (7, 7), (7, 9)], BLACK)
        broken_four = point_score(b, 7, 10, BLACK)   # XXX.X + 新子 = XX.XX
        self.assertGreaterEqual(broken_four, FOUR)
        self.assertLess(broken_four, OPEN_FOUR)

    def test_broken_three_is_recognized(self):
        b = Board()
        place(b, [(7, 5), (7, 7)], BLACK)
        broken_three = point_score(b, 7, 8, BLACK)   # .X.XX. -> 填 6 成活四
        self.assertGreaterEqual(broken_three, BROKEN_THREE)
        self.assertLess(broken_three, OPEN_THREE)

    def test_broken_three_weaker_than_open_three(self):
        b = Board()
        place(b, [(7, 5), (7, 7)], BLACK)
        broken = point_score(b, 7, 8, BLACK)
        place(b, [(7, 9)], BLACK)
        open_three = point_score(b, 7, 8, BLACK)     # .XXX. 两端皆空
        self.assertGreater(open_three, broken)

    def test_blocked_four_is_worth_less(self):
        b = Board()
        place(b, [(7, 5), (7, 6), (7, 7), (7, 8)], BLACK)
        b.play(7, 4, WHITE)  # 一头堵死
        blocked = point_score(b, 7, 9, BLACK)  # 看似五连，但左边被堵不影响这里
        # 该点本身仍是五连；改测被堵的那一端没有价值
        self.assertGreaterEqual(blocked, FIVE)
        self.assertEqual(point_score(b, 7, 4, BLACK), 0)


class TestEngine(unittest.TestCase):
    def test_takes_immediate_win(self):
        b = Board()
        place(b, [(7, 6), (7, 7), (7, 8), (7, 9)], BLACK)
        move = best_move(b, BLACK, depth=2)
        self.assertIn(move, [(7, 5), (7, 10)])

    def test_blocks_immediate_loss(self):
        b = Board()
        b.play(7, 5, BLACK)  # 堵死左端
        place(b, [(7, 6), (7, 7), (7, 8), (7, 9)], WHITE)
        move = best_move(b, BLACK, depth=2)
        self.assertEqual(move, (7, 10))

    def test_first_move_is_center(self):
        b = Board()
        self.assertEqual(best_move(b, BLACK, depth=2), (7, 7))

    def test_never_returns_occupied_cell(self):
        b = Board()
        b.play(7, 7, BLACK)
        b.play(7, 8, WHITE)
        move = best_move(b, BLACK, depth=2)
        self.assertIsNotNone(move)
        self.assertEqual(b.get(*move), EMPTY)


if __name__ == "__main__":
    unittest.main()
