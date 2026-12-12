# Tolium

Tolium is Tolia Network's own Minecraft server software, made for PvP. It runs Minecraft 1.8.8 — the classic competitive PvP version — and is built to stay smooth with **300–400 players fighting at the same time**.

### ⬇ [Download the latest version](https://github.com/ToliaNetwork/tolium/releases/latest/download/tolium.jar)

## What it does

A normal Minecraft server spends most of its time on things a PvP arena never uses: generating terrain, spawning mobs, tracking weather, running redstone contraptions. Tolium removes all of that and puts the server's whole budget into players and combat:

- **Handles huge fights smoothly** — when hundreds of players are close together, the work of showing everyone to each other is split across multiple CPU cores instead of one.
- **Instant loading** — arena terrain is prepared once when the server starts, so joining a match never stutters.
- **Arenas can't be damaged** — explosions (TNT, C4) still hurt players, but they never destroy blocks. Maps stay exactly as they were built.
- **No background distractions** — no mob spawns, no villages, no weather, no hunger drain, no sleeping, no portals to other dimensions, no redstone machines ticking away in empty corners, and no new terrain generating while people play.
- **Clean fights** — dropped items are capped so a big battle can't bury the server, and things nobody can see don't waste server time.
- **Classic 1.8 combat** — knockback, bows, rods and potions behave the way competitive players expect. Food still heals when eaten; you just never go hungry.

The result: the server spends its time on players and combat — not on background systems a PvP match never uses.

## Requirements

- **Java 21 or newer** (not Java 8) — [get Java](https://adoptium.net/)
- **Minecraft 1.8.x** to join (1.8.8 recommended; 1.8.9 works too)
- A fast CPU — for 300+ players, single-core speed matters most
- About **2 GB of RAM** to test; more for large events

## Good to know

- Tolium is designed for pre-built PvP arenas that never change shape.
- Tricks that rely on removed systems (mob farms, portal travel, weather fights) simply don't exist on Tolium.

---
*Tolium is built on open-source Minecraft server software under the GPL-3.0 licence. Full source code and change history live in this repository.*
