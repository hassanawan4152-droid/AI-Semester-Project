from collections import deque
from typing import Callable, FrozenSet, Tuple

import config
from problem import SokobanProblem, State


# Factory used by the benchmark and the GUI: precomputes what it needs and returns checker(state) -> True if deadlocked.
def build_deadlock_checker(problem: SokobanProblem) -> Callable[[State], bool]:
    dead_squares = compute_dead_squares(problem)
    def checker(state: State) -> bool:
        return is_deadlock(problem, state, dead_squares)

    return checker


# Floor squares from which a box can never reach any goal, the GUI drsaws these in red.
def compute_dead_squares(problem: SokobanProblem) -> FrozenSet[Tuple[int, int]]:
    alive = set(problem.goals)
    queue = deque(problem.goals)
    while queue:
        square = queue.popleft()
        for dr, dc in config.DIRECTIONS.values():
            box = (square[0] - dr, square[1] - dc)
            player = (square[0] - 2 * dr, square[1] - 2 * dc)
            if box in alive or box not in problem.floor or player not in problem.floor:
                continue
            alive.add(box)
            queue.append(box)
    return frozenset(problem.floor - alive)


# True if a box that is not on a goal can no longer move along either axis.
def is_freeze_deadlock(problem: SokobanProblem, state: State) -> bool:
    boxes = state.boxes
    goals = problem.goals
    walls = problem.walls

    def blocked(pos, axis, seen):
        r, c = pos
        if axis == 0:
            neighbours = ((r - 1, c), (r + 1, c))
        else:
            neighbours = ((r, c - 1), (r, c + 1))

        for nb in neighbours:
            if nb in walls or (nb in boxes and frozen(nb, seen)):
                return True
        return False

    def frozen(pos, seen):
        if pos in seen:
            return True

        seen2 = set(seen)
        seen2.add(pos)
        return blocked(pos, 0, seen2) and blocked(pos, 1, seen2)

    for box in boxes:
        if box not in goals and frozen(box, set()):
            return True
    return False


# True if boxes and walls form a 2x2 block that cannot be broken up.
def is_block_deadlock(problem: SokobanProblem, state: State) -> bool:
    boxes = state.boxes
    floor = problem.floor
    goals = problem.goals
    for box_row, box_col in boxes:
        for top in (box_row - 1, box_row):
            for left in (box_col - 1, box_col):
                cells = ((top, left), (top, left + 1), (top + 1, left), (top + 1, left + 1))
                
                if all(cell not in floor or cell in boxes for cell in cells):
                    if any(cell in boxes and cell not in goals for cell in cells):
                        return True
    return False


# True if the state is deadlocked by any of the rules above or by a box on a dead square.
def is_deadlock(problem: SokobanProblem, state: State, dead_squares: FrozenSet[Tuple[int, int]]) -> bool:
    for box in state.boxes:
        if box in dead_squares:
            return True
    if is_block_deadlock(problem, state):
        return True
    return is_freeze_deadlock(problem, state)