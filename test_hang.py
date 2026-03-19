from board import HexBoard
from Jean_Manuel_Martinez_Pardo.solution import SmartPlayer

player = SmartPlayer(1)
board = HexBoard(11)
print("Computing path...")
_, my_path = player.shortest_path_info(board, 1)
print('my_path:', len(my_path))
