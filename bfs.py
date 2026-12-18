from collections import deque

import config
from search.base import Node, SearchBudget, SearchResult, ensure_budget


# Breadth-first search: expands the shallowest node first using a FIFO queue.
def bfs_search(problem, heuristic=None, deadlock=None, budget: SearchBudget = None) -> SearchResult:
    budget = ensure_budget(budget)
    start = Node(problem.initial_state)
    if problem.is_goal(start.state):
        return SearchResult.success(start, 0, 0, 1)

    queue = deque([start])
    visited = {start.state}
    expanded = 0
    generated = 0
    max_frontier = 1

    while queue:
        status = budget.exceeded(expanded)
        if status:
            return SearchResult.failure(status, expanded, generated, max_frontier)

        node = queue.popleft()
        expanded += 1

        for action, next_state, cost in problem.successors(node.state):
            if next_state in visited:
                continue
            if deadlock is not None and problem.is_push(node.state, action) and deadlock(next_state):
                continue
            visited.add(next_state)
            generated += 1
            child = node.child(next_state, action, cost)
            if problem.is_goal(next_state):
                return SearchResult.success(child, expanded, generated, max_frontier)
            queue.append(child)

        max_frontier = max(max_frontier, len(queue))

    return SearchResult.failure(config.STATUS_NO_SOLUTION, expanded, generated, max_frontier)