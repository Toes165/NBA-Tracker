"""NBA Live Scoreboard: a small Flask API plus the page that uses it.

Data comes from ESPN's public JSON feeds. The first version used nba_api, but
stats.nba.com does not answer requests from most hosting providers, so the
standings never loaded once the app was deployed.
"""
import logging
import os
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests
from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

ROOT = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, static_folder=os.path.join(ROOT, 'static'))
CORS(app)
logging.basicConfig(level=logging.INFO)

SCOREBOARD_URL = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard'
STANDINGS_URL = 'https://site.api.espn.com/apis/v2/sports/basketball/nba/standings'
EASTERN = ZoneInfo('America/New_York')
RECENT_GAMES = 6
SEARCH_DAYS = 7  # long enough to see past the All-Star break

# url -> (time fetched, data). Keeps many open tabs from hitting ESPN at once.
_cache = {}


def fetch(url, params=None, max_age=20):
    """Get JSON from ESPN, reusing a recent copy, or an old one if ESPN is down."""
    key = (url, tuple(sorted((params or {}).items())))
    saved = _cache.get(key)
    if saved and time.time() - saved[0] < max_age:
        return saved[1]
    try:
        response = requests.get(url, params=params, timeout=8)
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError):
        if saved:
            logging.warning('ESPN request failed, serving the saved copy')
            return saved[1]
        raise
    if len(_cache) > 60:
        _cache.clear()
    _cache[key] = (time.time(), data)
    return data


def game_day(now=None):
    """Today's NBA date. Late games run past midnight Eastern, so the day turns over at 5 AM."""
    now = now or datetime.now(timezone.utc)
    return (now.astimezone(EASTERN) - timedelta(hours=5)).date()


def read_side(side):
    team = side.get('team', {})
    records = side.get('records') or [{}]
    return {
        'name': team.get('shortDisplayName') or team.get('displayName', 'TBD'),
        'abbreviation': team.get('abbreviation', ''),
        'logo': team.get('logo', ''),
        'record': records[0].get('summary', ''),
        'score': side.get('score', ''),
        'winner': bool(side.get('winner')),
    }


def read_game(event):
    """Turn one ESPN event into the fields the page needs, or None if it is incomplete."""
    competitions = event.get('competitions') or [{}]
    sides = {s.get('homeAway'): s for s in competitions[0].get('competitors', [])}
    if 'home' not in sides or 'away' not in sides or not event.get('date'):
        return None
    status = event.get('status', {}).get('type', {})
    return {
        'id': event.get('id'),
        'date': event['date'],
        'state': status.get('state', 'pre'),  # pre, in or post
        'status': status.get('shortDetail', ''),
        'home': read_side(sides['home']),
        'away': read_side(sides['away']),
    }


def games_on(day, max_age):
    """Every game on one NBA date. ESPN's NBA feed takes a single day, not a range."""
    data = fetch(SCOREBOARD_URL, {'dates': f'{day:%Y%m%d}'}, max_age)
    return sorted((g for g in map(read_game, data.get('events', [])) if g), key=lambda g: g['date'])


def nearby_games(day, step, enough, max_age):
    """Step through the days before or after `day` until there are enough games."""
    found = []
    for distance in range(1, SEARCH_DAYS + 1):
        try:
            games = games_on(day + timedelta(days=step * distance), max_age)
        except (requests.RequestException, ValueError):
            logging.warning('Skipping a day that did not load')
            continue
        found += games[::step]
        if len(found) >= enough:
            break
    return found


def read_team(entry):
    team = entry.get('team', {})
    stats = {s.get('name'): s.get('displayValue') for s in entry.get('stats', [])}
    logos = team.get('logos') or [{}]
    return {
        'team': team.get('shortDisplayName') or team.get('displayName', 'N/A'),
        'abbreviation': team.get('abbreviation', ''),
        'logo': logos[0].get('href', ''),
        'seed': int(float(stats.get('playoffSeed') or 99)),
        'wins': stats.get('wins', '0'),
        'losses': stats.get('losses', '0'),
        'pct': stats.get('winPercent', ''),
        'gb': stats.get('gamesBehind', '-'),
        'streak': stats.get('streak', ''),
    }


@app.route('/')
@app.route('/index.html')
def index():
    return send_from_directory(ROOT, 'index.html')


@app.route('/health')
def health():
    return 'OK', 200


@app.route('/scoreboard')
def get_scoreboard():
    """Today's games, the latest results, and the next games when today has none."""
    today = game_day()
    try:
        todays = games_on(today, max_age=20)
    except (requests.RequestException, ValueError):
        logging.exception('Could not load the scoreboard')
        return jsonify({'error': 'Scores are unavailable right now.'}), 502

    live_first = {'in': 0, 'pre': 1, 'post': 2}
    todays.sort(key=lambda g: live_first.get(g['state'], 1))
    recent = [g for g in nearby_games(today, -1, RECENT_GAMES, max_age=3600) if g['state'] == 'post']
    finished = all(g['state'] == 'post' for g in todays)
    upcoming = nearby_games(today, 1, 1, max_age=600) if finished else []

    return jsonify({
        'today': todays,
        'recent': recent[:RECENT_GAMES],
        'next': upcoming,
        'updated': datetime.now(timezone.utc).isoformat(),
    })


@app.route('/standings')
def get_standings():
    """Current standings for each conference, in seed order."""
    try:
        data = fetch(STANDINGS_URL, max_age=300)
        conferences = [{
            'name': group.get('name', ''),
            'teams': sorted(map(read_team, group['standings']['entries']),
                            key=lambda t: t['seed']),
        } for group in data['children']]
        season = data['children'][0]['standings'].get('seasonDisplayName', '')
    except (requests.RequestException, ValueError, KeyError, IndexError):
        logging.exception('Could not load the standings')
        return jsonify({'error': 'Standings are unavailable right now.'}), 502
    return jsonify({'season': season, 'conferences': conferences})


if __name__ == '__main__':
    # Port 5000 is taken by AirPlay on recent Macs, so the default is 8000.
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 8000)))
