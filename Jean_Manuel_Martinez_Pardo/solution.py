from player import Player
from board import HexBoard
import heapq
import time


class SmartPlayer(Player):
    TERMINAL_SCORE = 10**7

    def __init__(self, player_id: int):
        super().__init__(player_id)
        self.transposition = {}

    def opponent(self, player_id):
        return 2 if player_id == 1 else 1

    def board_key(self, board):
        return tuple(tuple(row) for row in board.board)

    def get_neighbors(self, row, col, size):
        """Vecinos en layout even-r, consistente con board.py."""
        if row % 2 == 0:
            directions = [(-1, 0), (-1, 1), (0, -1), (0, 1), (1, 0), (1, 1)]
        else:
            directions = [(-1, -1), (-1, 0), (0, -1), (0, 1), (1, -1), (1, 0)]

        neighbors = []
        for dr, dc in directions:
            nr, nc = row + dr, col + dc
            if 0 <= nr < size and 0 <= nc < size:
                neighbors.append((nr, nc))
        return neighbors

    def legal_moves(self, board):
        size = board.size
        return [
            (r, c)
            for r in range(size)
            for c in range(size)
            if board.board[r][c] == 0
        ]

    def stone_count(self, board):
        size = board.size
        total = 0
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

        # Apertura mas flexible: solo forzamos una segunda jugada central si el
        # tablero sigue muy vacio. Luego dejamos competir a las heuristicas.
        if total == 1:
            options = [
                (nr, nc)
                for nr, nc in self.get_neighbors(center[0], center[1], size)
                if board.board[nr][nc] == 0
            ]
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
                min_other = r if player_id == 1 else c
                max_other = min_other
                count = 0
                touches_start = False
                touches_end = False

                while stack:
                    cr, cc = stack.pop()
                    count += 1

                    axis = cc if player_id == 1 else cr
                    other = cr if player_id == 1 else cc
                    min_axis = min(min_axis, axis)
                    max_axis = max(max_axis, axis)
                    min_other = min(min_other, other)
                    max_other = max(max_other, other)

                    if player_id == 1:
                        touches_start |= cc == 0
                        touches_end |= cc == size - 1
                    else:
                        touches_start |= cr == 0
                        touches_end |= cr == size - 1

                    for nr, nc in self.get_neighbors(cr, cc, size):
                        if board.board[nr][nc] == player_id and (nr, nc) not in visited:
                            visited.add((nr, nc))
                            labels[(nr, nc)] = current_label
                            stack.append((nr, nc))

                info[current_label] = {
                    "count": count,
                    "min_axis": min_axis,
                    "max_axis": max_axis,
                    "min_other": min_other,
                    "max_other": max_other,
                    "touches_start": touches_start,
                    "touches_end": touches_end,
                }
                current_label += 1

        return labels, info

    def fragmentation(self, board, player_id):
        _, info = self.component_data(board, player_id)
        return max(0, len(info) - 1)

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

                shared = set(self.get_neighbors(r, c, size)).intersection(
                    self.get_neighbors(rr, cc, size)
                )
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

            best = max(best, score)

        return best

    def full_frontier_score(self, board, player_id):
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
                min_axis = min(min_axis, axis)
                max_axis = max(max_axis, axis)

        if not found:
            return 0.0

        span = max_axis - min_axis
        start_gap = min_axis
        end_gap = (size - 1) - max_axis
        return 3.0 * span - 2.4 * start_gap - 2.4 * end_gap

    def o_down_children(self, row, col, size):
        """Dos extensiones descendentes naturales de O desde (row, col)."""
        if row + 1 >= size:
            return None

        if row % 2 == 0:
            a = (row + 1, col)
            b = (row + 1, col + 1)
        else:
            a = (row + 1, col - 1)
            b = (row + 1, col)

        ar, ac = a
        br, bc = b
        if not (0 <= ar < size and 0 <= ac < size):
            return None
        if not (0 <= br < size and 0 <= bc < size):
            return None

        return a, b

    def o_hinge_cell(self, row, col, size):
        """Casilla bisagra que controla ambas bajadas de O."""
        if row + 2 >= size or not (0 <= col < size):
            return None
        return (row + 2, col)

    def x_hinge_move_bonus(self, board, move):
        """
        Bonus al ordenar jugadas de X que ocupan una casilla bisagra util
        contra patrones verticales de O.

        Ahora distingue mejor entre bisagra normal y bisagra urgente.
        """
        if self.player_id != 1:
            return 0.0

        r, c = move
        if board.board[r][c] != 0:
            return 0.0

        total = self.stone_count(board)
        bonus = 0.0

        for pattern in self.classify_o_hinge_patterns(board):
            hr, hc = pattern["hinge"]
            if (hr, hc) != (r, c):
                continue

            local = 1.75 * pattern["severity"]
            if pattern["touches_start"]:
                local += 36.0
            if pattern["touches_end"]:
                local += 14.0
            if pattern["count"] >= 3:
                local += 18.0
            if pattern["count"] >= 5:
                local += 12.0

            local += 1.3 * pattern["parent"][0]

            urgent = 0.0
            child_a, child_b = pattern["children"]
            a_r, a_c = child_a
            b_r, b_c = child_b

            if board.board[a_r][a_c] == 2 or board.board[b_r][b_c] == 2:
                urgent += 40.0
            elif board.board[a_r][a_c] == 0 and board.board[b_r][b_c] == 0:
                urgent += 10.0

            if pattern["touches_start"] and pattern["parent"][0] >= board.size - 5:
                urgent += 18.0

            span = pattern.get("span", 0)
            if span >= 3:
                urgent += 14.0
            if span >= 5:
                urgent += 10.0

            if total <= 10:
                urgent += 10.0
            elif total <= 16:
                urgent += 6.0

            local += urgent
            bonus = max(bonus, local)

        return bonus

    def x_hinge_block_score(self, board):
        """
        Valora posiciones donde X ya ocupa una bisagra importante contra O.
        Da mas credito a bloqueos ya consolidados sobre patrones peligrosos.
        """
        if self.player_id != 1:
            return 0.0

        total = 0.0
        for pattern in self.classify_o_hinge_patterns(board):
            hr, hc = pattern["hinge"]
            if board.board[hr][hc] != 1:
                continue

            local = 1.10 * pattern["severity"]
            if pattern["touches_start"]:
                local += 14.0
            if pattern["touches_end"]:
                local += 7.0
            if pattern["count"] >= 3:
                local += 7.0
            if pattern["count"] >= 5:
                local += 6.0

            span = pattern.get("span", 0)
            if span >= 3:
                local += 6.0
            if span >= 5:
                local += 5.0

            total += local

        return total

    def classify_o_hinge_patterns(self, board):
        """
        Detecta bisagras relevantes para frenar la expansion vertical de O.
        Devuelve una lista de patrones con severidad tactica.
        """
        size = board.size
        opp_labels, opp_info = self.component_data(board, 2)
        patterns = []

        for pr in range(size):
            for pc in range(size):
                if board.board[pr][pc] != 2:
                    continue

                hinge = self.o_hinge_cell(pr, pc, size)
                children = self.o_down_children(pr, pc, size)
                if hinge is None or children is None:
                    continue

                hr, hc = hinge
                hinge_value = board.board[hr][hc]
                if hinge_value == 2:
                    continue

                (a_r, a_c), (b_r, b_c) = children
                a_val = board.board[a_r][a_c]
                b_val = board.board[b_r][b_c]

                if a_val == 1 or b_val == 1:
                    continue

                label = opp_labels.get((pr, pc))
                info = opp_info.get(label, {}) if label is not None else {}
                touches_start = bool(info.get("touches_start", False))
                touches_end = bool(info.get("touches_end", False))
                span = info.get("max_axis", pr) - info.get("min_axis", pr) if info else 0
                count = info.get("count", 1) if info else 1

                severity = 0.0
                severity += 8.0 * count
                severity += 2.5 * span
                severity += 0.7 * pr

                if touches_start:
                    severity += 40.0
                if touches_end:
                    severity += 15.0

                if a_val == 0 and b_val == 0:
                    severity += 22.0
                elif (a_val == 2 and b_val == 0) or (a_val == 0 and b_val == 2):
                    severity += 65.0
                elif a_val == 2 and b_val == 2:
                    severity += 18.0

                patterns.append(
                    {
                        "parent": (pr, pc),
                        "hinge": (hr, hc),
                        "children": ((a_r, a_c), (b_r, b_c)),
                        "severity": severity,
                        "touches_start": touches_start,
                        "touches_end": touches_end,
                        "count": count,
                        "span": span,
                    }
                )

        patterns.sort(key=lambda item: item["severity"], reverse=True)
        return patterns

    def connection_cost(self, board, player_id):
        size = board.size
        opp = self.opponent(player_id)
        inf = 10**9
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

    def component_strength(self, comp, size):
        span = comp["max_axis"] - comp["min_axis"]
        start_gap = comp["min_axis"]
        end_gap = (size - 1) - comp["max_axis"]
        strength = 2.8 * comp["count"] + 4.2 * span - 2.0 * start_gap - 2.0 * end_gap
        if comp["touches_start"]:
            strength += 8.0
        if comp["touches_end"]:
            strength += 8.0
        return strength

    def strategic_cell_bonus(self, board, move, player_id, own_labels=None, own_info=None, opp_labels=None, opp_info=None):
        """
        Heuristica nueva: detecta casillas clave que
        - unen dos componentes propias,
        - conectan con bordes objetivo,
        - o interrumpen una componente rival fuerte aunque sea una sola.
        """
        r, c = move
        if board.board[r][c] != 0:
            return -10**9

        size = board.size
        opp = self.opponent(player_id)

        if own_labels is None or own_info is None:
            own_labels, own_info = self.component_data(board, player_id)
        if opp_labels is None or opp_info is None:
            opp_labels, opp_info = self.component_data(board, opp)

        own_touched = set()
        opp_touched = set()
        own_neighbors = 0
        opp_neighbors = 0
        own_empty_neighbors = 0
        opp_empty_neighbors = 0

        for nr, nc in self.get_neighbors(r, c, size):
            value = board.board[nr][nc]
            if value == player_id:
                own_neighbors += 1
                own_touched.add(own_labels[(nr, nc)])
            elif value == opp:
                opp_neighbors += 1
                opp_touched.add(opp_labels[(nr, nc)])
            else:
                own_empty_neighbors += 1
                opp_empty_neighbors += 1

        score = 0.0

        # 1) Conectar componentes propias distintas.
        if len(own_touched) >= 2:
            score += 26.0 * (len(own_touched) - 1)
            touched_start = False
            touched_end = False
            merged_strength = 0.0
            for label in own_touched:
                comp = own_info[label]
                touched_start |= comp["touches_start"]
                touched_end |= comp["touches_end"]
                merged_strength += self.component_strength(comp, size)

            if player_id == 1:
                touched_start |= c == 0
                touched_end |= c == size - 1
            else:
                touched_start |= r == 0
                touched_end |= r == size - 1

            score += 0.35 * merged_strength
            if touched_start and touched_end:
                score += 48.0
            elif touched_start or touched_end:
                score += 14.0
        elif len(own_touched) == 1:
            comp = own_info[next(iter(own_touched))]
            axis = c if player_id == 1 else r
            start_gap_before = comp["min_axis"]
            end_gap_before = (size - 1) - comp["max_axis"]
            start_gap_after = min(start_gap_before, axis)
            end_gap_after = min(end_gap_before, (size - 1) - axis)
            gap_gain = (start_gap_before + end_gap_before) - (start_gap_after + end_gap_after)
            score += 4.4 * gap_gain
            if (player_id == 1 and (c == 0 or c == size - 1)) or (player_id == 2 and (r == 0 or r == size - 1)):
                score += 10.0

        # 2) Casillas de corte/intercepcion contra el rival.
        if len(opp_touched) >= 2:
            score += 22.0 * (len(opp_touched) - 1)
            pressure = 0.0
            touches_start = False
            touches_end = False
            for label in opp_touched:
                comp = opp_info[label]
                pressure += self.component_strength(comp, size)
                touches_start |= comp["touches_start"]
                touches_end |= comp["touches_end"]
            score += 0.30 * pressure
            if touches_start and touches_end:
                score += 30.0
            elif touches_start or touches_end:
                score += 12.0
        elif len(opp_touched) == 1:
            label = next(iter(opp_touched))
            comp = opp_info[label]
            span = comp["max_axis"] - comp["min_axis"]
            local_block = 0.0
            local_block += 4.8 * comp["count"]
            local_block += 4.0 * span
            if comp["touches_start"]:
                local_block += 12.0
            if comp["touches_end"]:
                local_block += 12.0

            # Bonus si la casilla cae dentro o muy cerca de la proyeccion del rival.
            axis = c if opp == 1 else r
            if comp["min_axis"] - 1 <= axis <= comp["max_axis"] + 1:
                local_block += 12.0
            if opp == 1:
                if c <= comp["min_axis"] or c >= comp["max_axis"]:
                    local_block += 4.0
            else:
                if r <= comp["min_axis"] or r >= comp["max_axis"]:
                    local_block += 4.0

            score += local_block

        score += 3.0 * own_neighbors
        score += 5.2 * opp_neighbors

        if own_neighbors == 0 and opp_neighbors == 0:
            score -= 18.0
        elif own_neighbors == 0 and opp_neighbors <= 1:
            score -= 7.0

        return score

    def evaluate(self, board):
        me = self.player_id
        opp = self.opponent(me)

        if board.check_connection(me):
            return self.TERMINAL_SCORE
        if board.check_connection(opp):
            return -self.TERMINAL_SCORE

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

        x_hinge = self.x_hinge_block_score(board)

        score = 0.0
        score += 315.0 * (opp_cost - my_cost)
        score += 34.0 * (my_best - opp_best)
        score += 16.0 * (my_frontier - opp_frontier)
        score += 20.0 * (opp_frag - my_frag)
        score += 8.0 * (my_bridge - opp_bridge)
        score += 42.0 * x_hinge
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
        own_labels=None,
        own_info=None,
        opp_labels=None,
        opp_info=None,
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

        if own_labels is None or own_info is None:
            own_labels, own_info = self.component_data(board, player_id)
        if opp_labels is None or opp_info is None:
            opp_labels, opp_info = self.component_data(board, opp)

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
        score += 116.0 * my_improvement
        score += 97.0 * opp_damage
        score += 28.0 * my_best_gain
        score += 29.0 * opp_best_loss
        score += 14.0 * my_frontier_gain
        score += 13.0 * opp_frontier_loss

        score += self.strategic_cell_bonus(
            board,
            move,
            player_id,
            own_labels,
            own_info,
            opp_labels,
            opp_info,
        )

        if len(own_touched) >= 2:
            score += 30.0 * (len(own_touched) - 1)

        if len(opp_touched) >= 2:
            score += 24.0 * (len(opp_touched) - 1)

        score += 2.8 * own_neighbors
        score += 5.5 * opp_neighbors

        if (
            my_improvement < 0.22
            and my_best_gain < 0.30
            and my_frontier_gain < 0.20
            and opp_damage < 0.16
            and opp_best_loss < 0.20
            and len(own_touched) == 0
            and len(opp_touched) == 0
        ):
            score -= 26.0

        if player_id == 1:
            score -= 0.14 * abs(r - center)
            score += self.x_hinge_move_bonus(board, move)
        else:
            score -= 0.14 * abs(c - center)

        return score

    def candidate_moves(self, board, player_id):
        """
        Genera jugadas candidatas relevantes.
        Amplia un poco la vecindad tactica, anade casillas estrategicas,
        y fuerza algunas bisagras criticas dentro del conjunto final.
        """
        size = board.size
        occupied = []
        empties = 0

        for r in range(size):
            for c in range(size):
                if board.board[r][c] == 0:
                    empties += 1
                else:
                    occupied.append((r, c))

        if empties == size * size:
            center = (size // 2, size // 2)
            return [center]

        candidates = set()
        empty_cells = []
        for r in range(size):
            for c in range(size):
                if board.board[r][c] == 0:
                    empty_cells.append((r, c))

        own_labels, own_info = self.component_data(board, player_id)
        opp = self.opponent(player_id)
        opp_labels, opp_info = self.component_data(board, opp)

        for r, c in occupied:
            for nr, nc in self.get_neighbors(r, c, size):
                if board.board[nr][nc] == 0:
                    candidates.add((nr, nc))
                    for nr2, nc2 in self.get_neighbors(nr, nc, size):
                        if board.board[nr2][nc2] == 0:
                            candidates.add((nr2, nc2))

        center = (size // 2, size // 2)
        cr, cc = center
        center_ring = [
            center,
            (max(0, cr - 1), cc),
            (min(size - 1, cr + 1), cc),
            (cr, max(0, cc - 1)),
            (cr, min(size - 1, cc + 1)),
            (max(0, cr - 1), min(size - 1, cc + 1)),
            (min(size - 1, cr + 1), max(0, cc - 1)),
        ]
        for mv in center_ring:
            r, c = mv
            if board.board[r][c] == 0:
                candidates.add(mv)

        scored_global = []
        for mv in empty_cells:
            s = self.strategic_cell_bonus(
                board,
                mv,
                player_id,
                own_labels,
                own_info,
                opp_labels,
                opp_info,
            )
            if s > 0:
                scored_global.append((s, mv))

        scored_global.sort(reverse=True)
        for _, mv in scored_global[:10]:
            candidates.add(mv)

        forced_hinges = []
        if player_id == 1:
            hinge_patterns = self.classify_o_hinge_patterns(board)
            hinge_patterns = sorted(
                hinge_patterns,
                key=lambda p: (
                    p["severity"]
                    + (30.0 if p["touches_start"] else 0.0)
                    + (12.0 if p["touches_end"] else 0.0)
                    + (10.0 if p["count"] >= 3 else 0.0)
                ),
                reverse=True,
            )
            for pattern in hinge_patterns[:4]:
                hr, hc = pattern["hinge"]
                if board.board[hr][hc] == 0:
                    forced_hinges.append((hr, hc))
                    candidates.add((hr, hc))

        if not candidates:
            candidates = set(empty_cells)

        base_player_cost = self.connection_cost(board, player_id)
        base_opp_cost = self.connection_cost(board, opp)
        base_player_best = self.best_path_component_score(board, player_id)
        base_opp_best = self.best_path_component_score(board, opp)
        base_player_frontier = self.full_frontier_score(board, player_id)
        base_opp_frontier = self.full_frontier_score(board, opp)

        ordered = sorted(
            candidates,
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
                own_labels,
                own_info,
                opp_labels,
                opp_info,
            ),
            reverse=True,
        )

        if empties > 70:
            limit = 22
        elif empties > 50:
            limit = 20
        elif empties > 30:
            limit = 18
        elif empties > 16:
            limit = 16
        else:
            limit = 14

        result = []
        seen = set()
        for mv in forced_hinges:
            if mv not in seen:
                result.append(mv)
                seen.add(mv)

        for mv in ordered:
            if mv not in seen:
                result.append(mv)
                seen.add(mv)

        return result[:limit]


    def minimax(self, board, depth, alpha, beta, current_player, start_time, time_limit):
        if time.time() - start_time >= time_limit:
            return self.evaluate(board), None

        me = self.player_id
        opp = self.opponent(me)

        if board.check_connection(me):
            return self.TERMINAL_SCORE, None
        if board.check_connection(opp):
            return -self.TERMINAL_SCORE, None

        key = (self.board_key(board), depth, current_player)
        if key in self.transposition:
            return self.transposition[key]

        moves = self.candidate_moves(board, current_player)
        if depth == 0 or not moves:
            result = (self.evaluate(board), None)
            self.transposition[key] = result
            return result

        maximizing = current_player == me
        best_value = -float("inf") if maximizing else float("inf")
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

            if maximizing:
                if value > best_value:
                    best_value = value
                    best_move = move
                alpha = max(alpha, best_value)
            else:
                if value < best_value:
                    best_value = value
                    best_move = move
                beta = min(beta, best_value)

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

        while time.time() - start_time < time_limit:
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
            if abs(value) >= 10**6:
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

        best_move = self.search_best_move(board, time_limit=4.0)
        if best_move is not None:
            return best_move

        candidates = self.candidate_moves(board, self.player_id)
        if candidates:
            return candidates[0]

        return moves[0]
