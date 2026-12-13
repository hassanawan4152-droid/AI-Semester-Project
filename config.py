import os

# Project folders, all resolved relative to this file.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LEVELS_DIR = os.path.join(BASE_DIR, "levels")
RESULTS_DIR = os.path.join(BASE_DIR, "results")
DEFAULT_RESULTS_CSV = os.path.join(RESULTS_DIR, "results.csv")

# Symbols used in the level files (standard Sokoban format).
WALL = "#"
PLAYER = "@"
BOX = "$"
GOAL = "."
BOX_ON_GOAL = "*"
PLAYER_ON_GOAL = "+"
FLOOR = " "

# The four moves, as (row change, column change).
DIRECTIONS = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}
ACTION_ORDER = ("U", "D", "L", "R")

# A push costs more than a plain walk so that UCS behaves differently from BFS.
WALK_COST = 1
PUSH_COST = 2

# Difficulty tiers come from the level file name prefix (easy_01.txt, medium_03.txt, ...).
TIERS = ("easy", "medium", "hard")

# Search limits per tier, in seconds, plus global node and memory caps.
TIME_LIMITS = {"easy": 10, "medium": 30, "hard": 60, "custom": 30}
NODE_LIMIT = 5_000_000
MEMORY_LIMIT_MB = 4096
HARD_KILL_GRACE_S = 5

# Defaults for the depth-bounded algorithms.
DLS_DEPTH_LIMIT = 60
IDS_MAX_DEPTH = 200

# The nine algorithms compared in this project.
UNINFORMED = ("BFS", "DFS", "DLS", "IDS", "UCS")
INFORMED = ("GBFS", "A*", "IDA*", "RBFS")
ALGORITHM_NAMES = UNINFORMED + INFORMED

# Heuristic names accepted by heuristics.build_heuristic().
HEURISTIC_NAMES = ("manhattan", "matching", "push_distance")
DEFAULT_HEURISTIC = "manhattan"
NO_HEURISTIC = "none"

# Possible values of SearchResult.status and RunRecord.status.
STATUS_SOLVED = "solved"
STATUS_TIMEOUT = "timeout"
STATUS_NODE_LIMIT = "node_limit"
STATUS_MEMORY_LIMIT = "memory_limit"
STATUS_NO_SOLUTION = "no_solution"
STATUS_CUTOFF = "cutoff"
STATUS_INVALID = "invalid_solution"
STATUS_ERROR = "error"
STATUS_NOT_IMPLEMENTED = "not_implemented"
STATUS_CANCELLED = "cancelled"

# Window and drawing settings for the pygame interface.
WINDOW_TITLE = "Sokoban Solver Game"
WINDOW_SIZE = (1180, 720)
MIN_SIZE = (960, 630)
HEADER_HEIGHT = 52
PANEL_WIDTH = 340
MAX_TILE = 80
FPS = 60
COLORS = {
    "bg": (19, 25, 38),
    "header": (13, 17, 28),
    "panel": (28, 36, 54),
    "panel_line": (52, 64, 92),
    "text": (238, 242, 250),
    "text_dim": (146, 160, 188),
    "accent": (255, 184, 56),
    "good": (72, 207, 143),
    "bad": (242, 100, 104),
    "warn": (255, 184, 56),
    "floor_a": (52, 62, 86),
    "floor_b": (47, 57, 80),
    "wall": (103, 116, 148),
    "wall_dark": (64, 74, 102),
    "wall_light": (145, 159, 192),
    "goal": (255, 196, 66),
    "box": (196, 134, 68),
    "box_dark": (112, 70, 36),
    "box_light": (232, 180, 108),
    "box_done": (70, 188, 128),
    "box_done_dark": (30, 112, 78),
    "player": (80, 162, 255),
    "player_dark": (38, 90, 180),
    "dead": (235, 70, 70),
    "button": (44, 55, 82),
    "button_hover": (62, 77, 112),
    "button_on": (44, 108, 190),
    "button_off": (34, 42, 62),
    "primary": (255, 184, 56),
    "primary_hover": (255, 203, 102),
    "ink": (28, 22, 8),
    "close_hover": (220, 56, 66),
}
