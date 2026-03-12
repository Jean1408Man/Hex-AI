from player import Player
from board import HexBoard

class SmartPlayer(Player):
    """
    Jugador inteligente para el juego HEX.
    """
    def __init__(self, color):
        super().__init__(color)

    def play(self, board):
        """
        Calcula el próximo movimiento en el tablero Hex.
        
        Args:
            board (HexBoard): El estado actual del tablero.
            
        Returns:
            tuple: (fila, columna) del movimiento elegido.
        """
        # TODO: Implementar lógica de búsqueda (Minimax con Podas Alfa-Beta, 
        # Heurísticas Diijkstra, etc.)
        # Por ahora, un placeholder que devuelve la primera casilla libre:
        for r in range(board.size):
            for c in range(board.size):
                if board.is_empty(r, c):
                    return (r, c)
        return None
