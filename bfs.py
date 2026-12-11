from search.base import SearchBudget, SearchResult
import queue
from collections import deque

# Breadth-first search: expands the shallowest node first using a FIFO queue.
def bfs_search(problem, heuristic=None, deadlock=None, budget: SearchBudget = None) -> SearchResult:
    # TODO: implement BFS here (heuristic is unused, deadlock may be None).
    player_pos=[]
    q=deque()
    initial_st=problem.initial_state

    visited=set()
    q.push(initial_st)
    visited.add(initial_st)

    while not q.empty():
        curr_state=q.popleft()
        if problem.is_goal(curr_state):
            return curr_state

        for next in problem.successor(curr_state):
            if next not in visited[curr_state]:
                visited.add(next)
                q.append(next)

    raise NotImplementedError("BFS is not implemented yet")
