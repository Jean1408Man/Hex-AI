from player import Player
from board import HexBoard
import heapq
import time


class SmartPlayer(Player):
    def __init__(self, player_id: int):
        super().__init__(player_id)
        self.transposition = {}

    def opponent(self, player_id):
        return 2 if player_id == 1 else 1

    def board_key(self, board):
        return tuple(tuple(row) for row in board.board)

    def get_neighbors(self, row, col, size):
        if row % 2 == 0:
            directions = [(-1, -1), (-1, 0), (0, -1), (0, 1), (1, -1), (1, 0)]
        else:
            directions = [(-1, 0), (-1, 1), (0, -1), (0, 1), (1, 0), (1, 1)]

        neighbors = []
        for dr, dc in directions:
            nr, nc = row + dr, col + dc
            if 0 <= nr < size and 0 <= nc < size:
                neighbors.append((nr, nc))
        return neighbors

    def legal_moves(self, board):
        moves = []
        size = board.size
        for r in range(size):
            for c in range(size):
                if board.board[r][c] == 0:
                    moves.append((r, c))
        return moves

    def stone_count(self, board):
        total = 0
        size = board.size
        for r in range(size):
            for c in range(size):
                if board.board[r][c] != 0:
                    total += 1
        return total

    def opening_move(self, board):
        size = board.size
        center = (size // 2, size // 2)
        total = self.stone_count(board)

        if total == 0 and board.board[center[0]][center[1]] == 0:
            return center

        if total <= 2:
            options = []
            for nr, nc in self.get_neighbors(center[0], center[1], size):
                if board.board[nr][nc] == 0:
                    options.append((nr, nc))

            if not options:
                return None

            if self.player_id == 1:
                options.sort(key=lambda mv: (abs(mv[1] - center[1]), abs(mv[0] - center[0])))
            else:
                options.sort(key=lambda mv: (abs(mv[0] - center[0]), abs(mv[1] - center[1])))
            return options[0]

        return None

    def winning_move(self, board, player_id):
        for move in self.legal_moves(board):
            clone = board.clone()
            clone.place_piece(move[0], move[1], player_id)
            if clone.check_connection(player_id):
                return move
        return None

    def component_data(self, board, player_id):
        size = board.size
        labels = {}
        info = {}
        visited = set()
        current_label = 0

        for r in range(size):
            for c in range(size):
                if board.board[r][c] != player_id or (r, c) in visited:
                    continue

                stack = [(r, c)]
                visited.add((r, c))
                labels[(r, c)] = current_label

                axis = c if player_id == 1 else r
                min_axis = axis
                max_axis = axis
                count = 0
                touches_start = False
                touches_end = False

                while stack:
                    cr, cc = stack.pop()
                    count += 1

                    axis = cc if player_id == 1 else cr
                    if axis < min_axis:
                        min_axis = axis
                    if axis > max_axis:
                        max_axis = axis

                    if player_id == 1:
                        if cc == 0:
                            touches_start = True
                        if cc == size - 1:
                            touches_end = True
                    else:
                        if cr == 0:
                            touches_start = True
                        if cr == size - 1:
                            touches_end = True

                    for nr, nc in self.get_neighbors(cr, cc, size):
                        if board.board[nr][nc] == player_id and (nr, nc) not in visited:
                            visited.add((nr, nc))
                            labels[(nr, nc)] = current_label
                            stack.append((nr, nc))

                info[current_label] = {
                    "count": count,
                    "min_axis": min_axis,
                    "max_axis": max_axis,
                    "touches_start": touches_start,
                    "touches_end": touches_end,
                }
                current_label += 1

        return labels, info

    def fragmentation(self, board, player_id):
        _, info = self.component_data(board, player_id)
        if not info:
            return 0
        return len(info) - 1

    def bridge_score(self, board, player_id):
        size = board.size
        stones = []
        for r in range(size):
            for c in range(size):
                if board.board[r][c] == player_id:
                    stones.append((r, c))

        score = 0
        seen_pairs = set()

        for r, c in stones:
            second_ring = set()
            for nr, nc in self.get_neighbors(r, c, size):
                for nnr, nnc in self.get_neighbors(nr, nc, size):
                    if (nnr, nnc) != (r, c):
                        second_ring.add((nnr, nnc))

            for rr, cc in second_ring:
                if board.board[rr][cc] != player_id:
                    continue

                pair = tuple(sorted(((r, c), (rr, cc))))
                if pair in seen_pairs:
                    continue
                seen_pairs.add(pair)

                neigh_a = set(self.get_neighbors(r, c, size))
                neigh_b = set(self.get_neighbors(rr, cc, size))
                shared = neigh_a.intersection(neigh_b)

                empty_shared = 0
                for sr, sc in shared:
                    if board.board[sr][sc] == 0:
                        empty_shared += 1

                if empty_shared >= 2:
                    score += 10
                elif empty_shared == 1:
                    score += 3

        return score

    def best_path_component_score(self, board, player_id):
        """
        Evalúa qué tan útil es la mejor componente para cruzar el tablero:
        - recompensa span sobre el eje objetivo
        - recompensa tocar el borde inicial
        - recompensa tocar el borde final
        - castiga fuertemente quedarse lejos del borde opuesto
        """
        size = board.size
        _, info = self.component_data(board, player_id)

        if not info:
            return 0.0

        best = -10**9

        for comp in info.values():
            span = comp["max_axis"] - comp["min_axis"]
            start_gap = comp["min_axis"]
            end_gap = (size - 1) - comp["max_axis"]

            score = 0.0
            score += 5.5 * span
            score -= 4.2 * start_gap
            score -= 4.2 * end_gap
            score += 0.8 * comp["count"]

            if comp["touches_start"]:
                score += 12.0
            if comp["touches_end"]:
                score += 12.0
            if comp["touches_start"] and comp["touches_end"]:
                score += 80.0

            if score > best:
                best = score

        return best

    def full_frontier_score(self, board, player_id):
        """
        Mide el progreso global del jugador sobre su eje:
        ancho total cubierto en columnas para X o filas para O.
        """
        size = board.size
        min_axis = size
        max_axis = -1
        found = False

        for r in range(size):
            for c in range(size):
                if board.board[r][c] != player_id:
                    continue
                found = True
                axis = c if player_id == 1 else r
                if axis < min_axis:
                    min_axis = axis
                if axis > max_axis:
                    max_axis = axis

        if not found:
            return 0.0

        span = max_axis - min_axis
        start_gap = min_axis
        end_gap = (size - 1) - max_axis

        return 3.0 * span - 2.4 * start_gap - 2.4 * end_gap

    def connection_cost(self, board, player_id):
        size = board.size
        opp = self.opponent(player_id)
        inf = 10 ** 9
        dist = [[inf] * size for _ in range(size)]
        pq = []

        def cell_cost(r, c):
            value = board.board[r][c]
            if value == player_id:
                return 0.0
            if value == opp:
                return inf

            own_neighbors = 0
            opp_neighbors = 0
            for nr, nc in self.get_neighbors(r, c, size):
                neighbor_value = board.board[nr][nc]
                if neighbor_value == player_id:
                    own_neighbors += 1
                elif neighbor_value == opp:
                    opp_neighbors += 1

            cost = 3.1

            if own_neighbors >= 3:
                cost -= 2.1
            elif own_neighbors == 2:
                cost -= 1.45
            elif own_neighbors == 1:
                cost -= 0.65

            if opp_neighbors >= 3:
                cost += 1.0
            elif opp_neighbors == 2:
                cost += 0.55
            elif opp_neighbors == 1:
                cost += 0.2

            if player_id == 1:
                if c == 0 or c == size - 1:
                    cost -= 0.45
            else:
                if r == 0 or r == size - 1:
                    cost -= 0.45

            return max(0.35, cost)

        if player_id == 1:
            for r in range(size):
                start_cost = cell_cost(r, 0)
                dist[r][0] = start_cost
                heapq.heappush(pq, (start_cost, r, 0))
        else:
            for c in range(size):
                start_cost = cell_cost(0, c)
                dist[0][c] = start_cost
                heapq.heappush(pq, (start_cost, 0, c))

        while pq:
            d, r, c = heapq.heappop(pq)
            if d != dist[r][c]:
                continue

            for nr, nc in self.get_neighbors(r, c, size):
                w = cell_cost(nr, nc)
                if w >= inf:
                    continue
                nd = d + w
                if nd < dist[nr][nc]:
                    dist[nr][nc] = nd
                    heapq.heappush(pq, (nd, nr, nc))

        if player_id == 1:
            return min(dist[r][size - 1] for r in range(size))
        return min(dist[size - 1][c] for c in range(size))

    def evaluate(self, board):
        me = self.player_id
        opp = self.opponent(me)

        if board.check_connection(me):
            return 10 ** 7
        if board.check_connection(opp):
            return -(10 ** 7)

        my_cost = self.connection_cost(board, me)
        opp_cost = self.connection_cost(board, opp)

        my_frag = self.fragmentation(board, me)
        opp_frag = self.fragmentation(board, opp)

        my_bridge = self.bridge_score(board, me)
        opp_bridge = self.bridge_score(board, opp)

        my_best = self.best_path_component_score(board, me)
        opp_best = self.best_path_component_score(board, opp)

        my_frontier = self.full_frontier_score(board, me)
        opp_frontier = self.full_frontier_score(board, opp)

        score = 0.0
        score += 315.0 * (opp_cost - my_cost)
        score += 34.0 * (my_best - opp_best)
        score += 16.0 * (my_frontier - opp_frontier)
        score += 20.0 * (opp_frag - my_frag)
        score += 8.0 * (my_bridge - opp_bridge)

        return score

    def quick_move_score(
        self,
        board,
        move,
        player_id,
        base_player_cost=None,
        base_opp_cost=None,
        base_player_best=None,
        base_opp_best=None,
        base_player_frontier=None,
        base_opp_frontier=None,
    ):
        opp = self.opponent(player_id)

        if base_player_cost is None:
            base_player_cost = self.connection_cost(board, player_id)
        if base_opp_cost is None:
            base_opp_cost = self.connection_cost(board, opp)
        if base_player_best is None:
            base_player_best = self.best_path_component_score(board, player_id)
        if base_opp_best is None:
            base_opp_best = self.best_path_component_score(board, opp)
        if base_player_frontier is None:
            base_player_frontier = self.full_frontier_score(board, player_id)
        if base_opp_frontier is None:
            base_opp_frontier = self.full_frontier_score(board, opp)

        size = board.size
        r, c = move
        center = (size - 1) / 2.0

        own_labels, own_info = self.component_data(board, player_id)
        opp_labels, _ = self.component_data(board, opp)

        own_touched = set()
        opp_touched = set()
        own_neighbors = 0
        opp_neighbors = 0

        for nr, nc in self.get_neighbors(r, c, size):
            value = board.board[nr][nc]
            if value == player_id:
                own_neighbors += 1
                own_touched.add(own_labels[(nr, nc)])
            elif value == opp:
                opp_neighbors += 1
                opp_touched.add(opp_labels[(nr, nc)])

        clone = board.clone()
        clone.place_piece(r, c, player_id)

        new_player_cost = self.connection_cost(clone, player_id)
        new_opp_cost = self.connection_cost(clone, opp)
        new_player_best = self.best_path_component_score(clone, player_id)
        new_opp_best = self.best_path_component_score(clone, opp)
        new_player_frontier = self.full_frontier_score(clone, player_id)
        new_opp_frontier = self.full_frontier_score(clone, opp)

        my_improvement = base_player_cost - new_player_cost
        opp_damage = new_opp_cost - base_opp_cost
        my_best_gain = new_player_best - base_player_best
        opp_best_loss = base_opp_best - new_opp_best
        my_frontier_gain = new_player_frontier - base_player_frontier
        opp_frontier_loss = base_opp_frontier - new_opp_frontier

        score = 0.0
        score += 130.0 * my_improvement
        score += 78.0 * opp_damage
        score += 30.0 * my_best_gain
        score += 18.0 * opp_best_loss
        score += 16.0 * my_frontier_gain
        score += 8.0 * opp_frontier_loss

        if len(own_touched) >= 2:
            score += 34.0 * (len(own_touched) - 1)

            touched_start = False
            touched_end = False
            for label in own_touched:
                if own_info[label]["touches_start"]:
                    touched_start = True
                if own_info[label]["touches_end"]:
                    touched_end = True

            if player_id == 1:
                if c == 0:
                    touched_start = True
                if c == size - 1:
                    touched_end = True
            else:
                if r == 0:
                    touched_start = True
                if r == size - 1:
                    touched_end = True

            if touched_start and touched_end:
                score += 36.0

        if len(opp_touched) >= 2:
            score += 20.0 * (len(opp_touched) - 1)

        score += 3.0 * own_neighbors
        score += 4.5 * opp_neighbors

        if own_neighbors == 0 and opp_neighbors == 0:
            score -= 22.0

        if my_improvement < 0.28 and my_best_gain < 0.40 and my_frontier_gain < 0.25 and opp_damage < 0.18:
            score -= 20.0

        # Desempate leve hacia la zona media perpendicular al objetivo
        if player_id == 1:
            score -= 0.18 * abs(r - center)
        else:
            score -= 0.18 * abs(c - center)

        return score

    def candidate_moves(self, board, player_id):
        size = board.size
        total = self.stone_count(board)
        center = (size // 2, size // 2)

        if total == 0:
            return [center]

        candidates = set()
        has_any_stone = False

        for r in range(size):
            for c in range(size):
                if board.board[r][c] == 0:
                    continue

                has_any_stone = True

                for nr, nc in self.get_neighbors(r, c, size):
                    if board.board[nr][nc] == 0:
                        candidates.add((nr, nc))

                    for nnr, nnc in self.get_neighbors(nr, nc, size):
                        if board.board[nnr][nnc] == 0:
                            candidates.add((nnr, nnc))

        if total <= 4:
            if board.board[center[0]][center[1]] == 0:
                candidates.add(center)

            for nr, nc in self.get_neighbors(center[0], center[1], size):
                if board.board[nr][nc] == 0:
                    candidates.add((nr, nc))

        if not has_any_stone or not candidates:
            return self.legal_moves(board)

        opp = self.opponent(player_id)
        base_player_cost = self.connection_cost(board, player_id)
        base_opp_cost = self.connection_cost(board, opp)
        base_player_best = self.best_path_component_score(board, player_id)
        base_opp_best = self.best_path_component_score(board, opp)
        base_player_frontier = self.full_frontier_score(board, player_id)
        base_opp_frontier = self.full_frontier_score(board, opp)

        ordered = list(candidates)
        ordered.sort(
            key=lambda mv: self.quick_move_score(
                board,
                mv,
                player_id,
                base_player_cost,
                base_opp_cost,
                base_player_best,
                base_opp_best,
                base_player_frontier,
                base_opp_frontier,
            ),
            reverse=True,
        )

        empties = size * size - total
        if empties > 50:
            limit = 16
        elif empties > 30:
            limit = 14
        elif empties > 14:
            limit = 12
        else:
            limit = 10

        if len(ordered) <= limit:
            return ordered
        return ordered[:limit]

    def minimax(self, board, depth, alpha, beta, current_player, start_time, time_limit):
        if time.time() - start_time >= time_limit:
            return self.evaluate(board), None

        me = self.player_id
        opp = self.opponent(me)

        if board.check_connection(me):
            return 10 ** 7, None
        if board.check_connection(opp):
            return -(10 ** 7), None

        key = (self.board_key(board), depth, current_player)
        if key in self.transposition:
            return self.transposition[key]

        moves = self.candidate_moves(board, current_player)
        if depth == 0 or not moves:
            result = (self.evaluate(board), None)
            self.transposition[key] = result
            return result

        maximizing = current_player == me

        if maximizing:
            best_value = -float("inf")
            best_move = None

            for move in moves:
                if time.time() - start_time >= time_limit:
                    break

                clone = board.clone()
                clone.place_piece(move[0], move[1], current_player)

                value, _ = self.minimax(
                    clone,
                    depth - 1,
                    alpha,
                    beta,
                    self.opponent(current_player),
                    start_time,
                    time_limit,
                )

                if value > best_value:
                    best_value = value
                    best_move = move

                if best_value > alpha:
                    alpha = best_value
                if beta <= alpha:
                    break

            if best_move is None:
                result = (self.evaluate(board), None)
            else:
                result = (best_value, best_move)

            self.transposition[key] = result
            return result

        best_value = float("inf")
        best_move = None

        for move in moves:
            if time.time() - start_time >= time_limit:
                break

            clone = board.clone()
            clone.place_piece(move[0], move[1], current_player)

            value, _ = self.minimax(
                clone,
                depth - 1,
                alpha,
                beta,
                self.opponent(current_player),
                start_time,
                time_limit,
            )

            if value < best_value:
                best_value = value
                best_move = move

            if best_value < beta:
                beta = best_value
            if beta <= alpha:
                break

        if best_move is None:
            result = (self.evaluate(board), None)
        else:
            result = (best_value, best_move)

        self.transposition[key] = result
        return result

    def search_best_move(self, board, time_limit=2.0):
        start_time = time.time()
        best_move = None
        depth = 1

        while True:
            if time.time() - start_time >= time_limit:
                break

            value, move = self.minimax(
                board,
                depth,
                -float("inf"),
                float("inf"),
                self.player_id,
                start_time,
                time_limit,
            )

            if time.time() - start_time >= time_limit:
                break

            if move is not None:
                best_move = move

            if abs(value) >= 10 ** 6:
                break

            depth += 1

        return best_move

    def play(self, board: HexBoard) -> tuple:
        self.transposition = {}

        moves = self.legal_moves(board)
        if not moves:
            return (0, 0)

        move = self.winning_move(board, self.player_id)
        if move is not None:
            return move

        move = self.winning_move(board, self.opponent(self.player_id))
        if move is not None:
            return move

        move = self.opening_move(board)
        if move is not None:
            return move

        best_move = self.search_best_move(board, time_limit=2.0)
        if best_move is not None:
            return best_move

        candidates = self.candidate_moves(board, self.player_id)
        if candidates:
            return candidates[0]

        return moves[0]