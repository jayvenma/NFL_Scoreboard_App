from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
import requests
import tkinter as tk
from tkinter import ttk
import tkinter.font as tkfont
import webbrowser

SCOREBOARD_API = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
GAME_URL_TEMPLATE = "https://www.espn.com/nfl/game/_/gameId/{game_id}"

DOT = "●"

# Data models

@dataclass
class TeamInfo:
    team_id: str
    name: str
    abbr: str
    logo_url: str
    home_away: str
    score: int | None


@dataclass
class GameInfo:
    game_id: str
    start_utc: datetime
    state: str
    clock: str | None
    period: int | None
    possession_team_id: str | None
    last_play: str | None
    down_distance: str | None
    teams: list[TeamInfo]


# API helpers

def fetch_scoreboard() -> dict[str, Any]:
    r = requests.get(SCOREBOARD_API, timeout=10)
    r.raise_for_status()
    return r.json()


def parse_games(data: dict[str, Any]) -> list[GameInfo]:
    games: list[GameInfo] = []

    for event in data.get("events", []):
        game_id = str(event.get("id", "")).strip()
        if not game_id:
            continue

        start_iso = event.get("date")
        if not start_iso:
            continue
        start_utc = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))

        comp = (event.get("competitions") or [{}])[0]
        status = comp.get("status", {}) or {}
        state = (status.get("type", {}) or {}).get("state", "unknown")

        clock = status.get("displayClock") if state == "in" else None
        period = status.get("period") if state == "in" else None

        situation = comp.get("situation", {}) or {}
        possession_team_id = str(situation.get("possession")) if state == "in" else None

        down_distance = situation.get("downDistanceText")
        if down_distance and " at " in down_distance:
            down_distance = down_distance.split(" at ", 1)[0]

        last_play = (situation.get("lastPlay") or {}).get("text")

        teams: list[TeamInfo] = []
        for c in comp.get("competitors", []):
            team = c.get("team", {}) or {}
            score_val = None
            if state in ("in", "post"):
                try:
                    score_val = int(c.get("score", "0"))
                except ValueError:
                    pass

            teams.append(
                TeamInfo(
                    team_id=str(team.get("id", "")),
                    name=team.get("displayName", ""),
                    abbr=team.get("abbreviation", ""),
                    logo_url=team.get("logo", ""),
                    home_away=c.get("homeAway", ""),
                    score=score_val if state != "pre" else None,
                )
            )

        teams.sort(key=lambda t: 0 if t.home_away == "away" else 1)
        if len(teams) != 2:
            continue

        games.append(
            GameInfo(
                game_id=game_id,
                start_utc=start_utc,
                state=state,
                clock=clock,
                period=period,
                possession_team_id=possession_team_id,
                last_play=last_play,
                down_distance=down_distance,
                teams=teams,
            )
        )

    return games


# Text wrapping helper

def wrap_to_pixels(text: str, max_px: int, font: tkfont.Font, max_lines: int = 3) -> str:
    if not text:
        return "—"

    words = text.split()
    lines, cur = [], []

    def width(s: str) -> int:
        return font.measure(s)

    for word in words:
        trial = " ".join(cur + [word])
        if cur and width(trial) > max_px:
            lines.append(" ".join(cur))
            cur = [word]
        else:
            cur.append(word)

    if cur:
        lines.append(" ".join(cur))

    if len(lines) > max_lines:
        lines = lines[:max_lines]
        base = lines[-1]
        while base and width(base + "…") > max_px:
            base = base[:-1]
        lines[-1] = base + "…"

    return "\n".join(lines)

# GUI
def create_gui(refresh_ms: int = 1_000):
    root = tk.Tk()
    root.title("NFL Scoreboard")
    root.geometry("1000x520")
    root.minsize(800, 420)

    # Root grid: row 0 = table (expands), row 1 = footer (fixed)
    root.grid_rowconfigure(0, weight=1)
    root.grid_rowconfigure(1, weight=0)
    root.grid_columnconfigure(0, weight=1)

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("Treeview", font=("Segoe UI", 10), rowheight=72)
    style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))

    # -------- TABLE FRAME --------
    table_frame = ttk.Frame(root)
    table_frame.grid(row=0, column=0, sticky="nsew")

    columns = ("matchup", "score", "status", "info")
    tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")

    tree.heading("matchup", text="Matchup")
    tree.heading("score", text="Score")
    tree.heading("status", text="Status")
    tree.heading("info", text="Start / Last Play")

    tree.column("matchup", width=320, anchor="w")
    tree.column("score", width=100, anchor="center")
    tree.column("status", width=160, anchor="center")
    tree.column("info", width=400, anchor="w")

    tree.tag_configure("even", background="#ffffff")
    tree.tag_configure("odd", background="#f4f4f4")

    tree.pack(fill="both", expand=True, padx=8, pady=8)

    info_font = tkfont.Font(family="Segoe UI", size=10)

    def open_game(_=None):
        sel = tree.focus()
        if sel:
            webbrowser.open_new_tab(GAME_URL_TEMPLATE.format(game_id=sel))

    tree.bind("<Double-1>", open_game)

    # -------- FOOTER (DOCKED) --------
    footer = ttk.Frame(root, relief="raised")
    footer.grid(row=1, column=0, sticky="ew")

    ttk.Separator(footer).pack(fill="x")

    btn_row = ttk.Frame(footer, padding=(8, 6))
    btn_row.pack(fill="x")

    def refresh():
        tree.delete(*tree.get_children())

        try:
            games = parse_games(fetch_scoreboard())
        except Exception:
            return

        wrap_px = 380

        for i, g in enumerate(games):
            away, home = g.teams

            dot_line = ""
            if g.state == "in" and g.possession_team_id:
                if g.possession_team_id == away.team_id:
                    dot_line = f" {DOT}\n"
                elif g.possession_team_id == home.team_id:
                    dot_line = f"           {DOT}\n"

            matchup = f"{dot_line}{away.abbr} @ {home.abbr}"
            if g.state == "in" and g.down_distance:
                matchup += f"\n({g.down_distance})"

            if g.state == "in":
                score = f"{away.score} - {home.score}"
                status = f"{g.clock} • Q{g.period}"
                info = wrap_to_pixels(g.last_play, wrap_px, info_font)
            elif g.state == "pre":
                score = "—"
                status = "Scheduled"
                info = g.start_utc.astimezone().strftime("%a %I:%M %p")
            else:
                score = f"{away.score} - {home.score}"
                status = "Final"
                info = g.start_utc.astimezone().strftime("%a %I:%M %p")

            tag = "even" if i % 2 == 0 else "odd"
            tree.insert("", "end", iid=g.game_id, values=(matchup, score, status, info), tags=(tag,))

    ttk.Button(btn_row, text="Refresh", command=refresh).pack(side="left")
    ttk.Button(btn_row, text="Quit", command=root.destroy).pack(side="right")

    # -------- AUTO REFRESH --------
    def schedule_refresh():
        refresh()
        root.after(refresh_ms, schedule_refresh)

    refresh()
    root.after(refresh_ms, schedule_refresh)
    root.mainloop()


if __name__ == "__main__":
    create_gui()
