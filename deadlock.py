from typing import Callable, FrozenSet, Tuple

from problem import SokobanProblem, State


# Factory used by the benchmark and the GUI: precomputes what it needs and returns checker(state) -> True if deadlocked.
def build_deadlock_checker(problem: SokobanProblem) -> Callable[[State], bool]:
    # TODO: precompute the dead squares once and return a function that takes only a state.
   return lambda state: is_freeze_deadlock(problem, state)


# Floor squares from which a box can never reach any goal, the GUI draws these in red.
def compute_dead_squares(problem: SokobanProblem) -> FrozenSet[Tuple[int, int]]:
    # TODO: implement the dead-square precomputation, for example with a reverse pull search from the goals.
    raise NotImplementedError("compute_dead_squares is not implemented yet")


# True if a box that is not on a goal can no longer move along either axis.
def is_freeze_deadlock(problem, state):
    boxes = state.boxes
    goals = problem.goals
    walls = problem.walls

    def blocked(pos, axis, seen):
        # axis 0 = vertical neighbours, axis 1 = horizontal neighbours.
        r, c = pos
        # TODO 1: compute the two neighbour squares of pos along the axis.
        if axis == 0:
            neighbours = ((r - 1, c), (r + 1, c))
        else:
            neighbours = ((r, c - 1), (r, c + 1))

        # TODO 2: a neighbour blocks if it is in walls, or if it is in boxes and frozen(neighbour, seen).
        # TODO 3: return True if EITHER neighbour blocks.
        for nb in neighbours:
            if nb in walls or (nb in boxes and frozen(nb, seen)):
                return True
        return False

    def frozen(pos, seen):
        # TODO 4: if pos is already in seen, return True (greatest fixed point; this catches 2x2 blocks).
        if pos in seen:
            return True

        # TODO 5: add pos to a copy of seen, then return blocked(pos, 0, seen2) and blocked(pos, 1, seen2).
        seen2 = set(seen)
        seen2.add(pos)
        return blocked(pos, 0, seen2) and blocked(pos, 1, seen2)

    # TODO 6: return True if any box that is frozen is NOT in goals.
    for box in boxes:
        if box not in goals and frozen(box, set()):
            return True
    return False


# True if boxes and walls form a 2x2 block that cannot be broken up.
def is_block_deadlock(problem: SokobanProblem, state: State) -> bool:
    # TODO: implement the 2x2 block check.
    raise NotImplementedError("is_block_deadlock is not implemented yet")


# True if the state is deadlocked by any of the rules above or by a box on a dead square.
def is_deadlock(problem: SokobanProblem, state: State, dead_squares: FrozenSet[Tuple[int, int]]) -> bool:
    # TODO: combine dead squares, freeze and 2x2 block checks.
    raise NotImplementedError("is_deadlock is not implemented yet")
