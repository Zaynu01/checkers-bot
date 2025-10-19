
"""
PlayingTheGame (GUI Auto-Config Version)
---------------------------------------
Orchestrates the full GUI Checkers experience — including a startup
configuration dialog to select Search Strategy (S), Time Limit (T),
and Ply Depth (P) via Tkinter widgets.
"""
from __future__ import annotations
import time
import threading
from typing import List, Dict, Optional, Tuple
import tkinter as tk
from tkinter import messagebox, ttk

from game_board import GameBoard
from search_tool_box import SearchToolBox

Coord = Tuple[int,int]

class PlayingTheGame:
    def __init__(self):
        self.GameBoard = GameBoard()
        self.SearchAgent = SearchToolBox()
        self.CumulativeAnalytics = {"W": self._blank_stats(), "B": self._blank_stats()}
        self.MoveHistory: List[str] = []

        # GUI fields
        self.Root: Optional[tk.Tk] = None
        self.Canvas: Optional[tk.Canvas] = None
        self.StatusVar: Optional[tk.StringVar] = None
        self.SquareSize = 80
        self.SelectedSquare: Optional[Coord] = None
        self.PossibleTargets: List[Coord] = []
        self.GuiRunning = False
        self.GuiBotThinking = False

    def _blank_stats(self) -> Dict[str,int]:
        return {
            "Moves": 0,
            "NodesExpanded": 0,
            "NodesPruned": 0,
            "MaxFringeObserved": 0,
            "MoveOrderingComparisons": 0,
            "MoveOrderingSwaps": 0,
            "TotalTimeMs": 0,
            "MaxDepthObserved": 0
        }

    # ======================= GUI MODE =======================
    def StartGuiGame(self):
        self._show_configuration_popup()
        self.Root = tk.Tk()
        self.Root.title("Checkers — Human (White) vs Bot (Black)")
        self.StatusVar = tk.StringVar(value="Your turn: select a white piece")
        status = tk.Label(self.Root, textvariable=self.StatusVar, anchor='w')
        status.pack(fill='x')

        self.Canvas = tk.Canvas(self.Root, width=self.SquareSize*8, height=self.SquareSize*8)
        self.Canvas.pack()
        self.Canvas.bind("<Button-1>", self._on_canvas_click)

        control_frame = tk.Frame(self.Root)
        control_frame.pack(fill='x', pady=6)
        tk.Button(control_frame, text="Restart", command=self._restart_gui_game).pack(side='left')
        tk.Button(control_frame, text="Quit", command=self.Root.destroy).pack(side='right')

        self.GuiRunning = True
        self._redraw_board()
        self.Root.mainloop()
        self.GuiRunning = False

    def _show_configuration_popup(self):
        popup = tk.Tk()
        popup.title("Configure Checkers Bot")
        popup.geometry("300x250")
        popup.resizable(False, False)

        tk.Label(popup, text="Search Strategy (S):", font=('Arial', 11, 'bold')).pack(pady=(10, 0))
        strategy_var = tk.StringVar(value="Alpha-Beta + Ordering")
        strategy_box = ttk.Combobox(popup, textvariable=strategy_var, state="readonly",
                                    values=["Minimax", "Alpha-Beta", "Alpha-Beta + Ordering"])
        strategy_box.pack(pady=5)

        tk.Label(popup, text="Time Limit (T) in seconds:", font=('Arial', 11, 'bold')).pack(pady=(10, 0))
        time_var = tk.StringVar(value="2")
        time_box = ttk.Combobox(popup, textvariable=time_var, state="readonly", values=["1","2","3"])
        time_box.pack(pady=5)

        tk.Label(popup, text="Ply Depth (P):", font=('Arial', 11, 'bold')).pack(pady=(10, 0))
        ply_var = tk.StringVar(value="6")
        ply_box = ttk.Combobox(popup, textvariable=ply_var, state="readonly", values=[str(i) for i in range(5,10)])
        ply_box.pack(pady=5)

        def confirm():
            mapping = {
                "Minimax": "minimax",
                "Alpha-Beta": "alphabeta",
                "Alpha-Beta + Ordering": "alphabeta_ordered"
            }
            self.SearchAgent.SearchStrategy = mapping[strategy_var.get()]
            self.SearchAgent.TimeLimitSeconds = int(time_var.get())
            self.SearchAgent.MaxPlies = int(ply_var.get())
            popup.destroy()

        tk.Button(popup, text="Start Game", command=confirm, bg="#4CAF50", fg="white", font=('Arial', 11, 'bold')).pack(pady=15)
        popup.mainloop()

    def _restart_gui_game(self):
        self.GameBoard = GameBoard()
        self.SelectedSquare = None
        self.PossibleTargets = []
        self.StatusVar.set("Game reset. Your turn: select a white piece")
        self._redraw_board()

    def _on_canvas_click(self, event):
        if self.GuiBotThinking:
            return
        r = event.y // self.SquareSize
        c = event.x // self.SquareSize
        if not (0 <= r < 8 and 0 <= c < 8): return

        if self.SelectedSquare is None:
            all_lines = self.GameBoard.GetAllLegalMoveLines('W')
            starts = {(ln[0][0]) for ln in all_lines}
            if (r,c) in starts:
                self.SelectedSquare = (r,c)
                self.PossibleTargets = [ln[-1][1] for ln in all_lines if ln[0][0]==(r,c)]
                self.StatusVar.set("Select a destination square")
                self._redraw_board()
        else:
            fromX, fromY = self.SelectedSquare
            toX, toY = r, c
            line = self.GameBoard.IsHumanMoveLegal(fromX, fromY, toX, toY)
            if line is None:
                self.StatusVar.set("Illegal move. Select a white piece.")
                self.SelectedSquare = None
                self.PossibleTargets = []
                self._redraw_board()
                return
            self.GameBoard.ApplyMoveLine(line)
            self._record_move('W', line)
            self.SelectedSquare = None
            self.PossibleTargets = []
            self._redraw_board()
            self.Root.update_idletasks()
            if not self.GameBoard.GetAllLegalMoveLines('B'):
                messagebox.showinfo("Result", "Bot has no legal moves. You win!")
                return
            self.GuiBotThinking = True
            self.StatusVar.set("Bot thinking...")
            threading.Thread(target=self._gui_bot_turn, daemon=True).start()

    def _gui_bot_turn(self):
        start = time.time()
        move, analytics = self.SearchAgent.ChooseMove(self.GameBoard, 'B')
        elapsed_ms = int((time.time() - start) * 1000)
        if move is None:
            self.StatusVar.set("Bot resigns. You win!")
            self.GuiBotThinking = False
            return
        self.GameBoard.ApplyMoveLine(move)
        self._record_move('B', move)
        self._report_move('B', analytics, elapsed_ms, gui=True)
        self._redraw_board()
        self.GuiBotThinking = False
        if not self.GameBoard.GetAllLegalMoveLines('W'):
            self.StatusVar.set("No legal moves for you. Bot wins!")
            messagebox.showinfo("Result", "You have no legal moves. Bot wins!")
        else:
            self.StatusVar.set("Your turn: select a white piece")

    def _redraw_board(self):
        if not self.Canvas: return
        sz = self.SquareSize
        self.Canvas.delete("all")
        for r in range(8):
            for c in range(8):
                x0, y0 = c*sz, r*sz
                x1, y1 = x0+sz, y0+sz
                dark = (r+c)%2==1
                fill = "#444" if dark else "#EEE"
                self.Canvas.create_rectangle(x0,y0,x1,y1, fill=fill, outline="")
        if self.SelectedSquare:
            r,c = self.SelectedSquare
            x0,y0 = c*sz, r*sz
            self.Canvas.create_rectangle(x0,y0,x0+sz,y0+sz, outline="#3A7", width=4)
            for (tr,tc) in self.PossibleTargets:
                cx, cy = tc*sz+sz//2, tr*sz+sz//2
                self.Canvas.create_oval(cx-10, cy-10, cx+10, cy+10, outline="#3A7", width=3)
        for r in range(8):
            for c in range(8):
                p = self.GameBoard.BoardState[r][c]
                if p is None: continue
                x, y = c*sz+sz//2, r*sz+sz//2
                rad = int(sz*0.38)
                color = "#222" if p.lower()=='b' else "#DDD"
                outline = "#000" if p.lower()=='b' else "#555"
                self.Canvas.create_oval(x-rad,y-rad,x+rad,y+rad, fill=color, outline=outline, width=3)
                if p.isupper():
                    self.Canvas.create_text(x, y, text="K", font=("TkDefaultFont", int(sz*0.35), "bold"))

    def _record_move(self, who: str, move_line):
        self.CumulativeAnalytics[who]["Moves"] += 1

    def _report_move(self, who: str, analytics, elapsed_ms: int, gui: bool=False):
        stats = self.CumulativeAnalytics[who]
        stats["NodesExpanded"] += analytics["NodesExpanded"]
        stats["NodesPruned"] += analytics["NodesPruned"]
        stats["MoveOrderingComparisons"] += analytics["MoveOrderingComparisons"]
        stats["MoveOrderingSwaps"] += analytics["MoveOrderingSwaps"]
        stats["TotalTimeMs"] += elapsed_ms
        stats["MaxFringeObserved"] = max(stats["MaxFringeObserved"], analytics["MaxFringeSize"])
        stats["MaxDepthObserved"] = max(stats["MaxDepthObserved"], analytics["MaxDepthReached"])
        if not gui:
            print(f"Bot move analytics — Strategy: {analytics['SearchStrategy']}, DepthReached: {analytics['MaxDepthReached']}, Time: {elapsed_ms} ms")
            print(f"Nodes expanded: {analytics['NodesExpanded']}, pruned: {analytics['NodesPruned']}, fringe≤: {analytics['MaxFringeSize']}")

    def _report_cumulative(self):
        print("\n================== Game Analytics (Cumulative) ==================")
        for who, stats in self.CumulativeAnalytics.items():
            label = "Human (White)" if who == 'W' else "Bot (Black)"
            print(f"\n{label}:")
            print(f"  Moves: {stats['Moves']}")
            print(f"  TotalNodesExpanded: {stats['NodesExpanded']}, TotalPruned: {stats['NodesPruned']}")
            print(f"  MaxFringeObserved: {stats['MaxFringeObserved']}, MaxDepthObserved: {stats['MaxDepthObserved']}")
            print(f"  MoveOrderingComparisons: {stats['MoveOrderingComparisons']} | Swaps(est): {stats['MoveOrderingSwaps']}")
            print(f"  TotalTime: {stats['TotalTimeMs']} ms")
