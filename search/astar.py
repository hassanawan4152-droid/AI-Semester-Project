import heapq
import itertools

import config
from search.base import Node, SearchResult, ensure_budget


def astar_search(problem, heuristic=None, deadlock=None, budget=None):
    budget = ensure_budget(budget)
    h = heuristic if heuristic is not None else (lambda state: 0)

    start = Node(problem.initial_state)
    counter = itertools.count()
    open_heap = []          # entries: (f, tie_breaker, node)
    best_g = {}             # state -> cheapest g found so far
    expanded = generated = 0

    # TODO 1: put the start node into open_heap and best_g.
    best_g[start.state] = start.g
    heapq.heappush(open_heap, (start.g + h(start.state), next(counter), start))
    max_frontier = len(open_heap)

    while open_heap:
        f, _, node = heapq.heappop(open_heap)

        # TODO 2: skip this entry if it is stale (a cheaper g is already stored for node.state).
        if node.g > best_g.get(node.state, float("inf")):
            continue

        # TODO 3: goal test on pop. If solved, return SearchResult.success(node, expanded, generated, max_frontier).
        if problem.is_goal(node.state):
            return SearchResult.success(node, expanded, generated, max_frontier)

        status = budget.exceeded(expanded)
        if status:
            return SearchResult.failure(status, expanded, generated, max_frontier)
        expanded += 1

        for action, next_state, cost in problem.successors(node.state):
            # TODO 4: if deadlock is on and this action is a push, skip the child when deadlock(next_state) is True.
            is_push = problem.is_push(node.state, action) if hasattr(problem, "is_push") else (
                getattr(action, "is_push", False)
                or (isinstance(action, str) and action.isupper())
                or next_state.boxes != node.state.boxes
            )
            if deadlock is not None and is_push and deadlock(next_state):
                continue

            # TODO 5: compute g2 and skip the child if best_g already has an equal or cheaper g for next_state.
            g2 = node.g + cost
            if g2 >= best_g.get(next_state, float("inf")):
                continue

            # TODO 6: record best_g, build the child with node.child(...), push (g2 + h(next_state), next(counter), child), count generated.
            best_g[next_state] = g2
            child = node.child(next_state, action, cost)
            heapq.heappush(open_heap, (g2 + h(next_state), next(counter), child))
            generated += 1

        max_frontier = max(max_frontier, len(open_heap))

    return SearchResult.failure(config.STATUS_NO_SOLUTION, expanded, generated, max_frontier)