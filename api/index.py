"""Entry point for Vercel. The app itself lives in nbaAPI.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from nbaAPI import app  # noqa: E402,F401
