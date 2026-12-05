"""Customer-profile persistence.

Two backends with the same interface:
- `RedisProfileStore` — Upstash Redis over its REST API (stdlib only). Durable and
  shared across devices; used whenever Redis credentials are in the environment.
- `FileProfileStore`  — a JSON file. Used locally and in tests. On Vercel this lives
  in /tmp, which is per-instance and ephemeral, so it is NOT durable there.

Redis layout: hash `dm:profiles` (field = profile id, value = profile JSON), plus
`dm:profiles:seeded` so the committed sample profiles are imported only once.
"""
from __future__ import annotations

import json
import os
import shutil
import urllib.request
from pathlib import Path
from typing import Any, Callable, Protocol

HASH_KEY = "dm:profiles"
SEEDED_KEY = "dm:profiles:seeded"


class ProfileStore(Protocol):
    durable: bool

    def list(self) -> list[dict]: ...
    def add(self, profile: dict) -> None: ...
    def delete(self, profile_id: str) -> bool: ...


class FileProfileStore:
    durable = False

    def __init__(self, path: Path, seed_path: Path | None = None):
        self.path, self.seed_path = Path(path), seed_path

    def list(self) -> list[dict]:
        if not self.path.exists() and self.seed_path and self.seed_path.exists() \
                and self.seed_path != self.path:
            shutil.copy(self.seed_path, self.path)
        if self.path.exists():
            return json.loads(self.path.read_text(encoding="utf-8"))
        return []

    def _write(self, profiles: list[dict]) -> None:
        self.path.write_text(json.dumps(profiles, indent=2, ensure_ascii=False), encoding="utf-8")

    def add(self, profile: dict) -> None:
        self._write(self.list() + [profile])

    def delete(self, profile_id: str) -> bool:
        profiles = self.list()
        kept = [p for p in profiles if p["id"] != profile_id]
        if len(kept) == len(profiles):
            return False
        self._write(kept)
        return True


def upstash_sender(url: str, token: str, timeout: float = 5.0) -> Callable[[list], Any]:
    """Return a function that runs one Redis command via the Upstash REST API."""
    def send(command: list) -> Any:
        req = urllib.request.Request(
            url.rstrip("/"), data=json.dumps(command).encode("utf-8"), method="POST",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        if "error" in body:
            raise RuntimeError(f"Redis error: {body['error']}")
        return body.get("result")
    return send


class RedisProfileStore:
    durable = True

    def __init__(self, send: Callable[[list], Any], seed_path: Path | None = None):
        self.send, self.seed_path = send, seed_path
        self._seeded = False

    def _seed_once(self) -> None:
        if self._seeded:
            return
        self._seeded = True
        # SET NX succeeds only the very first time, across all instances.
        if self.send(["SET", SEEDED_KEY, "1", "NX"]):
            for p in self._seed_profiles():
                self.send(["HSETNX", HASH_KEY, p["id"], json.dumps(p, ensure_ascii=False)])

    def list(self) -> list[dict]:
        self._seed_once()
        flat = self.send(["HGETALL", HASH_KEY]) or []
        profiles = [json.loads(v) for v in flat[1::2]]
        # Redis hashes are unordered. Undated sample profiles keep the seed file's
        # order and come first; everything saved later follows oldest → newest.
        seed_order = {p["id"]: i for i, p in enumerate(self._seed_profiles())}
        return sorted(profiles, key=lambda p: (
            p.get("created_at", ""), seed_order.get(p["id"], len(seed_order)), p["id"]))

    def _seed_profiles(self) -> list[dict]:
        if self.seed_path and self.seed_path.exists():
            return json.loads(self.seed_path.read_text(encoding="utf-8"))
        return []

    def add(self, profile: dict) -> None:
        self._seed_once()
        self.send(["HSET", HASH_KEY, profile["id"], json.dumps(profile, ensure_ascii=False)])

    def delete(self, profile_id: str) -> bool:
        self._seed_once()
        return bool(self.send(["HDEL", HASH_KEY, profile_id]))


def store_from_env(file_path: Path, seed_path: Path) -> ProfileStore:
    """Redis if credentials are set (Vercel's Upstash integration sets either pair)."""
    url = os.environ.get("KV_REST_API_URL") or os.environ.get("UPSTASH_REDIS_REST_URL")
    token = os.environ.get("KV_REST_API_TOKEN") or os.environ.get("UPSTASH_REDIS_REST_TOKEN")
    if url and token:
        return RedisProfileStore(upstash_sender(url, token), seed_path=seed_path)
    return FileProfileStore(file_path, seed_path=seed_path)
