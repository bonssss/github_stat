"""Local web UI for exploring GitHub stats (shares auth/validation with the Telegram bot)."""

import os
import re
import time
from collections import Counter
from datetime import date, timedelta
import requests
from flask import Flask, jsonify, render_template, request
from github_statbot import github_headers, is_valid_github_username

app = Flask(__name__)
TIMEOUT = 12
CACHE_TTL = 900  # 15 minutes, to protect the GitHub API rate limit
_cache = {}
_search_cache = {}
_activity_cache = {}
_board_cache = {}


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


def user_data(username: str, with_activity: bool = True, detailed: bool = False) -> dict:
    """Fetch (and cache) profile, repos and past-year activity for a user."""
    key = username.lower()
    cached = _cache.get(key)
    if cached and time.time() - cached['ts'] < CACHE_TTL \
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
    if with_activity:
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
    if cached and time.time() - cached[0] < 300:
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
    _board_cache[board_key] = (time.time(), result)
    return jsonify(result)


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


def activity_data(username: str, window: int = 30) -> dict:
    """Commit/PR snapshot for a day window + streaks + 53-week contribution heatmap."""
    key = (username.lower(), window)
    hit = _activity_cache.get(key)
    if hit and time.time() - hit[0] < CACHE_TTL:
        return hit[1]

    headers = github_headers()
    base = user_data(username, with_activity=True)
    login = base['profile']['username']
    today = date.today()
    start = today - timedelta(days=window - 1)
    start_iso = start.isoformat()
    prev_end = (start - timedelta(days=1)).isoformat()
    prev_start = (start - timedelta(days=window)).isoformat()

    days, grid = {}, [[0] * 53 for _ in range(7)]
    try:
        resp = fetch(f'https://github.com/users/{login}/contributions', {})
        if resp.ok:
            days, grid = parse_contributions(resp.text)
    except requests.RequestException:
        pass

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

    if window <= 30 and commits is not None and commits <= 100 and daily:
        sparkline = [daily.get((today - timedelta(days=i)).isoformat(), 0)
                     for i in range(window - 1, -1, -1)]
    elif window > 30:
        step = (window + 51) // 52
        sparkline = [sum(window_levels[i:i + step]) for i in range(0, window, step)]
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
        'prs': prs,
        'merged': merged,
        'reviews': reviews,
        'projects': len(repos) if repos else None,
        'streak': streak,
        'best_streak': best,
        'active_days': active_days,
        'commits_year': base['activity'].get('commits_year'),
        'sparkline': sparkline,
        'heatmap': grid,
    }
    _activity_cache[key] = (time.time(), result)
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
