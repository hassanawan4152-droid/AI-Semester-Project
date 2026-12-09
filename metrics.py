import csv
import multiprocessing
import os
import queue as queue_module
import time
import tracemalloc
import traceback
from dataclasses import asdict, dataclass
from typing import Optional

import config
from level_loader import load_level
from problem import SokobanProblem
from search.base import SearchBudget


# One benchmark row: what was run and everything that was measured.
@dataclass
class RunRecord:
    level: str = ""
    tier: str = ""
    boxes: int = 0
    algorithm: str = ""
    heuristic: str = config.NO_HEURISTIC
    deadlock: bool = False
    status: str = ""
    nodes_expanded: Optional[int] = None
    nodes_generated: Optional[int] = None
    max_frontier: Optional[int] = None
    runtime_s: Optional[float] = None
    setup_s: Optional[float] = None
    memory_peak_kb: Optional[float] = None
    solution_moves: Optional[int] = None
    solution_pushes: Optional[int] = None
    solution_cost: Optional[int] = None
    note: str = ""
    actions: str = ""

    @property
    def solved(self) -> bool:
        return self.status == config.STATUS_SOLVED

    # Row for the CSV file, the action string is left out to keep the file small.
    def to_row(self) -> dict:
        row = asdict(self)
        row.pop("actions")
        return row


CSV_FIELDS = [f for f in RunRecord.__dataclass_fields__ if f != "actions"]


# Appends one record to the CSV file and writes the header if the file is new.
def append_record(path: str, record: RunRecord) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    is_new = not os.path.isfile(path) or os.path.getsize(path) == 0
    with open(path, "a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        if is_new:
            writer.writeheader()
        writer.writerow(record.to_row())


# Reads the (level, algorithm, heuristic, deadlock) keys already stored, used for resuming a benchmark.
def read_done_keys(path: str) -> set:
    done = set()
    if not os.path.isfile(path):
        return done
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            done.add((row["level"], row["algorithm"], row["heuristic"], row["deadlock"] == "True"))
    return done


# Runs the search once in this process and measures everything except peak memory.
def _execute_once(level, algorithm, algorithm_name, heuristic_name, use_deadlock, time_limit, node_limit) -> RunRecord:
    import deadlock as deadlock_module
    import heuristics as heuristics_module

    problem = SokobanProblem(level)
    record = RunRecord(
        level=level.name,
        tier=level.tier,
        boxes=level.num_boxes,
        algorithm=algorithm_name,
        heuristic=heuristic_name,
        deadlock=use_deadlock,
    )
    heuristic = None
    checker = None
    setup_start = time.perf_counter()
    try:
        if heuristic_name != config.NO_HEURISTIC:
            heuristic = heuristics_module.build_heuristic(heuristic_name, problem)
        if use_deadlock:
            checker = deadlock_module.build_deadlock_checker(problem)
    except NotImplementedError as error:
        record.status = config.STATUS_NOT_IMPLEMENTED
        record.note = str(error)
        return record
    except Exception as error:
        record.status = config.STATUS_ERROR
        record.note = f"setup failed: {error!r}"
        return record
    record.setup_s = time.perf_counter() - setup_start

    budget = SearchBudget(time_limit, node_limit)
    budget.start()
    run_start = time.perf_counter()
    try:
        result = algorithm(problem, heuristic=heuristic, deadlock=checker, budget=budget)
    except NotImplementedError as error:
        record.status = config.STATUS_NOT_IMPLEMENTED
        record.note = str(error)
        return record
    except MemoryError:
        record.status = config.STATUS_MEMORY_LIMIT
        record.runtime_s = time.perf_counter() - run_start
        return record
    except Exception:
        record.status = config.STATUS_ERROR
        record.note = traceback.format_exc().strip().splitlines()[-1]
        return record
    record.runtime_s = time.perf_counter() - run_start

    if result is None:
        record.status = config.STATUS_ERROR
        record.note = "the algorithm returned None instead of a SearchResult"
        return record

    record.status = result.status
    record.nodes_expanded = result.nodes_expanded
    record.nodes_generated = result.nodes_generated
    record.max_frontier = result.max_frontier
    record.note = result.note
    if result.status == config.STATUS_SOLVED:
        valid, message = problem.validate_solution(result.actions)
        if not valid:
            record.status = config.STATUS_INVALID
            record.note = message
            return record
        moves, pushes, cost = problem.solution_stats(result.actions)
        record.solution_moves = moves
        record.solution_pushes = pushes
        record.solution_cost = cost
        record.actions = result.actions
    return record


# Repeats the same search under tracemalloc and returns the peak memory in KB, or None if it did not finish.
def _measure_memory(level, algorithm, algorithm_name, heuristic_name, use_deadlock, time_limit, node_limit):
    tracemalloc.start()
    try:
        record = _execute_once(level, algorithm, algorithm_name, heuristic_name, use_deadlock, time_limit, node_limit)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    return peak / 1024.0 if record.solved else None


# Caps the address space of the worker process where the operating system supports it.
def _apply_memory_cap():
    try:
        import resource

        limit = config.MEMORY_LIMIT_MB * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    except (ImportError, ValueError, OSError):
        pass


# Worker process: runs the timed pass, reports it, then runs the memory pass and reports that.
def _worker(out_queue, level_ref, algorithm_name, heuristic_name, use_deadlock, time_limit, node_limit, measure_memory):
    _apply_memory_cap()
    try:
        from search import ALGORITHMS

        level = load_level(level_ref)
        algorithm = ALGORITHMS[algorithm_name]
        record = _execute_once(level, algorithm, algorithm_name, heuristic_name, use_deadlock, time_limit, node_limit)
        out_queue.put(("main", asdict(record)))
        if measure_memory and record.solved:
            peak = _measure_memory(level, algorithm, algorithm_name, heuristic_name, use_deadlock,
                                   time_limit * 2, node_limit)
            out_queue.put(("memory", peak))
    except BaseException as error:
        out_queue.put(("crash", repr(error)))


# Builds a record for a run that never reported back (killed or crashed).
def _empty_record(level, algorithm_name, heuristic_name, use_deadlock, status, note, runtime=None):
    return RunRecord(level=level.name, tier=level.tier, boxes=level.num_boxes, algorithm=algorithm_name,
                     heuristic=heuristic_name, deadlock=use_deadlock, status=status, note=note, runtime_s=runtime)


# Runs one algorithm on one level in a separate process so a stuck search can be killed.
def _run_isolated(level, level_ref, algorithm_name, heuristic_name, use_deadlock, time_limit, node_limit,
                  measure_memory, cancel_event):
    context = multiprocessing.get_context("spawn")
    out_queue = context.Queue()
    process = context.Process(
        target=_worker,
        args=(out_queue, level_ref, algorithm_name, heuristic_name, use_deadlock, time_limit, node_limit, measure_memory),
        daemon=True,
    )
    started = time.perf_counter()
    process.start()
    main_deadline = started + time_limit + config.HARD_KILL_GRACE_S + 3
    record = None
    memory_deadline = None
    memory_value = None
    outcome = None
    try:
        while True:
            if cancel_event is not None and cancel_event.is_set():
                outcome = "cancelled"
                break
            now = time.perf_counter()
            if record is None and now > main_deadline:
                outcome = "killed"
                break
            if record is not None and memory_deadline is not None and now > memory_deadline:
                break
            try:
                kind, payload = out_queue.get(timeout=0.05)
            except queue_module.Empty:
                if not process.is_alive() and out_queue.empty():
                    if record is None:
                        outcome = "died"
                    break
                continue
            if kind == "main":
                record = RunRecord(**payload)
                if not (measure_memory and record.solved):
                    break
                memory_deadline = time.perf_counter() + time_limit * 2 + config.HARD_KILL_GRACE_S + 3
            elif kind == "memory":
                memory_value = payload
                break
            elif kind == "crash":
                outcome = "crash:" + str(payload)
                break
    finally:
        if process.is_alive():
            process.kill()
        process.join(timeout=2)
    elapsed = time.perf_counter() - started
    if record is None:
        if outcome == "cancelled":
            return _empty_record(level, algorithm_name, heuristic_name, use_deadlock, config.STATUS_CANCELLED,
                                 "cancelled by the user", elapsed)
        if outcome == "killed":
            return _empty_record(level, algorithm_name, heuristic_name, use_deadlock, config.STATUS_TIMEOUT,
                                 "killed: the algorithm did not stop at the time limit", elapsed)
        if outcome and outcome.startswith("crash:"):
            return _empty_record(level, algorithm_name, heuristic_name, use_deadlock, config.STATUS_ERROR,
                                 outcome[6:], elapsed)
        return _empty_record(level, algorithm_name, heuristic_name, use_deadlock, config.STATUS_ERROR,
                             "the worker process ended without a result (crash or out of memory)", elapsed)
    record.memory_peak_kb = memory_value
    return record


# Main entry point: runs one search and returns a RunRecord.
# level is a level name or path, algorithm is a name from config.ALGORITHM_NAMES (or a function when isolate=False).
def run_search(level, algorithm, heuristic_name=config.NO_HEURISTIC, use_deadlock=True, time_limit=None,
               node_limit=config.NODE_LIMIT, measure_memory=True, isolate=True, cancel_event=None) -> RunRecord:
    level_obj = load_level(level)
    if time_limit is None:
        time_limit = config.TIME_LIMITS.get(level_obj.tier, config.TIME_LIMITS["custom"])
    if callable(algorithm):
        if isolate:
            raise ValueError("a function can only be used with isolate=False")
        algorithm_name, algorithm_fn = getattr(algorithm, "__name__", "custom"), algorithm
    else:
        algorithm_name, algorithm_fn = algorithm, None

    if isolate:
        return _run_isolated(level_obj, level_obj.path or level, algorithm_name, heuristic_name, use_deadlock,
                             time_limit, node_limit, measure_memory, cancel_event)

    if algorithm_fn is None:
        from search import ALGORITHMS

        algorithm_fn = ALGORITHMS[algorithm_name]
    record = _execute_once(level_obj, algorithm_fn, algorithm_name, heuristic_name, use_deadlock, time_limit, node_limit)
    if measure_memory and record.solved:
        record.memory_peak_kb = _measure_memory(level_obj, algorithm_fn, algorithm_name, heuristic_name,
                                                use_deadlock, time_limit * 2, node_limit)
    return record
