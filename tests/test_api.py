"""Run with: python -m unittest discover tests

The JSON files next to this one hold real results from December 2026 in ESPN's format.
"""
import json
import os
import sys
import unittest
from datetime import date, datetime, timezone
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import requests  # noqa: E402
import nbaAPI  # noqa: E402


def saved(name):
    with open(os.path.join(HERE, name), encoding='utf-8') as file:
        return json.load(file)


class ApiTest(unittest.TestCase):
    def setUp(self):
        nbaAPI._cache.clear()
        self.client = nbaAPI.app.test_client()

    def scoreboard(self, day, data=None):
        events = (data or saved('scoreboard.json'))['events']

        def one_day(url, params, max_age):
            """ESPN answers one Eastern date at a time, so do the same here."""
            def eastern(event):
                start = datetime.fromisoformat(event['date'].replace('Z', '+00:00'))
                return f'{start.astimezone(nbaAPI.EASTERN):%Y%m%d}'
            return {'events': [e for e in events if eastern(e) == params['dates']]}

        with patch.object(nbaAPI, 'game_day', return_value=day), \
                patch.object(nbaAPI, 'fetch', side_effect=one_day):
            return self.client.get('/scoreboard').get_json()

    def test_finished_day_shows_results_and_the_next_games(self):
        data = self.scoreboard(date(2026, 12, 22))
        self.assertEqual(len(data['today']), 3)
        self.assertEqual(len(data['recent']), 6)
        self.assertEqual(len(data['next']), 15)
        raptors = data['today'][0]
        self.assertEqual((raptors['away']['name'], raptors['away']['score']), ('Raptors', '102'))
        self.assertTrue(raptors['home']['winner'])

    def test_live_games_come_first(self):
        data = saved('scoreboard.json')
        data['events'][14]['status']['type'] = {'state': 'in', 'shortDetail': 'Q3 4:10'}
        result = self.scoreboard(date(2026, 12, 22), data)
        self.assertEqual(result['today'][0]['status'], 'Q3 4:10')
        self.assertEqual(result['next'], [])

    def test_no_games_at_all(self):
        data = self.scoreboard(date(2026, 8, 1), {'events': []})
        self.assertEqual((data['today'], data['recent'], data['next']), ([], [], []))

    def test_late_games_still_count_as_the_same_day(self):
        self.assertEqual(nbaAPI.game_day(datetime(2026, 12, 23, 6, 30, tzinfo=timezone.utc)), date(2026, 12, 22))
        self.assertEqual(nbaAPI.game_day(datetime(2026, 12, 23, 16, 0, tzinfo=timezone.utc)), date(2026, 12, 23))

    def test_standings_are_in_seed_order(self):
        with patch.object(nbaAPI, 'fetch', return_value=saved('standings.json')):
            data = self.client.get('/standings').get_json()
        east, west = data['conferences']
        self.assertEqual(data['season'], '2026-27')
        self.assertEqual((len(east['teams']), len(west['teams'])), (15, 15))
        self.assertEqual((east['teams'][0]['team'], west['teams'][0]['team']), ('Celtics', 'Spurs'))

    def test_espn_being_down(self):
        with patch.object(requests, 'get', side_effect=requests.ConnectionError):
            self.assertEqual(self.client.get('/scoreboard').status_code, 502)
            self.assertEqual(self.client.get('/standings').status_code, 502)
            nbaAPI._cache[(nbaAPI.STANDINGS_URL, ())] = (0, saved('standings.json'))
            self.assertEqual(self.client.get('/standings').status_code, 200)

    def test_vercel_entry_point(self):
        from api.index import app
        self.assertEqual(app.test_client().get('/health').data, b'OK')


if __name__ == '__main__':
    unittest.main()
