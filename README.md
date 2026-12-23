# NBA Live Scoreboard and Standings Tracker

A web app that shows live NBA scores, recent results, upcoming games and current standings.

**Group members:** Anderson, Gurmehhar, Nhieu, Harri

It uses Flask (Python) for the backend and plain HTML, CSS and JavaScript for the page. Data comes from ESPN's public feeds, so there is no API key to set up.

## Features

- Today's games, with live games first, refreshed every 30 seconds
- Recent results, and the next set of games once today's have finished
- Standings by conference for the current season, with playoff and play-in lines
- Game times shown in the visitor's own time zone
- If ESPN is briefly unavailable, the last scores stay on screen

## Run it locally

You need Python 3.10 or higher.

```bash
git clone https://github.com/Toes165/NBA-Tracker
cd NBA-Tracker
python3 -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
python nbaAPI.py
```

Then open http://localhost:8000. To use another port, run `PORT=9000 python nbaAPI.py`.

## Put it online

**Vercel:** import this repository and deploy. `vercel.json` and `api/index.py` handle the setup.

**Render or similar:** build with `pip install -r requirements.txt` and start with `gunicorn nbaAPI:app`.

## Project structure

| File | What it does |
|---|---|
| `nbaAPI.py` | Flask server: gets data from ESPN and shapes it for the page |
| `index.html`, `static/` | The page, its styles and its script |
| `api/index.py`, `vercel.json` | Lets Vercel run the Flask app |
| `tests/` | Tests, with saved ESPN data so they run offline |

## API endpoints

- `/scoreboard`: today's games, recent results and the next games
- `/standings`: both conferences in seed order
- `/health`: returns `OK`

## Tests

```bash
python -m unittest discover tests
```

## Good to know

ESPN's feeds are public but not officially documented, so their format could change. The first version of this app used `nba_api`, whose standings source does not answer requests from most hosting providers.

## Ideas for later

- Player stats and box scores
- A full schedule with a date picker
