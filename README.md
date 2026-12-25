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
- Node.js 20.19+ or 22.12+ (only for the React dashboard)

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

With a token, activity numbers come from GitHub's GraphQL API in one or two requests per profile, and commits are counted from the contribution graph. Without one, the app falls back to REST search, which is slower and can overcount commits that were copied into forks.

### 7. Run the React Dashboard
A newer dashboard in `frontend/`, built with React, Vite and Motion. It uses the same Flask API as the page above:

- **3D skyline** of a user's last 53 weeks of contributions, which can be saved as a PNG
- Profile stats and recent activity for 7, 30, 90 or 365 days
- **Shared leaderboard**: anyone who is searched for joins it, and every visitor sees the same ranking, 20 people at a time
- Shareable links, such as `http://localhost:5173/#octocat`
- Responsive layout for phones, tablets and desktops

Start the Flask API from the project root. It needs `TELEGRAM_TOKEN` to be set, because it shares code with the bot:

```bash
python web_app.py
```

Then, in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite forwards `/api` requests to `http://127.0.0.1:8000`; if Flask runs somewhere else, set `API_URL` before `npm run dev`.

`npm run build` creates a production build in `frontend/dist/`. Whatever serves it must also forward `/api` to Flask.

#### Shared leaderboard
The leaderboard is stored in [Upstash Redis](https://upstash.com/docs/redis/overall/getstarted). Without a database it still works, but the list is temporary and empties when Flask restarts.

| Variable | Purpose |
|---|---|
| `KV_REST_API_URL`, `KV_REST_API_TOKEN` | Database address and token. Vercel sets both when you connect Upstash Redis from the project's Storage tab. |
| `BOARD_ADMIN_KEY` | A long random password that you choose. It lets the owner remove people. |

To remove someone, open the site with `/?manage` at the end of the address, enter the owner key and select × next to their name. Searches can't add them back; to allow them again, add them yourself with the key entered.
