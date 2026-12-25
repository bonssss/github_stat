# GitHub Stat Bot

A Telegram bot (@github_statbot) that retrieves GitHub user information and their top 5 public repositories. Built with Python and the `python-telegram-bot` library, it uses webhooks for real-time interaction and the GitHub API for data retrieval. Deployed on Render’s free tier, it supports interactive menus and commands.

## Features
- **User Info**: Fetch details like name, bio, public repos, followers, following, join date, and profile URL for any GitHub user.
- **Repositories**: List up to 5 recently updated public repositories with names, descriptions, star counts, and URLs.
- **Commands**:
  - `/start`: Initialize the bot.
  - `/help`: Display available commands.
  - `/repos <username>`: List top 5 repositories for a user.
  - `/quit`: End the current interaction.
  - Send a GitHub username directly to access an interactive menu with "User Info", "Repositories", or "Quit" options.

## Prerequisites
- Python 3.11.9
- Telegram account and a bot token from [@BotFather](https://t.me/BotFather)
- GitHub Personal Access Token (PAT) with `public_repo` scope
- Render account (free tier) for deployment
- Git installed for repository management

## Setup

### 1. Clone the Repository
```bash
git clone https://github.com/bonssss/github_stat.git
cd github_stat
```
### 2. Install Dependencies
Ensure requirements.txt contains:
```bash
python-telegram-bot[webhooks]>=20.7
requests==2.32.3
python-dotenv==1.0.1
```
### 3. Configure Environment Variables
Create a .env file in the root directory:
```bash
TELEGRAM_TOKEN=your_telegram_bot_token
RENDER_EXTERNAL_HOSTNAME=github-stat.onrender.com
GITHUB_TOKEN=your_github_personal_access_token
```

### 4. Run Locally (Polling)
No public HTTPS URL or GitHub token is required. If `GITHUB_TOKEN` is unset or left as the placeholder, the bot calls the public GitHub API (60 requests/hour per IP).

```bash
source venv/bin/activate
python github_statbot.py
```
Then message `@my_github_analytics_bot` on Telegram with a GitHub username, or use `/start`, `/help`, `/repos <username>`, `/quit`.

### 5. Run with Webhooks (e.g. Render)
Set `USE_WEBHOOK=true` in the environment, along with `RENDER_EXTERNAL_HOSTNAME` and optionally `PORT` (default `8443`), then start `python github_statbot.py`.

### 6. Run the Animated Web UI
A local animated dashboard for exploring GitHub profiles, past-year activity and community rankings:

- Profile info + stats: public repos, followers, following, total stars
- **Year in review**: commits in the last 365 days, pull requests opened/merged, issues opened (via GitHub Search API)
- Top 5 recently updated repositories
- **Leaderboard**: compare users by followers, stars, commits/year, PRs/year, or repos; add any username to the board

```bash
python web_app.py
```
Open http://localhost:8000 in your browser. Override with `WEB_HOST` / `WEB_PORT` if needed. The page uses the same GitHub API auth/validation helpers as the bot and requires no external assets. Results are cached for 15 minutes to protect unauthenticated GitHub API rate limits (60 core req/hr, 10 search req/min); add a real `GITHUB_TOKEN` in `.env` for higher limits.
