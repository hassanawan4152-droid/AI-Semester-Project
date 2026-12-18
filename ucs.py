import heapq
import itertools

import config
from search.base import Node, SearchBudget, SearchResult, ensure_budget


# Uniform-cost search: expands the node with the lowest path cost g(n) using a priority queue.
def ucs_search(problem, heuristic=None, deadlock=None, budget: SearchBudget = None) -> SearchResult:
    budget = ensure_budget(budget)
    start = Node(problem.initial_state)

    counter = itertools.count()
    frontier = [(0, next(counter), start)]
    best_g = {start.state: 0}
    expanded = 0
    generated = 0
    max_frontier = 1

    while frontier:
        g, _, node = heapq.heappop(frontier)

        if g > best_g[node.state]:
            continue

        if problem.is_goal(node.state):
            return SearchResult.success(node, expanded, generated, max_frontier)

        status = budget.exceeded(expanded)
        if status:
            return SearchResult.failure(status, expanded, generated, max_frontier)
        expanded += 1

        for action, next_state, cost in problem.successors(node.state):
            if deadlock is not None and problem.is_push(node.state, action) and deadlock(next_state):
                continue
            new_g = g + cost
            if new_g < best_g.get(next_state, float("inf")):
                best_g[next_state] = new_g
                generated += 1
                heapq.heappush(frontier, (new_g, next(counter), node.child(next_state, action, cost)))

        max_frontier = max(max_frontier, len(frontier))

    return SearchResult.failure(config.STATUS_NO_SOLUTION, expanded, generated, max_frontier)