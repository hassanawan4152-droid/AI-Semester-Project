import config
from search.base import SearchBudget, SearchResult


# Iterative deepening search: runs depth-limited search with limits 0, 1, 2, ... until it finds a solution.
def ids_search(problem, heuristic=None, deadlock=None, budget: SearchBudget = None,
               max_depth: int = config.IDS_MAX_DEPTH) -> SearchResult:
    # TODO: implement IDS here, it can call dls_search in a loop.
    raise NotImplementedError("IDS is not implemented yet")
