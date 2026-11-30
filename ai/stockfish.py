"""Optional Stockfish UCI integration with automatic fallback to Minimax AI."""

from __future__ import annotations

import os
import shutil
import subprocess
from typing import Optional

from chess_engine import Game, Move, uci_to_move

from .search import Difficulty, choose_best_move


class StockfishEngine:
    """Wrapper around a local Stockfish binary using the UCI protocol."""

    def __init__(self, binary_path: Optional[str] = None) -> None:
        self.binary_path = binary_path or os.getenv("STOCKFISH_PATH") or shutil.which("stockfish")

    def is_available(self) -> bool:
        """Return True if a Stockfish executable is configured and present."""
        return bool(self.binary_path and shutil.which(self.binary_path))

    def get_best_move_uci(self, fen: str, movetime_ms: int = 300, skill_level: int = 10) -> Optional[str]:
        """Query Stockfish for the best UCI move from `fen`."""
        if not self.is_available() or not self.binary_path:
            return None

        commands = (
            "uci\n"
            f"setoption name Skill Level value {max(0, min(20, skill_level))}\n"
            "isready\n"
            f"position fen {fen}\n"
            f"go movetime {max(50, movetime_ms)}\n"
        )
        proc = subprocess.Popen(
            [self.binary_path],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            stdout, _ = proc.communicate(commands + "quit\n", timeout=max(5.0, movetime_ms / 1000.0 + 3.0))
        except subprocess.TimeoutExpired:
            proc.kill()
            return None

        for line in stdout.splitlines():
            if line.startswith("bestmove "):
                parts = line.split()
                if len(parts) >= 2 and parts[1] != "(none)":
                    return parts[1]
        return None

    def choose_move(
        self,
        game: Game,
        difficulty: Difficulty = Difficulty.MEDIUM,
        movetime_ms: int = 300,
    ) -> Optional[Move]:
        """Use Stockfish if available, otherwise fall back to built-in alpha-beta search."""
        if game.is_game_over:
            return None

        skill_map = {
            Difficulty.EASY: 2,
            Difficulty.MEDIUM: 8,
            Difficulty.HARD: 14,
            Difficulty.EXPERT: 20,
        }
        if self.is_available():
            uci = self.get_best_move_uci(
                game.to_fen(),
                movetime_ms=movetime_ms,
                skill_level=skill_map[difficulty],
            )
            if uci is not None:
                try:
                    return uci_to_move(game.board, uci, game.current_turn)
                except ValueError:
                    pass

        return choose_best_move(game, difficulty=difficulty)
