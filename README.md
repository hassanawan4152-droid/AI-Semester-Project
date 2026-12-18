# Sokoban Solver Game

A Python application in which you can play Sokoban yourself or let a search algorithm solve it. The project models Sokoban as a state-space search problem and compares nine search algorithms, three heuristics and three deadlock detection rules on 15 levels.

**Course:** Artificial Intelligence
**Instructor:** Maria Maryam
**Team:** Hassan Raza (BSCS25077), Syed Muhammad Aans (BSCS25131), Muhammad Ali Kashif (BSCS25141)

---

## 1. Problem

Sokoban is a puzzle in which a worker pushes boxes onto goal squares inside a warehouse. Boxes can only be pushed, never pulled, and only one box can be pushed at a time. A single wrong push can make a level impossible to complete.

### Formulation

| Element | Definition |
|---|---|
| State | Player position and the set of box positions |
| Initial state | Positions given in the level file |
| Actions | Up, Down, Left, Right (a move into a wall or an illegal push is not allowed) |
| Goal test | Every box is on a goal square |
| Path cost | Walking move = 1, push = 2 |

## 2. Features

- **Nine search algorithms**
  - Uninformed: BFS, DFS, DLS (depth limit 60), IDS (limit 200), UCS
  - Informed: GBFS, A*, IDA*, RBFS
- **Three heuristics:** `manhattan`, `matching` (Hungarian method), `push_distance`
- **Three deadlock rules:** dead squares, 2x2 blocks, freeze deadlocks (can be switched on or off)
- **Graphical interface:** play manually, run a solver, and replay the solution step by step
- **Experiment tools:** benchmark runner and chart generator
- **15 levels** in three difficulty tiers (easy, medium, hard)

## 3. Requirements

- Python 3.10 or newer
- `pygame-ce` (graphical interface)
- `matplotlib` (charts)

```
python -m pip install pygame-ce matplotlib
```

If `pygame` is already installed, install only `matplotlib`. Do not install `pygame` and `pygame-ce` together.

## 4. How to run

Open a terminal in the project folder (where `main.py` is).

**Start the game:**
```
python main.py
```

**Start directly in one level:**
```
python main.py gui --level easy_01
```

**List and validate all levels:**
```
python main.py levels
```

**Solve one level with one algorithm:**
```
python main.py solve --level easy_01 --algorithm BFS
python main.py solve --level hard_01 --algorithm GBFS --heuristic push_distance --deadlock on --show
```

Algorithm names: `BFS DFS DLS IDS UCS GBFS A* IDA* RBFS`
Heuristic names: `manhattan matching push_distance`

On PowerShell, write `A*` in quotes: `--algorithm "A*"`.

**Run the experiments:**
```
python main.py benchmark --resume
```
This runs every algorithm and heuristic on all levels with deadlock detection on and off, and saves the results to `results/results.csv`. It can take several hours. If it stops, run the same command again to continue.

Smaller runs:
```
python main.py benchmark --tiers easy
python main.py benchmark --levels hard_01 hard_02 --algorithms GBFS --deadlock on
```

**Create the charts and summary tables:**
```
python main.py plots --heuristic matching
```
Charts and `summary.csv` are saved in the `results` folder.

## 5. Using the game

1. Choose a level from the main menu (three columns: easy, medium, hard).
2. Play with the arrow keys or WASD.
3. In the side panel, choose an algorithm and a heuristic, switch deadlock detection on or off, and press **Solve with AI**.
4. Replay the solution with the playback buttons and speed selector.
5. The **Last search** box shows status, nodes expanded, nodes generated, runtime, memory and solution length.

| Key | Action |
|---|---|
| Arrows / WASD | Move |
| U | Undo |
| R | Restart level |
| N / P | Next / previous level |
| Space | Play or pause replay |
| Enter | Solve with the selected algorithm |
| H | Show dead squares |
| F11 | Maximize or restore the window |
| Esc | Back / quit |

The title bar of the game has minimize, maximize and close buttons.

## 6. Levels

Levels are plain text files in the `levels` folder. They are named `easy_01`, `medium_01`, `hard_01` and so on (a `.txt` extension is optional).

| Symbol | Meaning |
|---|---|
| `#` | Wall |
| space | Floor |
| `.` | Goal |
| `$` | Box |
| `*` | Box on goal |
| `@` | Player |
| `+` | Player on goal |

Example (`easy_03`):
```
########
# . @  #
# .##  #
#  $ $ #
#      #
########
```

| Tier | Levels | Grid size | Boxes | Time limit per run |
|---|---|---|---|---|
| Easy | 5 | 5x6 to 6x9 | 1 to 3 | 10 s |
| Medium | 5 | 7x9 to 7x12 | 4 to 6 | 30 s |
| Hard | 5 | 7x13 to 9x15 | 7 to 10 | 60 s |

Every run also stops at 5,000,000 expanded nodes. To add your own level, create a new file in `levels` with one of the three prefixes and run `python main.py levels` to check it.

## 7. Project structure

```
main.py            Entry point and command line
config.py          Settings, limits and colours
level_loader.py    Reads and validates level files
problem.py         Sokoban rules: states, actions, goal test
heuristics.py      Manhattan, matching and push distance
deadlock.py        Dead squares, 2x2 blocks, freeze deadlocks
metrics.py         Runs one search and measures it
benchmark.py       Runs many searches and writes the CSV file
plots.py           Creates charts and summary tables
search/            The nine search algorithms
gui/               Pygame interface
levels/            Level files
results/           Benchmark output (CSV and charts)
```

## 8. Results (summary)

Results are from our own benchmark run, with deadlock detection on. Informed algorithms use the `matching` heuristic.

| Algorithm | Easy (/5) | Medium (/5) | Hard (/5) | Total (/15) |
|---|---|---|---|---|
| BFS | 5 | 3 | 0 | 8 |
| DFS | 5 | 5 | 3 | 13 |
| DLS | 5 | 1 | 0 | 6 |
| IDS | 5 | 0 | 0 | 5 |
| UCS | 5 | 3 | 0 | 8 |
| GBFS | 5 | 5 | 3 | 13 |
| A* | 5 | 3 | 0 | 8 |
| IDA* | 5 | 2 | 0 | 7 |
| RBFS | 5 | 1 | 0 | 6 |

Main findings:

- Only DFS and GBFS solved hard levels. With the `manhattan` or `push_distance` heuristic, GBFS solved 4 of the 5 hard levels.
- UCS, A*, IDA* and RBFS always returned solutions at the best known cost, but none of them solved a hard level within the limits.
- GBFS stayed close to the best known cost (about 4% above it on the hard levels it solved).
- IDA* and RBFS use very little memory (about 490 KB on medium levels, against about 6,300 KB for A*) but expand many more nodes.
- The `matching` heuristic expanded the fewest nodes on easy and medium levels.
- Deadlock detection reduced the nodes expanded for every algorithm, by up to about 17 times for DFS. It did not always help: IDS solved one medium level without it and none with it.

The full tables, charts and discussion are in the project report.

## 9. Limitations

- Optimal algorithms did not solve any hard level within the time and node limits.
- The heuristics count only pushes and ignore the player's walking distance.
- Corral deadlocks and other complex deadlocks are not detected.
- DLS has a fixed depth limit of 60, so it cannot find longer solutions.
- Peak memory is measured with Python's memory tracker; the configured memory limit is not enforced on Windows.
- Results come from 15 levels on one computer.

## 10. Repository contents

- Source code (this folder)
- `levels/` level files
- `results/` benchmark data and charts
- Final project report

## 11. Team and contributions

| Name | Roll number | GitHub | Contribution |
|---|---|---|---|
| Hassan Raza | BSCS25077 | [hassanawan4152-droid](https://github.com/hassanawan4152-droid) | DFS, IDS, DLS, Matching heuristic, Push Distance heuristic, dead square deadlock |
| Syed Muhammad Aans | BSCS25131 | [AansIcs](https://github.com/AansIcs) | A*, IDA*, RBFS, freeze deadlock |
| Muhammad Ali Kashif | BSCS25141 | [alikashif4185-alt](https://github.com/alikashif4185-alt) | GBFS, UCS, BFS, Manhattan heuristic |

The project report was prepared jointly by all three members.
