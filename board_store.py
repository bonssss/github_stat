"""Storage for the shared leaderboard: Upstash Redis when configured, otherwise this process's memory."""

import json
import os

import requests

PEOPLE = 'board:people'  # hash: lowercase username -> JSON with their numbers
BLOCKED = 'board:blocked'  # set: usernames the owner removed
TIMEOUT = 8


class StoreError(Exception):
    """The database could not be reached or refused a command."""


class RedisStore:
    """Talks to Upstash's REST API, so no Redis package or open connection is needed."""

    shared = True

    def __init__(self, url: str, token: str):
        self.url = url.rstrip('/') + '/pipeline'
        self.headers = {'Authorization': f'Bearer {token}'}

    def _run(self, *commands: list) -> list:
        try:
            resp = requests.post(self.url, headers=self.headers, json=commands, timeout=TIMEOUT)
            resp.raise_for_status()
            replies = resp.json()
            return [reply['result'] for reply in replies]  # a failed command has 'error' instead
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            # Not chained into the message: the text could reach visitors.
            raise StoreError('The leaderboard database is not answering.') from exc

    def people(self) -> list[dict]:
        flat = self._run(['HGETALL', PEOPLE])[0] or []
        return [json.loads(value) for value in flat[1::2]]  # key, value, key, value...

    def lookup(self, key: str) -> tuple[dict | None, bool, int]:
        """Return (saved person, blocked?, number of people on the board)."""
        person, blocked, count = self._run(['HGET', PEOPLE, key], ['SISMEMBER', BLOCKED, key], ['HLEN', PEOPLE])
        return (json.loads(person) if person else None), bool(blocked), count

    def save(self, key: str, person: dict) -> None:
        self._run(['HSET', PEOPLE, key, json.dumps(person)])

    def remove(self, key: str) -> None:
        self._run(['HDEL', PEOPLE, key])

    def block(self, key: str) -> None:
        self._run(['SADD', BLOCKED, key], ['HDEL', PEOPLE, key])

    def unblock(self, key: str) -> None:
        self._run(['SREM', BLOCKED, key])


class MemoryStore:
    """For local development: works without a database, but empties on restart."""

    shared = False

    def __init__(self):
        self._people, self._blocked = {}, set()

    def people(self):
        return list(self._people.values())

    def lookup(self, key):
        return self._people.get(key), key in self._blocked, len(self._people)

    def save(self, key, person):
        self._people[key] = person

    def remove(self, key):
        self._people.pop(key, None)

    def block(self, key):
        self._blocked.add(key)
        self.remove(key)

    def unblock(self, key):
        self._blocked.discard(key)


def connect():
    # Vercel's Upstash integration sets the KV_ names; Upstash's own console uses the others.
    url = os.getenv('KV_REST_API_URL') or os.getenv('UPSTASH_REDIS_REST_URL')
    token = os.getenv('KV_REST_API_TOKEN') or os.getenv('UPSTASH_REDIS_REST_TOKEN')
    return RedisStore(url, token) if url and token else MemoryStore()
