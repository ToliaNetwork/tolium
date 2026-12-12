# Load test bench

Headless 1.8.8 (protocol 47) bots that join the bench server, walk in small
circles and swing their arms, so movement, entity tracking and chunk sending run
under real load without real players.

## Run it

```bash
# 1. start the bench server (direct connection, port 25571, no proxy needed)
cd loadtest/server
java -Xms1G -Xmx2G -jar tolium.jar nogui

# 2. in another shell:
python ../bot.py --bots 400 --duration 120 --join-delay 0.1
```

Watch `loadtest/server/logs/latest.log` for `Can't keep up! Is the server
overloaded?` while it runs — zero occurrences means the tick thread never fell
behind. The bot summary prints joins, early leaves and their reasons.

## Results (first full runs, desktop, -Xmx2G, view-distance 6)

| Bots | Duration | Joined | Early leaves | "Can't keep up" |
|---|---|---|---|---|
| 50 | 60s | 50 | 0 | 0 |
| 150 | 90s | 150 | 2 | 0 |
| 300 | 120s | 300 | 90 → 13 after harness fix | 0 |
| 400 | 120s | 400 | 3 | 0 |

The early leaves at high counts are **harness-side** (`Bad packet id 3` during
login negotiation when the single-threaded Python event loop is saturated
draining chunk data), not server kicks — the server log shows no overload and
no non-decode-error disconnects. On a bigger host the harness, not the server,
is the limit. Real players also exercise combat packets (attacks, block
placement, projectiles) that these bots do not send yet.

## Layout

- `bot.py` — the clients (asyncio, no dependencies beyond the stdlib)
- `server/` — a direct-connect copy of the test server (port 25571,
  `bungeecord: false`). Its world, logs and jar are git-ignored; copy
  `tolium.jar` in from the build.
