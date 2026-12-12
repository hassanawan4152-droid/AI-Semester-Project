import heapq
import itertools
import math

import config
from search.base import Node, SearchBudget, SearchResult, ensure_budget


# Greedy best-first search: expands the node with the lowest heuristic value h(n) only.
def gbfs_search(problem, heuristic=None, deadlock=None, budget: SearchBudget = None) -> SearchResult:
    budget = ensure_budget(budget)
    h = heuristic if heuristic is not None else (lambda state: 0)

    start = Node(problem.initial_state)
    if problem.is_goal(start.state):
        return SearchResult.success(start, 0, 0, 1)

    counter = itertools.count()
    frontier = [(h(start.state), next(counter), start)]
    visited = {start.state}
    expanded = 0
    generated = 0
    max_frontier = 1

    while frontier:
        status = budget.exceeded(expanded)
        if status:
            return SearchResult.failure(status, expanded, generated, max_frontier)

        _, _, node = heapq.heappop(frontier)
        expanded += 1

        for action, next_state, cost in problem.successors(node.state):
            if next_state in visited:
                continue
            if deadlock is not None and problem.is_push(node.state, action) and deadlock(next_state):
                continue
            value = h(next_state)
            if value == math.inf:
                continue
            visited.add(next_state)
            generated += 1
            child = node.child(next_state, action, cost)
            if problem.is_goal(next_state):
                return SearchResult.success(child, expanded, generated, max_frontier)
            heapq.heappush(frontier, (value, next(counter), child))

        max_frontier = max(max_frontier, len(frontier))

    return SearchResult.failure(config.STATUS_NO_SOLUTION, expanded, generated, max_frontier)
