from search.base import SearchBudget, SearchResult
from collections import deque
import heapq

# Uniform-cost search: expands the node with the lowest path cost g(n) using a priority queue.
def ucs_search(problem, heuristic=None, deadlock=None, budget: SearchBudget = None) -> SearchResult:
    # TODO: implement UCS here, use problem.step_cost() for the cost of each move.
    visited=set()
    dq=deque()
    frontier = []
    
    path_cost = {}
    p = {}

    initial_st = problem.initial_state

    path_cost[initial_st] = 0

    heapq.heappush(frontier, (0, initial_st))

    while frontier:
        cost, curr_state = heapq.heappop(frontier)
        if cost > path_cost[curr_state]:
            continue

        if curr_state in visited:
            continue

        visited.add(curr_state)

        if problem.is_goal(curr_state):
            return curr_state

        for next_state in problem.get_successors(curr_state):

            if next_state in visited:
                continue
            new_cost = cost + 1

            if next not in path_cost or new_cost < path_cost[next_state]:

                path_cost[next] = new_cost
                p[next] = curr_state

                heapq.heappush(frontier,(new_cost, next))

    return None


    raise NotImplementedError("UCS is not implemented yet")
