
"""
GameBoard
---------
Represents the 8x8 Checkers board, enforces rules (dark-square moves,
mandatory captures, multi-jumps, promotion to kings, forward-only men,
kings moving backward/forward), and exposes helper methods used by
the search (successor/transition model).
"""
from __future__ import annotations
from typing import List, Tuple, Optional

PrimitiveMove = Tuple[Tuple[int,int], Tuple[int,int]] | Tuple[Tuple[int,int], Tuple[int,int], Tuple[int,int]]
MoveLine = List[PrimitiveMove]  # e.g., chain of jumps or a single step

DARK_SQUARE = lambda r,c: (r + c) % 2 == 1

class GameBoard:
    def __init__(self):
        self.BoardState = self.CreateInitialBoard()

    # ---------- Construction/Display ----------
    def CreateInitialBoard(self):
        board = [[None for _ in range(8)] for _ in range(8)]
        # Black ('b') at top 3 rows, White ('w') at bottom 3 rows
        for r in range(3):
            for c in range(8):
                if (r + c) % 2 == 1:
                    board[r][c] = 'b'
        for r in range(5, 8):
            for c in range(8):
                if (r + c) % 2 == 1:
                    board[r][c] = 'w'
        return board

    def Clone(self) -> "GameBoard":
        nb = GameBoard()
        nb.BoardState = [row[:] for row in self.BoardState]
        return nb

    def DisplayBoard(self):
        print("\n   " + " ".join(str(c) for c in range(8)))
        for r in range(8):
            row = self.BoardState[r]
            print(f"{r} ", end=" ")
            for c in range(8):
                v = row[c]
                if v is None:
                    ch = '.' if DARK_SQUARE(r,c) else ' '
                else:
                    ch = v
                print(ch, end=" ")
            print()

    # ---------- Rules / Move Generation ----------
    def IsInside(self, r: int, c: int) -> bool:
        return 0 <= r < 8 and 0 <= c < 8

    def IsFriendly(self, symbol: str, player: str) -> bool:
        return (symbol is not None) and (symbol.lower() == player.lower())

    def GetAllLegalMoveLines(self, player: str) -> List[MoveLine]:
        """
        Returns a list of legal move lines for the given player.
        Each move line is a list of primitive moves. If captures are
        available, ONLY capture lines are returned (mandatory capture rule).
        Multi-jumps are expanded into full lines.
        """
        player = player.upper()  # 'W' or 'B'
        capture_lines: List[MoveLine] = []
        quiet_moves: List[MoveLine] = []

        for r in range(8):
            for c in range(8):
                piece = self.BoardState[r][c]
                if piece is None: 
                    continue
                if (player == 'W' and piece.lower() == 'w') or (player == 'B' and piece.lower() == 'b'):
                    is_king = (piece.isupper())
                    # capture expansions
                    jumps = self._expand_captures_from_square(r, c, is_king, player)
                    capture_lines.extend(jumps)
                    if not jumps:
                        # quiet moves only if no jumps anywhere
                        quiets = self._expand_quiet_from_square(r, c, is_king, player)
                        quiet_moves.extend(quiets)

        if capture_lines:
            return capture_lines
        return quiet_moves

    def _expand_quiet_from_square(self, r:int, c:int, is_king: bool, player: str) -> List[MoveLine]:
        moves: List[MoveLine] = []
        dirs = [(-1,-1), (-1,1)] if (player=='W' and not is_king) else ([ (1,-1),(1,1) ] if (player=='B' and not is_king) else [(-1,-1),(-1,1),(1,-1),(1,1)])
        for dr, dc in dirs:
            nr, nc = r+dr, c+dc
            if self.IsInside(nr,nc) and self.BoardState[nr][nc] is None:
                moves.append([((r,c),(nr,nc))])
        return moves

    def _expand_captures_from_square(self, r:int, c:int, is_king: bool, player: str) -> List[MoveLine]:
        """
        Depth-first expansion of all capture sequences starting from (r,c).
        """
        lines: List[MoveLine] = []
        start_piece = self.BoardState[r][c]
        dirs = [(-1,-1), (-1,1)] if (player=='W' and not is_king) else ([ (1,-1),(1,1) ] if (player=='B' and not is_king) else [(-1,-1),(-1,1),(1,-1),(1,1)])
        found_jump = False
        for dr, dc in dirs:
            mr, mc = r+dr, c+dc
            jr, jc = r+2*dr, c+2*dc
            if self.IsInside(jr,jc) and self.IsInside(mr,mc):
                mid = self.BoardState[mr][mc]
                dst = self.BoardState[jr][jc]
                if mid is not None and dst is None and (mid.lower() != start_piece.lower()):
                    found_jump = True
                    # simulate
                    saved_mid = self.BoardState[mr][mc]
                    self.BoardState[mr][mc] = None
                    self.BoardState[jr][jc] = start_piece
                    self.BoardState[r][c] = None
                    promoted = False
                    # promotion check for men
                    if (start_piece == 'w' and jr == 0):
                        self.BoardState[jr][jc] = 'W'; promoted = True
                    elif (start_piece == 'b' and jr == 7):
                        self.BoardState[jr][jc] = 'B'; promoted = True
                    new_is_king = self.BoardState[jr][jc].isupper()
                    tails = self._expand_captures_from_square(jr,jc,new_is_king,player) if not promoted else []  # stop chain if promoted to king immediately
                    # revert
                    self.BoardState[r][c] = start_piece
                    self.BoardState[mr][mc] = saved_mid
                    self.BoardState[jr][jc] = None
                    if tails:
                        for tail in tails:
                            lines.append([((r,c),(jr,jc),(mr,mc))] + tail)
                    else:
                        lines.append([((r,c),(jr,jc),(mr,mc))])
        return lines

    # ---------- Apply/Validate ----------
    def ApplyMoveLine(self, line: MoveLine):
        """
        Applies a whole move line (either a single quiet step or a chain of jumps).
        Handles capture removal and promotions.
        """
        if not line:
            return
        sr, sc = line[0][0]
        piece = self.BoardState[sr][sc]
        self.BoardState[sr][sc] = None
        cr, cc = sr, sc
        for step in line:
            (_, _), (tr, tc), *rest = step
            if len(step) == 3:
                # capture
                mr, mc = step[2]
                self.BoardState[mr][mc] = None
            cr, cc = tr, tc
        # place piece and handle promotion
        final_r, final_c = cr, cc
        # promote if reaching back rank
        if piece == 'w' and final_r == 0:
            piece = 'W'
        elif piece == 'b' and final_r == 7:
            piece = 'B'
        self.BoardState[final_r][final_c] = piece

    def IsHumanMoveLegal(self, fromX:int, fromY:int, toX:int, toY:int) -> Optional[MoveLine]:
        """
        Takes user-provided endpoints and checks whether a legal move exists
        matching those endpoints (resolving mandatory capture and multi-jumps).
        If legal, returns the concrete move line to execute. Else, returns None.
        """
        all_lines = self.GetAllLegalMoveLines('W')  # Human is White
        for line in all_lines:
            src = line[0][0]; last_to = line[-1][1]
            if src == (fromX,fromY) and last_to == (toX,toY):
                return line
        return None
