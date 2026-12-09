import csv
import math
import os
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch

import config
from level_loader import list_levels, load_level

UNINFORMED_COLOR = "#4C78A8"
INFORMED_COLOR = "#F58518"
NUMERIC = {
    "boxes": int, "nodes_expanded": int, "nodes_generated": int, "max_frontier": int,
    "runtime_s": float, "setup_s": float, "memory_peak_kb": float,
    "solution_moves": int, "solution_pushes": int, "solution_cost": int,
}


# Reads the results CSV and converts the numeric columns, empty cells become None.
def load_results(path: str):
    rows = []
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            for key, cast in NUMERIC.items():
                value = row.get(key, "")
                row[key] = cast(float(value)) if value not in ("", None) else None
            row["deadlock"] = row["deadlock"] == "True"
            rows.append(row)
    return rows


# Picks the informed heuristic with the most solved runs, used when no heuristic is chosen explicitly.
def _auto_heuristic(rows):
    solved = defaultdict(int)
    for row in rows:
        if row["heuristic"] != config.NO_HEURISTIC and row["status"] == config.STATUS_SOLVED:
            solved[row["heuristic"]] += 1
    if solved:
        return max(solved, key=solved.get)
    names = {r["heuristic"] for r in rows if r["heuristic"] != config.NO_HEURISTIC}
    return sorted(names)[0] if names else None


# Keeps the rows for one deadlock setting and one informed heuristic (uninformed rows have no heuristic).
def select_rows(rows, deadlock: bool, heuristic):
    chosen = []
    for row in rows:
        if row["deadlock"] != deadlock:
            continue
        if row["algorithm"] in config.INFORMED and row["heuristic"] != heuristic:
            continue
        chosen.append(row)
    return chosen


# Colours bars by algorithm family.
def _bar_color(algorithm: str) -> str:
    return INFORMED_COLOR if algorithm in config.INFORMED else UNINFORMED_COLOR


# Generic figure with one panel per tier and one bar per algorithm.
def _bar_by_tier(rows, value_of, ylabel, title, path, log=False):
    tiers = [t for t in config.TIERS if any(r["tier"] == t for r in rows)]
    if not tiers:
        return None
    fig, axes = plt.subplots(1, len(tiers), figsize=(5.2 * len(tiers), 4.8), squeeze=False)
    for ax, tier in zip(axes[0], tiers):
        tier_rows = [r for r in rows if r["tier"] == tier]
        levels_in_tier = {r["level"] for r in tier_rows}
        means, counts = [], []
        for algorithm in config.ALGORITHM_NAMES:
            solved = [r for r in tier_rows if r["algorithm"] == algorithm and r["status"] == config.STATUS_SOLVED]
            values = [value_of(r) for r in solved if value_of(r) is not None]
            means.append(sum(values) / len(values) if values else None)
            counts.append(f"{len(solved)}/{len(levels_in_tier)}")
        ax.set_title(tier.capitalize())
        ax.set_xticks(range(len(means)))
        ax.set_xticklabels(config.ALGORITHM_NAMES, rotation=45, ha="right")
        present = [m for m in means if m is not None]
        if not present:
            ax.text(0.5, 0.5, "no solved runs", transform=ax.transAxes, ha="center", va="center", color="gray")
            ax.set_yticks([])
            continue
        use_log = log and all(m > 0 for m in present)
        floor = min(present) / 3 if use_log else 0
        top = max(present) * (3 if use_log else 1.15)
        for i, (mean, label, algorithm) in enumerate(zip(means, counts, config.ALGORITHM_NAMES)):
            if mean is not None:
                ax.bar(i, mean - floor, bottom=floor, color=_bar_color(algorithm))
            y = mean if mean is not None else floor
            ax.annotate(label, (i, y), ha="center", va="bottom", fontsize=8, xytext=(0, 2), textcoords="offset points")
        if use_log:
            ax.set_yscale("log")
        if top <= floor:
            top = floor + 1
        ax.set_ylim(floor, top)
        ax.set_ylabel(ylabel)
        ax.grid(axis="y", alpha=0.3)
    fig.suptitle(title + "\n(labels show solved levels / levels in tier, bars show the mean over solved levels)", fontsize=10)
    fig.legend(handles=[Patch(color=UNINFORMED_COLOR, label="Uninformed"), Patch(color=INFORMED_COLOR, label="Informed")],
               loc="lower center", ncol=2)
    fig.tight_layout(rect=(0, 0.06, 1, 0.9))
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


# Best known cost per level: the cheapest valid solution found by any configuration in the CSV.
def best_known(rows):
    best = {}
    for row in rows:
        if row["status"] == config.STATUS_SOLVED and row["solution_cost"] is not None:
            current = best.get(row["level"])
            if current is None or row["solution_cost"] < current["solution_cost"]:
                best[row["level"]] = row
    return best


# Chart of how far each algorithm's solution cost is above the best known cost.
def plot_optimality(rows, out_dir):
    best = best_known(rows)
    gaps = []
    for row in rows:
        if row["status"] == config.STATUS_SOLVED and row["level"] in best:
            ref = best[row["level"]]["solution_cost"]
            row = dict(row)
            row["gap"] = 100.0 * (row["solution_cost"] - ref) / ref
            gaps.append(row)
    return _bar_by_tier(gaps, lambda r: r["gap"], "mean cost above best known (%)",
                        "Solution optimality", os.path.join(out_dir, "optimality_gap.png"))


# Chart of nodes expanded without deadlock detection divided by nodes expanded with it.
def plot_deadlock_effect(all_rows, heuristic, out_dir):
    pairs = defaultdict(dict)
    for row in all_rows:
        if row["status"] != config.STATUS_SOLVED or not row["nodes_expanded"]:
            continue
        if row["algorithm"] in config.INFORMED and row["heuristic"] != heuristic:
            continue
        pairs[(row["level"], row["algorithm"])][row["deadlock"]] = row["nodes_expanded"]
    ratios = defaultdict(list)
    for (level, algorithm), modes in pairs.items():
        if True in modes and False in modes:
            ratios[algorithm].append(modes[False] / modes[True])
    if not ratios:
        return None
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    names = [a for a in config.ALGORITHM_NAMES if a in ratios]
    values = [math.exp(sum(math.log(v) for v in ratios[a]) / len(ratios[a])) for a in names]
    ax.bar(range(len(names)), values, color=[_bar_color(a) for a in names])
    ax.axhline(1.0, color="black", linewidth=1)
    ax.set_xticks(range(len(names)))
    ax.set_xticklabels(names)
    ax.set_ylabel("nodes without deadlock / nodes with deadlock")
    ax.set_title("Effect of deadlock detection (above 1 means it helps)")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    path = os.path.join(out_dir, "deadlock_effect.png")
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


STATUS_COLORS = {
    config.STATUS_SOLVED: "#4CC97E",
    config.STATUS_TIMEOUT: "#F0B446",
    config.STATUS_NODE_LIMIT: "#E58A3C",
    config.STATUS_MEMORY_LIMIT: "#D9663F",
    config.STATUS_NO_SOLUTION: "#9AA3B5",
    config.STATUS_CUTOFF: "#B7BECC",
    config.STATUS_INVALID: "#E05A5A",
    config.STATUS_ERROR: "#B03030",
    config.STATUS_NOT_IMPLEMENTED: "#555B6B",
    config.STATUS_CANCELLED: "#7A6FB0",
}


# Colour-coded table of the outcome of every algorithm on every level.
def plot_status_grid(rows, out_dir):
    levels = [i.name for i in list_levels() if any(r["level"] == i.name for r in rows)]
    labels = []
    cells = defaultdict(dict)
    for row in rows:
        label = row["algorithm"] if row["algorithm"] not in config.INFORMED else f"{row['algorithm']} ({row['heuristic']})"
        if label not in labels:
            labels.append(label)
        cells[label][row["level"]] = row["status"]
    order = {a: i for i, a in enumerate(config.ALGORITHM_NAMES)}
    labels.sort(key=lambda s: (order.get(s.split(" ")[0], 99), s))
    if not labels or not levels:
        return None
    statuses = list(STATUS_COLORS)
    code = {s: i + 1 for i, s in enumerate(statuses)}
    grid = [[code.get(cells[label].get(level), 0) for level in levels] for label in labels]
    cmap = ListedColormap(["#FFFFFF"] + [STATUS_COLORS[s] for s in statuses])
    fig, ax = plt.subplots(figsize=(1.0 + 0.62 * len(levels), 1.2 + 0.42 * len(labels)))
    ax.imshow(grid, cmap=cmap, vmin=0, vmax=len(statuses), aspect="auto")
    ax.set_xticks(range(len(levels)))
    ax.set_xticklabels(levels, rotation=60, ha="right", fontsize=8)
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_xticks([x - 0.5 for x in range(len(levels) + 1)], minor=True)
    ax.set_yticks([y - 0.5 for y in range(len(labels) + 1)], minor=True)
    ax.grid(which="minor", color="white", linewidth=1.5)
    ax.tick_params(which="minor", length=0)
    used = {s for row in cells.values() for s in row.values()}
    ax.legend(handles=[Patch(color=STATUS_COLORS[s], label=s) for s in statuses if s in used],
              loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=8)
    ax.set_title("Outcome of every run")
    fig.tight_layout()
    path = os.path.join(out_dir, "status_grid.png")
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


# Mean of a list, or None when the list is empty.
def _mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


# Summary table per tier, algorithm, heuristic and deadlock setting.
def write_summary_csv(rows, out_dir):
    best = best_known(rows)
    groups = defaultdict(list)
    for row in rows:
        groups[(row["tier"], row["algorithm"], row["heuristic"], row["deadlock"])].append(row)
    path = os.path.join(out_dir, "summary.csv")
    order = {t: i for i, t in enumerate(config.TIERS)}
    algo_order = {a: i for i, a in enumerate(config.ALGORITHM_NAMES)}
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["tier", "algorithm", "heuristic", "deadlock", "levels", "solved", "mean_nodes_expanded",
                         "mean_runtime_s", "mean_memory_kb", "mean_cost_gap_pct"])
        keys = sorted(groups, key=lambda k: (order.get(k[0], 99), algo_order.get(k[1], 99), k[2], k[3]))
        for key in keys:
            group = groups[key]
            solved = [r for r in group if r["status"] == config.STATUS_SOLVED]
            gaps = [100.0 * (r["solution_cost"] - best[r["level"]]["solution_cost"]) / best[r["level"]]["solution_cost"]
                    for r in solved if r["level"] in best and r["solution_cost"] is not None]
            writer.writerow([key[0], key[1], key[2], "on" if key[3] else "off", len(group), len(solved),
                             _round(_mean([r["nodes_expanded"] for r in solved])),
                             _round(_mean([r["runtime_s"] for r in solved]), 4),
                             _round(_mean([r["memory_peak_kb"] for r in solved])),
                             _round(_mean(gaps), 2)])
    return path


def _round(value, digits=1):
    return "" if value is None else round(value, digits)


# Table of all levels with size, box count and the best known solution, ready for the report.
def write_levels_table(rows, out_dir):
    best = best_known(rows)
    path = os.path.join(out_dir, "levels_table.csv")
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["level", "tier", "rows", "cols", "boxes", "best_known_cost", "best_known_moves",
                         "best_known_pushes", "found_by"])
        for info in list_levels():
            level = load_level(info.path)
            ref = best.get(level.name)
            found = "" if ref is None else f"{ref['algorithm']} ({ref['heuristic']})"
            writer.writerow([level.name, level.tier, level.rows, level.cols, level.num_boxes,
                             "" if ref is None else ref["solution_cost"],
                             "" if ref is None else ref["solution_moves"],
                             "" if ref is None else ref["solution_pushes"], found])
    return path


# Makes every chart and table from a results CSV, returns the list of files that were written.
def make_all(csv_path, out_dir, deadlock_mode="on", heuristic=None):
    rows = load_results(csv_path)
    if not rows:
        raise SystemExit("The results file is empty, run the benchmark first.")
    os.makedirs(out_dir, exist_ok=True)
    heuristic = heuristic or _auto_heuristic(rows)
    use_deadlock = deadlock_mode == "on"
    if not any(r["deadlock"] == use_deadlock for r in rows):
        use_deadlock = not use_deadlock
    selected = select_rows(rows, use_deadlock, heuristic)
    suffix = f"{'with' if use_deadlock else 'without'} deadlock detection, informed algorithms use {heuristic}"
    written = [
        _bar_by_tier(selected, lambda r: r["nodes_expanded"], "mean nodes expanded", f"Nodes expanded, {suffix}",
                     os.path.join(out_dir, "nodes_expanded.png"), log=True),
        _bar_by_tier(selected, lambda r: r["runtime_s"], "mean runtime (s)", f"Runtime, {suffix}",
                     os.path.join(out_dir, "runtime.png"), log=True),
        _bar_by_tier(selected, lambda r: r["memory_peak_kb"], "mean peak memory (KB)", f"Peak memory, {suffix}",
                     os.path.join(out_dir, "memory.png"), log=True),
        plot_optimality(selected, out_dir),
        plot_deadlock_effect(rows, heuristic, out_dir),
        plot_status_grid(rows if heuristic is None else [r for r in rows if r["deadlock"] == use_deadlock], out_dir),
        write_summary_csv(rows, out_dir),
        write_levels_table(rows, out_dir),
    ]
    return [p for p in written if p]
