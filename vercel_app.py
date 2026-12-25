"""Entry point for Vercel: serves the Flask API only. The Telegram bot runs elsewhere."""

import os

# web_app imports helpers from github_statbot, which refuses to load without this variable.
# The web API never uses it, so a stand-in keeps the real bot token off Vercel.
os.environ.setdefault('TELEGRAM_TOKEN', 'not-used-by-the-web-api')

from web_app import app  # noqa: E402,F401
