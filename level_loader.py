import os
from dataclasses import dataclass
from typing import FrozenSet, List, Tuple

import config

Pos = Tuple[int, int]


# Raised when a level file is broken or breaks the Sokoban rules.
class LevelError(Exception):
    pass


# Everything that never changes while a level is being solved.
@dataclass(frozen=True)
class Level:
    name: str
    tier: str
    rows: int
    cols: int
    walls: FrozenSet[Pos]
    goals: FrozenSet[Pos]
    floor: FrozenSet[Pos]
    player: Pos
    boxes: FrozenSet[Pos]
    path: str = ""

    @property
    def num_boxes(self) -> int:
        return len(self.boxes)


# Short description of a level file found in the levels folder.
@dataclass(frozen=True)
class LevelInfo:
    name: str
    tier: str
    path: str


# Tier is the part of the file name before the first underscore.
def tier_from_name(name: str) -> str:
    prefix = name.split("_")[0].lower()
    return prefix if prefix in config.TIERS else "custom"


# Flood fill from the player over every non-wall square, returns None if the area leaks out of the grid.
def _flood_floor(start: Pos, walls, rows: int, cols: int):
    seen = {start}
    stack = [start]
    while stack:
        r, c = stack.pop()
        for dr, dc in config.DIRECTIONS.values():
            n = (r + dr, c + dc)
            if not (0 <= n[0] < rows and 0 <= n[1] < cols):
                return None
            if n in walls or n in seen:
                continue
            seen.add(n)
            stack.append(n)
    return seen


# Turns the text of a level file into a validated Level object.
def parse_level(text: str, name: str = "level", path: str = "") -> Level:
    lines = [ln.rstrip("\r\n") for ln in text.split("\n")]
    lines = [ln for ln in lines if not ln.lstrip().startswith(";")]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        raise LevelError(f"{name}: the level file is empty")

    rows = len(lines)
    cols = max(len(ln) for ln in lines)
    walls, goals, boxes, players = set(), set(), set(), []
    for r, line in enumerate(lines):
        for c, ch in enumerate(line.ljust(cols)):
            pos = (r, c)
            if ch == config.WALL:
                walls.add(pos)
            elif ch == config.GOAL:
                goals.add(pos)
            elif ch == config.BOX:
                boxes.add(pos)
            elif ch == config.BOX_ON_GOAL:
                boxes.add(pos)
                goals.add(pos)
            elif ch == config.PLAYER:
                players.append(pos)
            elif ch == config.PLAYER_ON_GOAL:
                players.append(pos)
                goals.add(pos)
            elif ch != config.FLOOR:
                raise LevelError(f"{name}: unknown symbol {ch!r} at row {r + 1}, column {c + 1}")

    if len(players) != 1:
        raise LevelError(f"{name}: expected exactly one player, found {len(players)}")
    if not boxes:
        raise LevelError(f"{name}: the level has no boxes")
    if len(boxes) != len(goals):
        raise LevelError(f"{name}: {len(boxes)} boxes but {len(goals)} goals")

    player = players[0]
    floor = _flood_floor(player, walls, rows, cols)
    if floor is None:
        raise LevelError(f"{name}: the walls do not close the playing area")
    for label, squares in (("box", boxes), ("goal", goals)):
        outside = [s for s in squares if s not in floor]
        if outside:
            raise LevelError(f"{name}: a {label} at {outside[0]} cannot be reached by the player")

    return Level(
        name=name,
        tier=tier_from_name(name),
        rows=rows,
        cols=cols,
        walls=frozenset(walls),
        goals=frozenset(goals),
        floor=frozenset(floor),
        player=player,
        boxes=frozenset(boxes),
        path=path,
    )


# Loads one level by name (easy_01) or by file path.
def load_level(name_or_path: str) -> Level:
    path = name_or_path
    if not os.path.isfile(path):
        path = os.path.join(config.LEVELS_DIR, name_or_path)
        if not os.path.isfile(path) and not path.endswith(".txt"):
            path += ".txt"
    if not os.path.isfile(path):
        raise LevelError(f"level not found: {name_or_path}")
    name = os.path.splitext(os.path.basename(path))[0]
    with open(path, "r", encoding="utf-8") as handle:
        return parse_level(handle.read(), name=name, path=path)


# Lists every level file, ordered by tier and then by name.
def list_levels() -> List[LevelInfo]:
    if not os.path.isdir(config.LEVELS_DIR):
        return []
    order = {t: i for i, t in enumerate(config.TIERS)}
    infos = []
    for file_name in os.listdir(config.LEVELS_DIR):
        name, extension = os.path.splitext(file_name)
        if file_name.startswith(".") or extension.lower() not in ("", ".txt"):
            continue
        infos.append(LevelInfo(name, tier_from_name(name), os.path.join(config.LEVELS_DIR, file_name)))
    infos.sort(key=lambda i: (order.get(i.tier, len(order)), i.name))
    return infos


# Loads and validates every level in the levels folder.
def load_all_levels() -> List[Level]:
    return [load_level(info.path) for info in list_levels()]


# Draws a state as text, handy for debugging and for the console.
def ascii_board(level: Level, player: Pos, boxes) -> str:
    rows = []
    for r in range(level.rows):
        row = []
        for c in range(level.cols):
            p = (r, c)
            on_goal = p in level.goals
            if p in level.walls:
                row.append(config.WALL)
            elif p == player:
                row.append(config.PLAYER_ON_GOAL if on_goal else config.PLAYER)
            elif p in boxes:
                row.append(config.BOX_ON_GOAL if on_goal else config.BOX)
            elif on_goal:
                row.append(config.GOAL)
            else:
                row.append(config.FLOOR)
        rows.append("".join(row).rstrip())
    return "\n".join(rows)
