
"""
SearchToolBox
--------------
Implements Minimax, Alpha-Beta Pruning, and Alpha-Beta with Move Ordering
for the Checkers bot. Tracks analytics: nodes expanded, prunes, max fringe
size, and ordering benefit. Also supports time-limited, depth-limited
search via iterative deepening up to a user-specified ply depth.
"""
from __future__ import annotations
from dataclasses import dataclass
import time
from typing import List, Tuple, Optional, Callable

Move = Tuple[Tuple[int, int], Tuple[int, int], Tuple[int, int]] | Tuple[Tuple[int,int], Tuple[int,int]]
# A move is either ((fromX, fromY), (toX, toY)) for simple/non-capture,
# or ((fromX, fromY), (toX, toY), (capturedX, capturedY)) for a single jump.
# Multi-jumps are represented as a sequence of single-jump moves chained by GameBoard.ExpandMultiJump.


class SearchToolBox:
    """
    Provides search strategies and evaluation for the bot.
    Public knobs:
      - SearchStrategy: 'minimax' | 'alphabeta' | 'alphabeta_ordered'
      - TimeLimitSeconds: int in [1..3]
      - MaxPlies: int in [5..9]
    Public analytics (reset per call to ChooseMove):
      - NumberNodesExpanded
      - NumberNodesPruned
      - MaxFringeSize
      - NumberMoveOrderingComparisons
      - NumberMoveOrderingSwaps
      - MaxDepthReached
    """
    def __init__(self, evaluation_fn: Optional[Callable] = None):
        self.EvaluationFunction = evaluation_fn
        # Configurable knobs (defaults are safe and will be set by PlayingTheGame)
        self.SearchStrategy = 'alphabeta_ordered'
        self.TimeLimitSeconds = 2
        self.MaxPlies = 7

        # Analytics (per move)
        self.NumberNodesExpanded = 0
        self.NumberNodesPruned = 0
        self.MaxFringeSize = 0
        self.NumberMoveOrderingComparisons = 0
        self.NumberMoveOrderingSwaps = 0
        self.MaxDepthReached = 0

        # Internal time bookkeeping
        self._deadline = 0.0
        self._time_exhausted = False

    # --------------------------- Public API ---------------------------
    def ChooseMove(self, board, player_symbol: str):
        """
        Top-level entry for the bot. Performs iterative deepening with the
        selected strategy until either time runs out or the MaxPlies limit
        is reached. Returns (best_move, analytics_dict).
        """
        self._reset_analytics()
        self._deadline = time.time() + float(self.TimeLimitSeconds)
        self._time_exhausted = False

        best_move = None
        best_score = None

        # Iterative deepening from 1..MaxPlies
        for depth in range(1, int(self.MaxPlies) + 1):
            self.MaxDepthReached = max(self.MaxDepthReached, depth)
            try:
                if self.SearchStrategy == 'minimax':
                    score, move = self._minimax(board, depth, True, player_symbol, 0)
                elif self.SearchStrategy == 'alphabeta':
                    score, move = self._alphabeta(board, depth, float('-inf'), float('inf'), True, player_symbol, 0, order_moves=False)
                else:
                    score, move = self._alphabeta(board, depth, float('-inf'), float('inf'), True, player_symbol, 0, order_moves=True)
            except TimeoutError:
                self._time_exhausted = True

            if self._time_exhausted:
                break
            if move is not None:
                best_move, best_score = move, score

        analytics = {
            "NodesExpanded": self.NumberNodesExpanded,
            "NodesPruned": self.NumberNodesPruned,
            "MaxFringeSize": self.MaxFringeSize,
            "MoveOrderingComparisons": self.NumberMoveOrderingComparisons,
            "MoveOrderingSwaps": self.NumberMoveOrderingSwaps,
            "MaxDepthReached": self.MaxDepthReached,
            "SearchStrategy": self.SearchStrategy,
            "TimeLimitSeconds": self.TimeLimitSeconds,
            "MaxPlies": self.MaxPlies,
            "TimeExhausted": self._time_exhausted,
            "BestScore": best_score,
        }
        return best_move, analytics

    # --------------------------- Core Search ---------------------------
    def _minimax(self, board, depth: int, maximizing: bool, player: str, current_depth: int):
        self._check_time()
        self.NumberNodesExpanded += 1
        self._update_fringe(current_depth)

        opponent = 'B' if player == 'W' else 'W'
        legal_lines = board.GetAllLegalMoveLines(player)  # list of lines (each line is list of primitive moves)

        if depth == 0 or not legal_lines:
            return self._evaluate(board), None

        best = (float('-inf'), None) if maximizing else (float('inf'), None)
        for line in legal_lines:
            new_board = board.Clone()
            new_board.ApplyMoveLine(line)
            score, _ = self._minimax(new_board, depth - 1, not maximizing, opponent, current_depth + 1)
            if maximizing:
                if score > best[0]:
                    best = (score, line)
            else:
                if score < best[0]:
                    best = (score, line)
        return best

    def _alphabeta(self, board, depth: int, alpha: float, beta: float, maximizing: bool, player: str, current_depth: int, order_moves: bool):
        self._check_time()
        self.NumberNodesExpanded += 1
        self._update_fringe(current_depth)

        opponent = 'B' if player == 'W' else 'W'
        legal_lines = board.GetAllLegalMoveLines(player)

        if depth == 0 or not legal_lines:
            return self._evaluate(board), None

        if order_moves and len(legal_lines) > 1:
            # Order by static evaluation after one ply (most promising first for max, worst first for min)
            scored = []
            for line in legal_lines:
                nb = board.Clone()
                nb.ApplyMoveLine(line)
                scored.append((self._evaluate(nb), line))
            self.NumberMoveOrderingComparisons += len(scored)
            scored.sort(key=lambda x: x[0], reverse=maximizing)
            # count swaps qualitatively as list size - already_sorted_lis
            # (simple estimate: number of out-of-place items)
            out_of_place = sum(1 for i, (_, ln) in enumerate(scored) if legal_lines[i] != ln)
            self.NumberMoveOrderingSwaps += out_of_place
            legal_lines = [ln for _, ln in scored]

        best_move = None
        if maximizing:
            value = float('-inf')
            for line in legal_lines:
                nb = board.Clone()
                nb.ApplyMoveLine(line)
                score, _ = self._alphabeta(nb, depth - 1, alpha, beta, False, opponent, current_depth + 1, order_moves)
                if score > value:
                    value, best_move = score, line
                alpha = max(alpha, value)
                if beta <= alpha:
                    self.NumberNodesPruned += 1
                    break
            return value, best_move
        else:
            value = float('inf')
            for line in legal_lines:
                nb = board.Clone()
                nb.ApplyMoveLine(line)
                score, _ = self._alphabeta(nb, depth - 1, alpha, beta, True, opponent, current_depth + 1, order_moves)
                if score < value:
                    value, best_move = score, line
                beta = min(beta, value)
                if beta <= alpha:
                    self.NumberNodesPruned += 1
                    break
            return value, best_move

    # --------------------------- Heuristic ---------------------------
    def _evaluate(self, board) -> float:
        if self.EvaluationFunction:
            return self.EvaluationFunction(board)
        # Default heuristic:
        # - Material: man=3, king=5
        # - Mobility: 0.1 * (my moves - their moves)
        # - Advancement for white men: row index (closer to promotion), for black men: mirrored
        white_men, white_kings, black_men, black_kings = 0,0,0,0
        white_adv, black_adv = 0,0
        for r in range(8):
            for c in range(8):
                p = board.BoardState[r][c]
                if p == 'w': white_men += 1; white_adv += (7 - r)
                elif p == 'W': white_kings += 1
                elif p == 'b': black_men += 1; black_adv += r
                elif p == 'B': black_kings += 1
        material = 3*(white_men - black_men) + 5*(white_kings - black_kings)
        mobility = 0.1*(len(board.GetAllLegalMoveLines('W')) - len(board.GetAllLegalMoveLines('B')))
        advancement = 0.03*(white_adv - black_adv)
        return material + mobility + advancement

    # --------------------------- Helpers ---------------------------
    def _check_time(self):
        if time.time() > self._deadline:
            raise TimeoutError("Search time exhausted")

    def _update_fringe(self, current_depth: int):
        # Using depth as a proxy to estimate fringe; track max
        self.MaxFringeSize = max(self.MaxFringeSize, current_depth)

    def _reset_analytics(self):
        self.NumberNodesExpanded = 0
        self.NumberNodesPruned = 0
        self.MaxFringeSize = 0
        self.NumberMoveOrderingComparisons = 0
        self.NumberMoveOrderingSwaps = 0
        self.MaxDepthReached = 0
