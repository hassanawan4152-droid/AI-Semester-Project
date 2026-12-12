import math
from collections import deque
from typing import Callable, Dict, Tuple

import config
from problem import SokobanProblem, State

Pos = Tuple[int, int]


def build_heuristic(name: str, problem: SokobanProblem) -> Callable[[State], int]:
    if name == "manhattan":
        def compute(state: State):
            return manhattan_sum(problem, state)
    elif name == "matching":
        def compute(state: State):
            return min_matching(problem, state)
    elif name == "push_distance":
        table = build_push_distance_table(problem)

        def compute(state: State):
            return push_distance(problem, state, table)
    else:
        raise ValueError(f"unknown heuristic {name!r}, choose from {config.HEURISTIC_NAMES}")

    cache = {}

    def heuristic(state: State):
        value = cache.get(state.boxes)
        if value is None:
            value = compute(state)
            cache[state.boxes] = value
        return value

    return heuristic


# Sum over all boxes of the Manhattan distance to the nearest goal, in cost units (pushes times PUSH_COST).
def manhattan_sum(problem: SokobanProblem, state: State) -> int:
    total = 0
    for box_row, box_col in state.boxes:
        total += min(abs(box_row - goal_row) + abs(box_col - goal_col) for goal_row, goal_col in problem.goals)
    return total * config.PUSH_COST


# Hungarian method: minimum total cost of giving every row its own column, for a square cost matrix.
def _min_assignment_cost(cost) -> int:
    n = len(cost)
    inf = float("inf")
    row_pot = [0] * (n + 1)
    col_pot = [0] * (n + 1)
    match = [0] * (n + 1)
    way = [0] * (n + 1)
    for row in range(1, n + 1):
        match[0] = row
        col0 = 0
        min_slack = [inf] * (n + 1)
        used = [False] * (n + 1)
        while True:
            used[col0] = True
            row0 = match[col0]
            delta = inf
            col1 = 0
            for col in range(1, n + 1):
                if used[col]:
                    continue
                slack = cost[row0 - 1][col - 1] - row_pot[row0] - col_pot[col]
                if slack < min_slack[col]:
                    min_slack[col] = slack
                    way[col] = col0
                if min_slack[col] < delta:
                    delta = min_slack[col]
                    col1 = col
            for col in range(n + 1):
                if used[col]:
                    row_pot[match[col]] += delta
                    col_pot[col] -= delta
                else:
                    min_slack[col] -= delta
            col0 = col1
            if match[col0] == 0:
                break
        while col0:
            col1 = way[col0]
            match[col0] = match[col1]
            col0 = col1
    return sum(cost[match[col] - 1][col - 1] for col in range(1, n + 1))


# Minimum-cost one-to-one assignment of boxes to goals using Manhattan distances, in cost units.
def min_matching(problem: SokobanProblem, state: State) -> int:
    boxes = sorted(state.boxes)
    goals = sorted(problem.goals)
    matrix = [[abs(br - gr) + abs(bc - gc) for gr, gc in goals] for br, bc in boxes]
    return _min_assignment_cost(matrix) * config.PUSH_COST


# Reverse search from the goals: minimum pushes a box on each floor square needs to reach a goal.
def build_push_distance_table(problem: SokobanProblem) -> Dict[Pos, int]:
    table = {goal: 0 for goal in problem.goals}
    queue = deque(problem.goals)
    while queue:
        square = queue.popleft()
        for dr, dc in config.DIRECTIONS.values():
            box = (square[0] - dr, square[1] - dc)
            player = (square[0] - 2 * dr, square[1] - 2 * dc)
            if box in table or box not in problem.floor or player not in problem.floor:
                continue
            table[box] = table[square] + 1
            queue.append(box)
    return table


# Sum over all boxes of their entry in the push-distance table, in cost units.
def push_distance(problem: SokobanProblem, state: State, table: Dict[Pos, int]) -> int:
    total = 0
    for box in state.boxes:
        distance = table.get(box)
        if distance is None:
            return math.inf
        total += distance
    return total * config.PUSH_COST
