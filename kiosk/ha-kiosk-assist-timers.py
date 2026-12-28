"""Read-only display projection of the connected panel's Wyoming Assist timer events.

HA owns the timers and routes events only to their originating device. Wyoming has no
snapshot/replay, so this process never persists timer state across a lost voice connection.
The private, atomic runtime snapshot survives a UI restart while voice stays connected.
"""

import json
import os
import re
import tempfile
import threading
import time

SNAPSHOT = "/run/ha-kiosk-voice/assist-timers.json"
HEARTBEAT_SECONDS = 2
# HA's Wyoming satellite sends a ping every 2 seconds with a 5-second timeout. Do not
# keep a paused timer forever if the socket is silently broken but not yet closed.
CONNECTION_TIMEOUT = 12
MAX_TIMERS = 32
MAX_SECONDS = 366 * 86400
EVENTS = {"timer-started", "timer-updated", "timer-cancelled", "timer-finished"}


class AssistTimers:
    def __init__(self, path=SNAPSHOT, *, monotonic=time.monotonic, wall=time.time):
        self.path = path
        self.monotonic = monotonic
        self.wall = wall
        self.lock = threading.Lock()
        self.connection = None
        self.last_seen = None
        self.timers = {}
        self.ended = {}
        self.seen = {}
        # No attempted restoration of a previous voice process's state.
        self._write([])

    def _clear(self):
        self.timers.clear()
        self.ended.clear()
        self.seen.clear()

    def _check_liveness(self, now):
        if self.last_seen is not None and now - self.last_seen > CONNECTION_TIMEOUT:
            self._clear()
            self.last_seen = None

    def connect(self, conn):
        with self.lock:
            now = self.monotonic()
            self._check_liveness(now)
            if self.connection is not conn:
                self._clear()
                self.connection = conn
            self.last_seen = now
            self._publish(now)

    def activity(self, conn):
        with self.lock:
            if conn is self.connection:
                now = self.monotonic()
                self._check_liveness(now)
                self.last_seen = now

    def disconnect(self, conn):
        with self.lock:
            if conn is self.connection:
                self.connection = None
                self.last_seen = None
                self._clear()
                self._write([])

    def event(self, conn, kind, data):
        with self.lock:
            if conn is not self.connection or kind not in EVENTS or not isinstance(data, dict):
                return
            now = self.monotonic()
            self._check_liveness(now)
            self.last_seen = now
            timer_id = data.get("id")
            if not isinstance(timer_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", timer_id):
                return
            if kind in ("timer-cancelled", "timer-finished"):
                self.timers.pop(timer_id, None)
                self.ended[timer_id] = None
                # TCP events are ordered; keep a bounded tombstone list for duplicate terminal
                # or late start/update messages without ever leaking another panel's state.
                if len(self.ended) > 128:
                    self.ended.pop(next(iter(self.ended)))
                self._publish(now)
                return
            if timer_id in self.ended:
                return
            seconds = data.get("total_seconds")
            if type(seconds) is not int or not 0 <= seconds <= MAX_SECONDS:
                return
            old = self.timers.get(timer_id)
            if kind == "timer-started":
                if timer_id in self.seen or not seconds:
                    return
                name = data.get("name")
                name = (
                    "".join(c for c in name if c.isprintable()).strip()[:100]
                    if isinstance(name, str)
                    else ""
                )
                active, total = True, seconds
            else:
                active = data.get("is_active")
                if type(active) is not bool:
                    return
                # HA 2026.12 Wyoming TimerUpdated.total_seconds is *remaining*, unlike STARTED.
                # An update after reconnect identifies the local timer but has no name/duration.
                name = old["name"] if old else ""
                total = max(old["total"], seconds) if old and old["total"] is not None else None
            if not seconds:
                self.timers.pop(timer_id, None)
                self._publish(now)
                return
            if old is None and len(self.timers) >= MAX_TIMERS:
                return
            self.seen[timer_id] = None
            if len(self.seen) > 128:
                self.seen.pop(next(iter(self.seen)))
            self.timers[timer_id] = {
                "name": name,
                "active": active,
                "total": total,
                "seconds": seconds,
                "at": now,
            }
            self._publish(now)

    def _publish(self, now):
        self._check_liveness(now)
        rows = []
        for timer_id, timer in list(self.timers.items()):
            remaining = timer["seconds"] - (now - timer["at"] if timer["active"] else 0)
            if remaining <= 0:
                # Hide a locally elapsed timer, but HA still owns FINISHED. A subsequent
                # authoritative add-time/update can restore it (unlike cancellation).
                self.timers.pop(timer_id)
                continue
            rows.append(
                {
                    "id": timer_id,
                    "name": timer["name"],
                    "active": timer["active"],
                    "remaining_ms": max(1, round(remaining * 1000)),
                    "total_ms": timer["total"] * 1000 if timer["total"] is not None else None,
                }
            )
        self._write(rows)

    def _write(self, rows):
        # RuntimeDirectory is mode 0700 and the snapshot is mode 0600. No MQTT, HA
        # global polling, audio, tokens, network requests, or durable filesystem records.
        temp = None
        try:
            if not rows:
                try:
                    os.unlink(self.path)
                except FileNotFoundError:
                    pass
                return
            fd, temp = tempfile.mkstemp(prefix=".assist-timers-", dir=os.path.dirname(self.path))
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(
                    {"version": 1, "observed_ms": round(self.wall() * 1000), "timers": rows},
                    f,
                    ensure_ascii=True,
                    separators=(",", ":"),
                )
            os.replace(temp, self.path)
        except OSError:
            # A display failure must not interrupt voice, audio or the Wyoming connection.
            # A missed heartbeat makes the native UI discard the stale snapshot.
            pass
        finally:
            if temp is not None:
                try:
                    os.unlink(temp)
                except OSError:
                    pass

    def heartbeat(self):
        with self.lock:
            self._publish(self.monotonic())

    def run(self):
        while True:
            time.sleep(HEARTBEAT_SECONDS)
            self.heartbeat()
