from board import HexBoard
from Jean_Manuel_Martinez_Pardo.solution import SmartPlayer

player = SmartPlayer(1)
board = HexBoard(11)

print("Empty board candidates:")
candids = player.get_candidate_moves_from_paths(board, [], [])
print(candids[:5])
