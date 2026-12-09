import config
from search.base import SearchBudget, SearchResult


# Depth-limited search: DFS that stops going deeper at depth_limit and reports a cutoff.
def dls_search(problem, heuristic=None, deadlock=None, budget: SearchBudget = None,
               depth_limit: int = config.DLS_DEPTH_LIMIT) -> SearchResult:
    # TODO: implement DLS here and return status "cutoff" when the limit was hit.
    raise NotImplementedError("DLS is not implemented yet")
