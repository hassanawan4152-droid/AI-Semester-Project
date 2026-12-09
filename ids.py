import config
from search.base import SearchBudget, SearchResult, ensure_budget
from search.dls import depth_limited_search


# Iterative deepening search: runs depth-limited search with limits 0, 1, 2, ... until it finds a solution.
def ids_search(problem, heuristic=None, deadlock=None, budget: SearchBudget = None,
               max_depth: int = config.IDS_MAX_DEPTH) -> SearchResult:
    budget = ensure_budget(budget)
    total_expanded = 0
    total_generated = 0
    max_frontier = 0

    for limit in range(max_depth + 1):
        result = depth_limited_search(problem, deadlock, budget, limit, total_expanded)

        total_expanded += result.nodes_expanded
        total_generated += result.nodes_generated
        max_frontier = max(max_frontier, result.max_frontier)

        if result.status != config.STATUS_CUTOFF:
            result.nodes_expanded = total_expanded
            result.nodes_generated = total_generated
            result.max_frontier = max_frontier
            return result

    return SearchResult.failure(config.STATUS_CUTOFF, total_expanded, total_generated, max_frontier,
                                note=f"no solution up to depth {max_depth}")