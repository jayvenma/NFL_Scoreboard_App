from fastapi import FastAPI 
import uvicorn
from dataclasses import dataclass
from datetime import datetime
from typing import Any
import requests
import webbrowser
from __future__ import annotations

app = FastAPI()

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


def open_game(_=None):
    sel = tree.focus()
    if sel:
        webbrowser.open_new_tab(GAME_URL_TEMPLATE.format(game_id=sel))


@app.get("/")
def read_root():
    return{"Hello": "World"}

@app.get("/scores/live")
def get_score():
    pass

@app.get("/games/{game_id}")
def get_games():
    games = parse_games(fetch_scoreboard)

@app.get("/teams")
def get_teams():
    pass

@app.get("/teams/{team_id}")
def team_info():
    pass

@app.get("/standings")
def get_standings():
    pass


@app.get("/schedule?week=&team=")
def get_schedule():
    pass

@app.get("alerts/interesting")
def hot_games():
    pass

@app.get("insights/close-games")
def pressure_indexer():
    pass

