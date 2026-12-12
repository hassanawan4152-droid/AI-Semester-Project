from search.base import SearchBudget, SearchResult


# Greedy best-first search: expands the node with the lowest heuristic value h(n) only.
def gbfs_search(problem, heuristic=None, deadlock=None, budget: SearchBudget = None) -> SearchResult:
    # TODO: implement GBFS here, heuristic(state) returns the estimate for a state.
    raise NotImplementedError("GBFS is not implemented yet")
