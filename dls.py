import config
from search.base import Node, SearchBudget, SearchResult, ensure_budget


# Core of depth-limited search, also used by IDS. expanded_before lets IDS count nodes over all iterations.
def depth_limited_search(problem, deadlock, budget, depth_limit, expanded_before=0) -> SearchResult:
    budget = ensure_budget(budget)
    root = Node(problem.initial_state)
    if problem.is_goal(root.state):
        return SearchResult.success(root, 0, 0, 1)

    best_depth = {root.state: 0}
    stack = [root]
    expanded = 0
    generated = 0
    max_frontier = 1
    cutoff = False

    while stack:
        status = budget.exceeded(expanded_before + expanded)
        if status:
            return SearchResult.failure(status, expanded, generated, max_frontier)

        node = stack.pop()
        if best_depth[node.state] < node.depth:
            continue
        expanded += 1

        for action in problem.get_actions(node.state):
            state = problem.result(node.state, action)
            depth = node.depth + 1
            if deadlock is not None and deadlock(state):
                continue
            if best_depth.get(state, depth + 1) <= depth:
                continue
            if depth > depth_limit:
                cutoff = True
                continue
            best_depth[state] = depth
            generated += 1
            child = node.child(state, action, problem.step_cost(node.state, action))
            if problem.is_goal(state):
                return SearchResult.success(child, expanded, generated, max_frontier)
            stack.append(child)

        max_frontier = max(max_frontier, len(stack))

    if cutoff:
        return SearchResult.failure(config.STATUS_CUTOFF, expanded, generated, max_frontier,
                                    note=f"depth limit {depth_limit} reached")
    return SearchResult.failure(config.STATUS_NO_SOLUTION, expanded, generated, max_frontier)


def dls_search(problem, heuristic=None, deadlock=None, budget: SearchBudget = None,
               depth_limit: int = config.DLS_DEPTH_LIMIT) -> SearchResult:
    return depth_limited_search(problem, deadlock, budget, depth_limit)