from board import HexBoard
from Jean_Manuel_Martinez_Pardo.solution import SmartPlayer


def main():
    board = HexBoard(5)
    player = SmartPlayer(1)

    move = player.play(board)
    print("Movimiento:", move)

    assert isinstance(move, tuple)
    assert len(move) == 2

    r, c = move
    assert 0 <= r < board.size
    assert 0 <= c < board.size
    assert board.board[r][c] == 0

    print("Prueba básica OK")


if __name__ == "__main__":
    main()