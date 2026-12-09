import math

import config
from search.base import Node, SearchResult, ensure_budget


def idastar_search(problem, heuristic=None, deadlock=None, budget=None):
    budget = ensure_budget(budget)
    h = heuristic if heuristic is not None else (lambda state: 0)
    start = Node(problem.initial_state)
    expanded = generated = max_depth = 0

    threshold = h(start.state)
    while True:
        next_threshold = math.inf
        path_states = {start.state}
        stack = [(start, iter(problem.successors(start.state)))]
        max_depth = max(max_depth, len(stack) - 1)

        while stack:
            node, children = stack[-1]
            step = next(children, None)

            # TODO 1: if step is None, this node is finished. Pop it from the stack and remove its state from path_states, then continue.
            if step is None:
                finished_node, _ = stack.pop()
                path_states.discard(finished_node.state)
                continue

            # TODO 2: unpack (action, next_state, cost). Skip if next_state is already in path_states.
            action, next_state, cost = step
            if next_state in path_states:
                continue

            # TODO 3: skip if deadlock is on, the action is a push, and deadlock(next_state) is True.
            is_push = (
                problem.is_push(node.state, action)
                if hasattr(problem, "is_push")
                else (
                    getattr(action, "is_push", False)
                    or (isinstance(action, str) and action.isupper())
                    or next_state.boxes != node.state.boxes
                )
            )
            if deadlock is not None and is_push and deadlock(next_state):
                continue

            # TODO 4: build the child, compute f = child.g + h(next_state), count generated.
            child = node.child(next_state, action, cost)
            f = child.g + h(next_state)
            generated += 1

            # TODO 5: if f > threshold, update next_threshold = min(next_threshold, f) and continue.
            if f > threshold:
                next_threshold = min(next_threshold, f)
                continue

            # TODO 6: if problem.is_goal(next_state), return SearchResult.success(child, expanded, generated, max_depth).
            if problem.is_goal(next_state):
                return SearchResult.success(child, expanded, generated, max_depth)

            status = budget.exceeded(expanded)
            if status:
                return SearchResult.failure(status, expanded, generated, max_depth)
            expanded += 1

            # TODO 7: add next_state to path_states, push (child, iter(problem.successors(next_state))) on the stack, update max_depth.
            path_states.add(next_state)
            stack.append((child, iter(problem.successors(next_state))))
            max_depth = max(max_depth, len(stack) - 1)

        # TODO 8: if next_threshold is still math.inf, return SearchResult.failure(config.STATUS_NO_SOLUTION, ...).
        if next_threshold == math.inf:
            return SearchResult.failure(
                config.STATUS_NO_SOLUTION, expanded, generated, max_depth
            )

        # TODO 9: otherwise set threshold = next_threshold and run the next pass.
        threshold = next_threshold