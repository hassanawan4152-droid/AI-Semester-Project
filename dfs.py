import config
from search.base import Node, SearchBudget, SearchResult, ensure_budget


# Depth-first search: expands the deepest node first using a stack and a visited set.
def dfs_search(problem, heuristic=None, deadlock=None, budget: SearchBudget = None) -> SearchResult:
    budget = ensure_budget(budget)
    root = Node(problem.initial_state)
    if problem.is_goal(root.state):
        return SearchResult.success(root, 0, 0, 1)

    stack = [root]
    visited = {root.state}
    expanded = 0
    generated = 0
    max_frontier = 1

    while stack:
        status = budget.exceeded(expanded)
        if status:
            return SearchResult.failure(status, expanded, generated, max_frontier)

        node = stack.pop()
        expanded += 1

        for action in problem.get_actions(node.state):
            state = problem.result(node.state, action)
            if state in visited:
                continue
            if deadlock is not None and deadlock(state):
                continue
            visited.add(state)
            generated += 1
            child = node.child(state, action, problem.step_cost(node.state, action))
            if problem.is_goal(state):
                return SearchResult.success(child, expanded, generated, max_frontier)
            stack.append(child)

        max_frontier = max(max_frontier, len(stack))

    return SearchResult.failure(config.STATUS_NO_SOLUTION, expanded, generated, max_frontier)