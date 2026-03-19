import time
from board import HexBoard
from Jean_Manuel_Martinez_Pardo.solution import SmartPlayer


def main():
    board = HexBoard(7)

    # Posición intermedia para que haya trabajo real
    preset = [
        (3, 3, 1), (2, 3, 2),
        (3, 2, 1), (4, 3, 2),
        (2, 2, 1), (4, 2, 2),
        (3, 4, 1), (2, 4, 2),
    ]

    for r, c, p in preset:
        board.place_piece(r, c, p)

    player = SmartPlayer(1)

    start = time.time()
    move = player.play(board)
    elapsed = time.time() - start

    print("Movimiento:", move)
    print(f"Tiempo de play(): {elapsed:.4f} s")

    if elapsed > 5.0:
        print("FALLA: supera los 5 segundos")
    else:
        print("OK: está por debajo de 5 segundos")


if __name__ == "__main__":
    main()