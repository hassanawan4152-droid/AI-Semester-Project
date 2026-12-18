from search.base import SearchBudget, SearchResult
import heapq


# Greedy best-first search: expands the node with the lowest heuristic value h(n) only.
def gbfs_search(problem, heuristic=None, deadlock=None, budget: SearchBudget = None) -> SearchResult:
    # TODO: implement GBFS here, heuristic(state) returns the estimate for a state.
    initial_st=problem.initial_state

    priority_queue=[]

    heapq.heappush(priority_queue,(heuristic(initial_st),initial_st))

    visit=set()

    while priority_queue:
        heur,curr=heapq.heappop(priority_queue)


        if curr not in visit:
            visit.add(curr)
        else:
            continue

        if problem.is_goal(curr):
            return curr

        for n in problem.get_neighbors(curr):
            if n in visit:
                continue

            if deadlock and deadlock(n):
                continue

            heapq.heappush(priority_queue,(heuristic(n),n))

    return None



    raise NotImplementedError("GBFS is not implemented yet")
