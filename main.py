import argparse
import sys

import config
from level_loader import LevelError, list_levels, load_level


# Prints every level with its tier, size and box count and checks that each file is valid.
def command_levels(args):
    infos = list_levels()
    if not infos:
        print("No level files found in", config.LEVELS_DIR)
        return 1
    bad = 0
    print(f"{'level':12s} {'tier':8s} {'grid':8s} boxes")
    for info in infos:
        try:
            level = load_level(info.path)
            print(f"{level.name:12s} {level.tier:8s} {level.rows}x{level.cols:<6d} {level.num_boxes}")
        except LevelError as error:
            bad += 1
            print(f"{info.name:12s} INVALID: {error}")
    print(f"{len(infos) - bad} valid level(s), {bad} invalid")
    return 1 if bad else 0


# Runs one algorithm on one level and prints the measurements.
def command_solve(args):
    from metrics import run_search

    record = run_search(args.level, args.algorithm, args.heuristic if args.algorithm in config.INFORMED
                        else config.NO_HEURISTIC, args.deadlock == "on", time_limit=args.time_limit,
                        measure_memory=not args.no_memory)
    for field in ("level", "tier", "boxes", "algorithm", "heuristic", "deadlock", "status", "nodes_expanded",
                  "nodes_generated", "max_frontier", "runtime_s", "setup_s", "memory_peak_kb", "solution_moves",
                  "solution_pushes", "solution_cost", "note"):
        print(f"{field:16s} {getattr(record, field)}")
    if args.show and record.solved:
        print("actions         ", record.actions)
    return 0 if record.solved else 1


def command_gui(args):
    from gui.game_window import GameWindow

    GameWindow(start_level=args.level).run()
    return 0


def command_benchmark(args):
    import benchmark

    benchmark.run_benchmark(args)
    return 0


def command_plots(args):
    import plots

    written = plots.make_all(args.csv, args.out, args.deadlock, args.heuristic)
    for path in written:
        print("wrote", path)
    return 0


def build_parser():
    parser = argparse.ArgumentParser(description="Sokoban AI solver: game, benchmark and charts")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("levels", help="list and validate all level files").set_defaults(func=command_levels)

    gui = sub.add_parser("gui", help="open the game window")
    gui.add_argument("--level", help="start directly in this level, for example easy_01")
    gui.set_defaults(func=command_gui)

    solve = sub.add_parser("solve", help="run one algorithm on one level")
    solve.add_argument("--level", required=True)
    solve.add_argument("--algorithm", required=True, choices=config.ALGORITHM_NAMES)
    solve.add_argument("--heuristic", default=config.DEFAULT_HEURISTIC, choices=config.HEURISTIC_NAMES)
    solve.add_argument("--deadlock", choices=("on", "off"), default="on")
    solve.add_argument("--time-limit", type=float)
    solve.add_argument("--no-memory", action="store_true")
    solve.add_argument("--show", action="store_true", help="print the action string of the solution")
    solve.set_defaults(func=command_solve)

    import benchmark

    bench = sub.add_parser("benchmark", help="run all algorithms on the levels and save a CSV file")
    benchmark.add_arguments(bench)
    bench.set_defaults(func=command_benchmark)

    plot = sub.add_parser("plots", help="make charts and tables from the CSV file")
    plot.add_argument("--csv", default=config.DEFAULT_RESULTS_CSV)
    plot.add_argument("--out", default=config.RESULTS_DIR)
    plot.add_argument("--deadlock", choices=("on", "off"), default="on")
    plot.add_argument("--heuristic", choices=config.HEURISTIC_NAMES, help="heuristic shown for informed algorithms")
    plot.set_defaults(func=command_plots)
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    if not getattr(args, "func", None):
        args = parser.parse_args(["gui"])
    return args.func(args)


# The guard is required because the benchmark starts worker processes with the spawn method.
if __name__ == "__main__":
    sys.exit(main())