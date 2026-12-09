import math
import sys

import config
from search.base import Node, SearchResult, ensure_budget


class _BudgetStop(Exception):
    def __init__(self, status):
        self.status = status


def rbfs_search(problem, heuristic=None, deadlock=None, budget=None):
    budget = ensure_budget(budget)
    h = heuristic if heuristic is not None else (lambda state: 0)
    # 5000 frames comfortably handles deep search branches (~250 KB per frame in CPython)
    # while still catching infinite recursion much sooner than an unbounded limit.
    sys.setrecursionlimit(max(sys.getrecursionlimit(), 5000))
    counters = {"expanded": 0, "generated": 0, "depth": 0}
    path_states = set()

    def _is_push(state, action, next_state):
        if hasattr(problem, "is_push"):
            return problem.is_push(state, action)
        return (
            getattr(action, "is_push", False)
            or (isinstance(action, str) and action.isupper())
            or next_state.boxes != state.boxes
        )

    def recurse(node, node_f, f_limit):
        # Returns (goal_node_or_None, backed_up_f).
        # TODO 1: if problem.is_goal(node.state): return node, node_f
        if problem.is_goal(node.state):
            return node, node_f

        status = budget.exceeded(counters["expanded"])
        if status:
            raise _BudgetStop(status)
        counters["expanded"] += 1

        # TODO 2: build the children list as [f, child] pairs. Skip children on path_states and deadlocked pushes.
        #         Each child's f = max(child.g + h(child.state), node_f).
        children = []
        for action, next_state, cost in problem.successors(node.state):
            if next_state in path_states:
                continue
            if deadlock is not None and _is_push(node.state, action, next_state) and deadlock(next_state):
                continue

            child = node.child(next_state, action, cost)
            child_f = max(child.g + h(child.state), node_f)
            children.append([child_f, child])
            counters["generated"] += 1
            counters["depth"] = max(counters["depth"], child.depth)

        # TODO 3: if there are no children, return None, math.inf
        if not children:
            return None, math.inf

        # TODO 4: loop: sort by f; best = first; if best f > f_limit return None, best f.
        while True:
            children.sort(key=lambda pair: pair[0])
            best_f, best_node = children[0]
            if best_f == math.inf:
                return None, math.inf
            if best_f > f_limit:
                return None, best_f

            # TODO 5: alt = second best f (math.inf if only one child).
            alt_f = children[1][0] if len(children) > 1 else math.inf

            # TODO 6: add best state to path_states, recurse(best, best_f, min(f_limit, alt)), remove it again.
            path_states.add(best_node.state)
            try:
                goal_node, backed_up_f = recurse(best_node, best_f, min(f_limit, alt_f))
            finally:
                path_states.discard(best_node.state)

            # TODO 7: WRITE BACK the returned f into best's entry. If a goal came back, return it.
            children[0][0] = backed_up_f
            if goal_node is not None:
                return goal_node, backed_up_f

    start = Node(problem.initial_state)
    path_states.add(start.state)
    try:
        goal, _ = recurse(start, h(start.state), math.inf)
    except _BudgetStop as stop:
        return SearchResult.failure(
            stop.status,
            counters["expanded"],
            counters["generated"],
            counters["depth"],
        )
    finally:
        path_states.discard(start.state)

    # TODO 8: return success(goal, ...) if goal is not None, otherwise failure(config.STATUS_NO_SOLUTION, ...).
    if goal is not None:
        return SearchResult.success(
            goal,
            counters["expanded"],
            counters["generated"],
            counters["depth"],
        )
    return SearchResult.failure(
        config.STATUS_NO_SOLUTION,
        counters["expanded"],
        counters["generated"],
        counters["depth"],
    )