"""Local web UI for exploring GitHub stats (shares auth/validation with the Telegram bot)."""

import hmac
import os
import re
import time
from collections import Counter
from datetime import date, timedelta
import requests
from flask import Flask, jsonify, render_template, request
import board_store
import github_graphql
from github_statbot import github_headers, is_valid_github_username

app = Flask(__name__)
TIMEOUT = 12
CACHE_TTL = 900  # 15 minutes, to protect the GitHub API rate limit
RETRY_TTL = 30  # results with missing numbers are kept only briefly, so blanks fill in soon
_cache = {}
_search_cache = {}
_activity_cache = {}
_year_cache = {}
_board_cache = {}

# Shared leaderboard
BOARD_PAGE = 20  # people shown at first, and added by each "Show more"
BOARD_LIMIT = 1000  # keeps the stored list small enough to rank on every request
BOARD_FRESH = 600  # don't ask GitHub again for someone saved in the last 10 minutes
BOARD_STALE = 86400  # numbers older than a day are due for a refresh
METRIC_FIELDS = {
    'followers': 'followers',
    'stars': 'total_stars',
    'commits': 'commits_year',
    'prs': 'prs_year',
    'repos': 'public_repos',
}
board = board_store.connect()


def fetch(url: str, headers: dict, params: dict | None = None):
    """GET with one retry on transient network errors."""
    for attempt in range(2):
        try:
            return requests.get(url, headers=headers, params=params, timeout=TIMEOUT)
        except requests.RequestException:
            if attempt:
                raise


def search_count(query: str, headers: dict, search_type: str = 'issues') -> int | None:
    """Return cached GitHub search total_count, or None when unavailable / rate-limited."""
    key = (search_type, query.lower())
    hit = _search_cache.get(key)
    if hit and time.time() - hit[0] < CACHE_TTL:
        return hit[1]
    try:
        resp = fetch('https://api.github.com/search/' + search_type, headers, {'q': query, 'per_page': 1})
        if resp.status_code in (403, 429):
            return None
        resp.raise_for_status()
        data = resp.json()
        count = int(data.get('total_count', 0)) if isinstance(data, dict) else None
        if count is not None:
            _search_cache[key] = (time.time(), count)
        return count
    except (requests.RequestException, ValueError, TypeError):
        return None


def year_activity(login: str, headers: dict) -> dict | None:
    """Cached past-year activity from GraphQL. None without a token, or when GitHub can't answer."""
    if not headers:  # GraphQL doesn't allow anonymous requests
        return None
    hit = _year_cache.get(login.lower())
    if hit and time.time() - hit[0] < CACHE_TTL:
        return hit[1]
    since = (date.today() - timedelta(days=365)).isoformat()
    year = github_graphql.year_activity(login, since, headers)
    if year is not None:
        _year_cache[login.lower()] = (time.time(), year)
    return year


def user_data(username: str, with_activity: bool = True, detailed: bool = False) -> dict:
    """Fetch (and cache) profile, repos and past-year activity for a user."""
    key = username.lower()
    cached = _cache.get(key)
    if cached and time.time() - cached['ts'] < cached['ttl'] \
            and (not with_activity or cached['with_activity']) \
            and (not detailed or cached['detailed']):
        return cached['data']

    headers = github_headers()
    user_resp = fetch(f'https://api.github.com/users/{username}', headers)
    if user_resp.status_code == 404:
        raise LookupError(f"GitHub user '@{username}' was not found.")
    if user_resp.status_code in (403, 429):
        raise PermissionError('GitHub API rate limit exceeded. Try again later or add a GITHUB_TOKEN.')
    user_resp.raise_for_status()
    data = user_resp.json()
    if not isinstance(data, dict):
        raise ValueError('Unexpected response from GitHub API.')

    repos_resp = fetch(
        f'https://api.github.com/users/{username}/repos',
        headers,
        {'per_page': 100, 'sort': 'updated'},
    )
    repos_resp.raise_for_status()
    parsed_repos = repos_resp.json()
    repos_data = parsed_repos if isinstance(parsed_repos, list) else []

    profile = {
        'username': data.get('login', username),
        'name': data.get('name') or data.get('login', username),
        'bio': data.get('bio'),
        'avatar': data.get('avatar_url'),
        'profile_url': data.get('html_url', f'https://github.com/{username}'),
        'public_repos': data.get('public_repos', 0),
        'followers': data.get('followers', 0),
        'following': data.get('following', 0),
        'joined': (data.get('created_at') or '')[:10],
        'location': data.get('location'),
        'company': data.get('company'),
    }
    repos = [
        {
            'name': repo.get('name', 'N/A'),
            'description': repo.get('description') or 'No description',
            'stars': repo.get('stargazers_count', 0),
            'language': repo.get('language') or 'Unknown',
            'url': repo.get('html_url', '#'),
            'updated': (repo.get('updated_at') or '')[:10],
        }
        for repo in repos_data
        if isinstance(repo, dict)
    ]

    since = (date.today() - timedelta(days=365)).isoformat()
    login = profile['username']
    activity = {
        'since': since,
        'total_stars': sum(r['stars'] for r in repos),
        'commits_year': None,
        'prs_year': None,
        'merged_prs_year': None,
        'issues_year': None,
    }
    complete = True
    if headers and with_activity:
        detailed = True  # GraphQL returns every number at once
        year = year_activity(login, headers)
        complete = year is not None
        if year:
            activity.update(commits_year=year['commits'], prs_year=year['prs'],
                            merged_prs_year=year['merged'], issues_year=year['issues'])
    elif with_activity:
        activity['commits_year'] = search_count(
            f'author:{login} committer-date:>={since}', headers, 'commits'
        )
        activity['prs_year'] = search_count(
            f'is:pr author:{login} created:>={since}', headers
        )
        if detailed:
            activity['merged_prs_year'] = search_count(
                f'is:pr is:merged author:{login} created:>={since}', headers
            )
            activity['issues_year'] = search_count(
                f'is:issue author:{login} created:>={since}', headers
            )
        complete = activity['commits_year'] is not None and activity['prs_year'] is not None

    result = {
        'profile': profile,
        'repos': repos[:5],
        'activity': activity,
        'rate_limit_remaining': user_resp.headers.get('X-RateLimit-Remaining'),
    }
    try:
        result['rate_limit_remaining'] = int(result['rate_limit_remaining'])
    except (TypeError, ValueError):
        result['rate_limit_remaining'] = None

    _cache[key] = {
        'ts': time.time(),
        'ttl': CACHE_TTL if complete else RETRY_TTL,
        'data': result,
        'with_activity': with_activity,
        'detailed': detailed,
    }
    return result


@app.get('/')
def index():
    return render_template('index.html')


@app.get('/api/health')
@app.get('/health')
def health():
    return jsonify({'status': 'ok', 'service': 'github-stat-web'})


@app.get('/api/user/<username>')
def user_stats(username):
    if not is_valid_github_username(username):
        return jsonify({
            'error': 'Invalid GitHub username. Use letters, numbers and hyphens only (max 39 chars).'
        }), 400
    try:
        return jsonify(user_data(username, with_activity=True, detailed=True))
    except LookupError as exc:
        return jsonify({'error': str(exc)}), 404
    except PermissionError as exc:
        return jsonify({'error': str(exc)}), 429
    except requests.RequestException as exc:
        return jsonify({'error': f'Could not reach GitHub API: {exc}'}), 502
    except (ValueError, TypeError):
        return jsonify({'error': 'Unexpected response from GitHub API.'}), 502


@app.get('/api/leaderboard')
def leaderboard():
    raw = request.args.get('users', 'octocat,torvalds,bonssss')
    metric = request.args.get('metric', 'followers')
    if metric not in ('followers', 'stars', 'commits', 'prs', 'repos'):
        metric = 'followers'
    users = []
    for name in raw.split(','):
        name = name.strip().lstrip('@')
        if is_valid_github_username(name) and name.lower() not in [u.lower() for u in users]:
            users.append(name)
        if len(users) == 10:
            break
    if not users:
        return jsonify({'error': 'No valid GitHub usernames provided.'}), 400

    board_key = (tuple(u.lower() for u in users), metric)
    cached = _board_cache.get(board_key)
    if cached and time.time() - cached[0] < cached[2]:
        return jsonify(cached[1])

    need_activity = metric in ('commits', 'prs')
    entries = []
    for name in users:
        try:
            data = user_data(name, with_activity=need_activity)
            a = data['activity']
            p = data['profile']
            entries.append({
                'username': p['username'],
                'name': p['name'],
                'avatar': p['avatar'],
                'profile_url': p['profile_url'],
                'followers': p['followers'],
                'public_repos': p['public_repos'],
                'total_stars': a['total_stars'],
                'commits_year': a['commits_year'],
                'prs_year': a['prs_year'],
                'error': None,
            })
        except Exception as exc:
            entries.append({'username': name, 'error': str(exc)})

    def sort_key(entry):
        value = {
            'followers': entry.get('followers'),
            'stars': entry.get('total_stars'),
            'commits': entry.get('commits_year'),
            'prs': entry.get('prs_year'),
            'repos': entry.get('public_repos'),
        }[metric]
        return (value is None, -(value or 0))

    entries.sort(key=sort_key)
    for i, entry in enumerate(entries, 1):
        entry['rank'] = i
    result = {'metric': metric, 'entries': entries}
    complete = all(sort_key(entry)[0] is False for entry in entries)
    _board_cache[board_key] = (time.time(), result, 300 if complete else RETRY_TTL)
    return jsonify(result)


def is_owner() -> bool:
    """True when the request carries the leaderboard owner's key."""
    key = os.getenv('BOARD_ADMIN_KEY', '')
    sent = request.headers.get('Authorization', '').removeprefix('Bearer ')
    return bool(key) and hmac.compare_digest(sent.encode(), key.encode())


@app.errorhandler(board_store.StoreError)
def board_unavailable(exc):
    return jsonify({'error': str(exc)}), 503


@app.get('/api/board')
def shared_board():
    """The first ?limit= people on the shared leaderboard, plus the rank of ?user= wherever they stand."""
    metric = request.args.get('metric', 'followers')
    if metric not in METRIC_FIELDS:
        metric = 'followers'
    field = METRIC_FIELDS[metric]
    limit = request.args.get('limit', BOARD_PAGE, type=int)  # the default also covers non-numbers
    limit = min(max(limit, BOARD_PAGE), BOARD_LIMIT)
    # Highest first; people without a number go last, and ties are alphabetical.
    people = sorted(board.people(), key=lambda p: (p[field] is None, -(p[field] or 0), p['username'].lower()))
    for rank, person in enumerate(people, 1):
        person['rank'] = rank
    entries = people[:limit]
    viewed = request.args.get('user', '').lower()
    oldest = min(entries, key=lambda p: p['updated'], default=None)
    response = jsonify({
        'metric': metric,
        'entries': entries,
        'total': len(people),
        'viewed': next((p for p in people if p['username'].lower() == viewed), None),
        # The page asks for this person to be refreshed, so viewing the board stays fast.
        'stale': oldest['username'] if oldest and time.time() - oldest['updated'] > BOARD_STALE else None,
        'shared': board.shared,
    })
    response.headers['Cache-Control'] = 'no-store'
    return response


@app.post('/api/board/<username>')
def join_board(username):
    """Add someone, or refresh their numbers. The numbers always come from GitHub, never the browser."""
    if not is_valid_github_username(username):
        return jsonify({'error': 'Invalid GitHub username.'}), 400
    key = username.lower()
    saved, blocked, count = board.lookup(key)
    if blocked:
        if not is_owner():
            return jsonify({'error': f'@{username} was removed from the leaderboard by its owner.'}), 403
        board.unblock(key)
    if saved and time.time() - saved['updated'] < BOARD_FRESH:
        return jsonify({'username': saved['username']})
    if not saved and count >= BOARD_LIMIT:
        return jsonify({'error': 'The leaderboard is full.'}), 409
    try:
        data = user_data(username, with_activity=True, detailed=True)
    except LookupError as exc:
        if saved:  # the account was deleted or renamed
            board.remove(key)
        return jsonify({'error': str(exc)}), 404
    except PermissionError as exc:
        return jsonify({'error': str(exc)}), 429
    except (requests.RequestException, ValueError, TypeError):
        return jsonify({'error': 'Could not read this user from GitHub. Try again soon.'}), 502

    profile, activity = data['profile'], data['activity']
    person = {
        'username': profile['username'],
        'avatar': profile['avatar'],
        'followers': profile['followers'],
        'public_repos': profile['public_repos'],
        'total_stars': activity['total_stars'],
        'commits_year': activity['commits_year'],
        'prs_year': activity['prs_year'],
        'updated': int(time.time()),
    }
    if saved:  # keep the last known number when GitHub couldn't answer
        person = {k: saved.get(k) if v is None else v for k, v in person.items()}
    board.save(key, person)
    return jsonify({'username': person['username']})


@app.delete('/api/board/<username>')
def leave_board(username):
    """Owner only: remove someone and keep searches from adding them back."""
    if not is_owner():
        return jsonify({'error': 'That owner key is not correct.'}), 403
    if not is_valid_github_username(username):
        return jsonify({'error': 'Invalid GitHub username.'}), 400
    board.block(username.lower())
    return jsonify({'username': username})


CONTRIB_CELL = re.compile(
    r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*id="contribution-day-component-(\d+)-(\d+)"[^>]*data-level="(\d)"'
)


def parse_contributions(html: str):
    cells = CONTRIB_CELL.findall(html)
    days = {d: int(level) for d, _, _, level in cells}
    grid = [[0] * 53 for _ in range(7)]
    for d, weekday, week, level in cells:
        w, k = int(weekday), int(week)
        if 0 <= w < 7 and 0 <= k < 53:
            grid[w][k] = int(level)
    return days, grid


def scrape_contributions(login: str):
    """Read the public contribution calendar page; used when GraphQL isn't available."""
    try:
        resp = fetch(f'https://github.com/users/{login}/contributions', {})
        if resp.ok:
            return parse_contributions(resp.text)
    except requests.RequestException:
        pass
    return {}, [[0] * 53 for _ in range(7)]


def search_window(login: str, start: date, window: int, headers: dict) -> dict:
    """Window totals from REST search; used when no GitHub token is configured."""
    start_iso = start.isoformat()
    prev_end = (start - timedelta(days=1)).isoformat()
    prev_start = (start - timedelta(days=window)).isoformat()
    commits = search_count(f'author:{login} committer-date:>={start_iso}', headers, 'commits')
    commits_prev = search_count(
        f'author:{login} committer-date:{prev_start}..{prev_end}', headers, 'commits'
    )
    prs = search_count(f'is:pr author:{login} created:>={start_iso}', headers)
    merged = search_count(f'is:pr is:merged author:{login} created:>={start_iso}', headers)
    reviews = search_count(f'is:pr reviewed-by:{login} created:>={start_iso}', headers)

    daily, repos = Counter(), set()
    try:
        r = fetch('https://api.github.com/search/commits', headers,
                  {'q': f'author:{login} committer-date:>={start_iso}', 'per_page': 100})
        if r.ok and isinstance(r.json(), dict):
            for item in r.json().get('items', []):
                if not isinstance(item, dict):
                    continue
                dt = ((item.get('commit') or {}).get('committer') or {}).get('date', '')[:10]
                if dt:
                    daily[dt] += 1
                repo = (item.get('repository') or {}).get('name')
                if repo:
                    repos.add(repo)
    except (requests.RequestException, ValueError, TypeError):
        pass
    return {
        'commits': commits,
        'commits_prev': commits_prev,
        'prs': prs,
        'merged': merged,
        'reviews': reviews,
        'projects': len(repos) if repos else None,
        # Search returns at most 100 commits, so a busier window has no reliable daily split.
        'daily': daily if commits is not None and commits <= 100 else None,
    }


def activity_data(username: str, window: int = 30) -> dict:
    """Commit/PR snapshot for a day window + streaks + 53-week contribution heatmap."""
    key = (username.lower(), window)
    hit = _activity_cache.get(key)
    if hit and time.time() - hit[0] < hit[2]:
        return hit[1]

    headers = github_headers()
    base = user_data(username, with_activity=True)
    login = base['profile']['username']
    today = date.today()
    start = today - timedelta(days=window - 1)

    year = year_activity(login, headers)
    if year:
        days, grid = year['levels'], year['grid']
    else:
        days, grid = scrape_contributions(login)

    window_levels = [
        days.get((today - timedelta(days=i)).isoformat(), 0) for i in range(window - 1, -1, -1)
    ]
    active_days = sum(1 for v in window_levels if v > 0)

    # Current streak (allow today to be 0 if yesterday was active)
    offset = 1 if (days.get(today.isoformat(), 0) == 0
                   and days.get((today - timedelta(days=1)).isoformat(), 0) > 0) else 0
    streak = 0
    while days.get((today - timedelta(days=streak + offset)).isoformat(), 0) > 0:
        streak += 1

    # Best streak across the whole contribution calendar
    best = cur = 0
    prev_day = None
    for d in sorted(days):
        if days[d] > 0:
            cur = cur + 1 if prev_day and (date.fromisoformat(d) - date.fromisoformat(prev_day)).days == 1 else 1
            best = max(best, cur)
        else:
            cur = 0
        prev_day = d

    if headers:
        stats = github_graphql.window_activity(login, window, today, headers)
    else:
        stats = search_window(login, start, window, headers)
    complete = stats is not None and (not headers or year is not None)
    stats = stats or dict.fromkeys(('commits', 'commits_prev', 'prs', 'merged', 'reviews', 'projects'))
    commits, commits_prev = stats['commits'], stats['commits_prev']
    daily = stats.get('daily')

    if window <= 30 and daily:
        sparkline = [daily.get((today - timedelta(days=i)).isoformat(), 0)
                     for i in range(window - 1, -1, -1)]
    elif window > 30:
        step = (window + 51) // 52
        values = window_levels
        if year:
            values = [year['counts'].get((today - timedelta(days=i)).isoformat(), 0)
                      for i in range(window - 1, -1, -1)]
        sparkline = [sum(values[i:i + step]) for i in range(0, window, step)]
    else:
        sparkline = window_levels

    delta_pct = None
    if commits is not None and commits_prev:
        delta_pct = round((commits - commits_prev) / commits_prev * 100)
    per_active_day = round(commits / active_days, 1) if commits is not None and active_days else None

    result = {
        'username': login,
        'name': base['profile']['name'],
        'days': window,
        'period': f'{start.strftime("%d %b")} – {today.strftime("%d %b %Y")}',
        'commits': commits,
        'delta_pct': delta_pct,
        'per_active_day': per_active_day,
        'prs': stats['prs'],
        'merged': stats['merged'],
        'reviews': stats['reviews'],
        'projects': stats['projects'],
        'streak': streak,
        'best_streak': best,
        'active_days': active_days,
        'commits_year': base['activity'].get('commits_year'),
        'sparkline': sparkline,
        'heatmap': grid,
    }
    _activity_cache[key] = (time.time(), result, CACHE_TTL if complete else RETRY_TTL)
    return result


@app.get('/api/activity/<username>')
def activity_stats(username):
    if not is_valid_github_username(username):
        return jsonify({'error': 'Invalid GitHub username.'}), 400
    try:
        window = int(request.args.get('days', 30))
    except ValueError:
        window = 30
    if window not in (7, 30, 90, 365):
        window = 30
    try:
        return jsonify(activity_data(username, window))
    except LookupError as exc:
        return jsonify({'error': str(exc)}), 404
    except PermissionError as exc:
        return jsonify({'error': str(exc)}), 429
    except requests.RequestException as exc:
        return jsonify({'error': f'Could not reach GitHub API: {exc}'}), 502


if __name__ == '__main__':
    host = os.getenv('WEB_HOST', '127.0.0.1')
    port = int(os.getenv('WEB_PORT', 8000))
    app.run(host=host, port=port, debug=False)
