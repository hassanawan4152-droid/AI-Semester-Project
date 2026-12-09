from typing import FrozenSet, List, NamedTuple, Optional, Tuple

import config
from level_loader import Level

Pos = Tuple[int, int]


# A state is the player position plus the set of box positions.
class State(NamedTuple):
    player: Pos
    boxes: FrozenSet[Pos]


# The Sokoban rules written as a search problem: states, actions, transitions, goal test and costs.
class SokobanProblem:
    def __init__(self, level: Level):
        self.level = level
        self.name = level.name
        self.tier = level.tier
        self.rows = level.rows
        self.cols = level.cols
        self.walls = level.walls
        self.goals = level.goals
        self.floor = level.floor
        self.initial_state = State(level.player, level.boxes)

    # Goal test: every box sits on a goal square.
    def is_goal(self, state: State) -> bool:
        return state.boxes == self.goals

    # Legal moves from a state, a move into a box is a push and needs a free square behind it.
    def get_actions(self, state: State) -> List[str]:
        actions = []
        r, c = state.player
        for action in config.ACTION_ORDER:
            dr, dc = config.DIRECTIONS[action]
            ahead = (r + dr, c + dc)
            if ahead in self.walls:
                continue
            if ahead in state.boxes:
                behind = (ahead[0] + dr, ahead[1] + dc)
                if behind in self.walls or behind in state.boxes:
                    continue
            actions.append(action)
        return actions

    # Applies an action without checking it, so only pass actions that came from get_actions().
    def result(self, state: State, action: str) -> State:
        dr, dc = config.DIRECTIONS[action]
        ahead = (state.player[0] + dr, state.player[1] + dc)
        if ahead in state.boxes:
            behind = (ahead[0] + dr, ahead[1] + dc)
            return State(ahead, (state.boxes - {ahead}) | {behind})
        return State(ahead, state.boxes)

    # True when the action pushes a box.
    def is_push(self, state: State, action: str) -> bool:
        dr, dc = config.DIRECTIONS[action]
        return (state.player[0] + dr, state.player[1] + dc) in state.boxes

    # Cost of one action: pushes cost more than walks.
    def step_cost(self, state: State, action: str) -> int:
        return config.PUSH_COST if self.is_push(state, action) else config.WALK_COST

    # Convenience list of (action, next state, step cost) for every legal move.
    def successors(self, state: State) -> List[Tuple[str, State, int]]:
        return [(a, self.result(state, a), self.step_cost(state, a)) for a in self.get_actions(state)]

    # Plays an action string from a start state and returns every state visited, start included.
    def replay(self, actions: str, start: Optional[State] = None) -> List[State]:
        state = start or self.initial_state
        timeline = [state]
        for index, action in enumerate(actions):
            if action not in config.DIRECTIONS or action not in self.get_actions(state):
                raise ValueError(f"illegal move {action!r} at step {index + 1}")
            state = self.result(state, action)
            timeline.append(state)
        return timeline

    # Checks that an action string is legal from the start and ends in a goal state.
    def validate_solution(self, actions: str) -> Tuple[bool, str]:
        try:
            timeline = self.replay(actions)
        except ValueError as error:
            return False, str(error)
        if not self.is_goal(timeline[-1]):
            return False, "the final state is not a goal state"
        return True, "ok"

    # Returns (moves, pushes, cost) of an action string that is already known to be legal.
    def solution_stats(self, actions: str) -> Tuple[int, int, int]:
        state = self.initial_state
        pushes = 0
        cost = 0
        for action in actions:
            if self.is_push(state, action):
                pushes += 1
                cost += config.PUSH_COST
            else:
                cost += config.WALK_COST
            state = self.result(state, action)
        return len(actions), pushes, cost

    # Every square the player can walk to without pushing anything.
    def reachable_squares(self, state: State) -> FrozenSet[Pos]:
        seen = {state.player}
        stack = [state.player]
        while stack:
            r, c = stack.pop()
            for dr, dc in config.DIRECTIONS.values():
                n = (r + dr, c + dc)
                if n in seen or n in self.walls or n in state.boxes:
                    continue
                seen.add(n)
                stack.append(n)
        return frozenset(seen)

    # Canonical player square of a state, only useful for push-based search where walking is free of choice.
    def normalized_player(self, state: State) -> Pos:
        return min(self.reachable_squares(state))

    # Hashable key where all player positions in the same walking region are treated as equal.
    def normalized_key(self, state: State):
        return (self.normalized_player(state), state.boxes)
