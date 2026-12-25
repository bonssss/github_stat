"""Activity numbers from GitHub's GraphQL API, which answers in one request what REST search needs ten for."""

from collections import Counter
from datetime import date, datetime, timedelta, timezone

import requests

URL = 'https://api.github.com/graphql'
TIMEOUT = 20
LEVELS = {'NONE': 0, 'FIRST_QUARTILE': 1, 'SECOND_QUARTILE': 2, 'THIRD_QUARTILE': 3, 'FOURTH_QUARTILE': 4}

# Commits come from the contribution graph, which doesn't count copies in forks. PRs and issues
# come from search, because the contribution graph leaves some of them out.
YEAR_QUERY = '''
query($login: String!, $prs: String!, $merged: String!, $issues: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      contributionCalendar {
        weeks { contributionDays { date weekday contributionCount contributionLevel } }
      }
    }
  }
  prs: search(query: $prs, type: ISSUE, first: 1) { issueCount }
  merged: search(query: $merged, type: ISSUE, first: 1) { issueCount }
  issues: search(query: $issues, type: ISSUE, first: 1) { issueCount }
}'''

WINDOW_QUERY = '''
query($login: String!, $from: DateTime!, $to: DateTime!, $prevFrom: DateTime!, $prevTo: DateTime!,
      $prs: String!, $merged: String!, $reviews: String!) {
  user(login: $login) {
    current: contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      totalRepositoriesWithContributedCommits
      commitContributionsByRepository(maxRepositories: 100) {
        contributions(first: 31) { nodes { occurredAt commitCount } }
      }
    }
    previous: contributionsCollection(from: $prevFrom, to: $prevTo) { totalCommitContributions }
  }
  prs: search(query: $prs, type: ISSUE, first: 1) { issueCount }
  merged: search(query: $merged, type: ISSUE, first: 1) { issueCount }
  reviews: search(query: $reviews, type: ISSUE, first: 1) { issueCount }
}'''


def _run(query: str, variables: dict, headers: dict) -> dict | None:
    """Return the query's data, or None when GitHub could not answer."""
    try:
        resp = requests.post(URL, headers=headers, timeout=TIMEOUT,
                             json={'query': query, 'variables': variables})
        resp.raise_for_status()
        body = resp.json()
    except (requests.RequestException, ValueError):
        return None
    # Organizations have no contribution graph: GitHub reports NOT_FOUND but still sends the rest.
    if any(error.get('type') != 'NOT_FOUND' for error in body.get('errors') or []):
        return None
    return body.get('data')


def year_activity(login: str, since: str, headers: dict) -> dict | None:
    """Past-year totals plus the contribution calendar."""
    data = _run(YEAR_QUERY, {
        'login': login,
        'prs': f'is:pr author:{login} created:>={since}',
        'merged': f'is:pr is:merged author:{login} created:>={since}',
        'issues': f'is:issue author:{login} created:>={since}',
    }, headers)
    if data is None:
        return None

    contributions = (data.get('user') or {}).get('contributionsCollection')
    levels, counts, grid = {}, {}, [[0] * 53 for _ in range(7)]
    if contributions:
        # Keep the newest 53 weeks; the calendar can span 54.
        for week, days in enumerate(contributions['contributionCalendar']['weeks'][-53:]):
            for day in days['contributionDays']:
                level = LEVELS.get(day['contributionLevel'], 0)
                levels[day['date']] = level
                counts[day['date']] = day['contributionCount']
                grid[day['weekday']][week] = level
    return {
        'commits': contributions['totalCommitContributions'] if contributions else None,
        'prs': data['prs']['issueCount'],
        'merged': data['merged']['issueCount'],
        'issues': data['issues']['issueCount'],
        'levels': levels,
        'counts': counts,
        'grid': grid,
    }


def window_activity(login: str, window: int, today: date, headers: dict) -> dict | None:
    """Totals for the last `window` days, and commits for the same span before that."""
    start = today - timedelta(days=window - 1)
    since = start.isoformat()
    data = _run(WINDOW_QUERY, {
        'login': login,
        'from': f'{since}T00:00:00Z',
        'to': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'prevFrom': f'{start - timedelta(days=window)}T00:00:00Z',
        'prevTo': f'{start - timedelta(days=1)}T23:59:59Z',
        'prs': f'is:pr author:{login} created:>={since}',
        'merged': f'is:pr is:merged author:{login} created:>={since}',
        'reviews': f'is:pr reviewed-by:{login} created:>={since}',
    }, headers)
    if data is None:
        return None

    user = data.get('user')
    daily = Counter()
    if user:
        for repo in user['current']['commitContributionsByRepository']:
            for node in repo['contributions']['nodes']:
                daily[node['occurredAt'][:10]] += node['commitCount']
    return {
        'commits': user['current']['totalCommitContributions'] if user else None,
        'commits_prev': user['previous']['totalCommitContributions'] if user else None,
        'projects': user['current']['totalRepositoriesWithContributedCommits'] if user else None,
        'prs': data['prs']['issueCount'],
        'merged': data['merged']['issueCount'],
        'reviews': data['reviews']['issueCount'],
        'daily': daily,
    }
