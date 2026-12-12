# Tolium

**Tolium is Tolia Network's Paper 1.8.8 server fork, built on [PandaSpigot](https://github.com/hpfxd/PandaSpigot).** It exists for one purpose: a PvP-only network where the arenas are static, pre-built and never change shape, and the server should still hold 300–400 players without lagging. If the world never changes, the server should never do world work during play — that idea drives every change below.

> **A note on versions:** there is no "Paper 1.8.9". Minecraft 1.8.8 and 1.8.9 share protocol 47 and a 1.8.9 client joins a 1.8.8 server directly (1.8.9 was a client-only fix), so the last 1.8 server line is **1.8.8** (`PaperMC/Paper-archive`, branch `ver/1.8.8`).

## What Tolium changes over PandaSpigot

Five patches (`0140`–`0144` in `patches/server/`), all following the project's `// Tolium start` / `// Tolium end` comment style:

| Patch | What it does |
|---|---|
| `0140-Tolium-options-...` | New per-world config options (see below) |
| `0141-Tolium-explosions-...` | **Explosions no longer remove blocks** when `explosionBlockDamage: false`. Entities still take damage and knockback exactly as before, but the block search, lighting updates and chunk saving an explosion causes are skipped entirely. |
| `0142-Tolium-pin-chunks-...` | **Chunk pinning + preload.** `pinChunks` makes a world never unload a chunk; `preloadChunks` loads every chunk that already exists on disk during startup, before any player connects. Together they remove all chunk loading during gameplay. |
| `0143-Tolium-entity-activation-...` | **Entity activation range + dropped-item cap.** Non-player entities with no player within `entityActivationRange` blocks don't tick (players and primed TNT always do). Dropped items are tracked and the oldest are removed past `maxDroppedItems`. |
| `0144-Tolium-cache-chunk-maps-...` | **Chunk packet caching on by default** (`cache-chunk-maps`), plus a guard that disables caching while anti-xray is on (obfuscation rewrites the cached bytes per packet). A prepared chunk is built once and reused for every player entering it. |
| `0145-Tolium-disable-villages-...` | **Villages, weather, sleeping and hunger can be disabled** (`disableVillages`, `disableWeather`, `disableSleeping`, `disableHunger`; all on by default in Tolium). Weather stays clear (plugin lightning still works), beds refuse entry and can't skip time, the hunger bar stays full with no starvation (food items still work; no passive healing). |
| `0146-Tolium-disable-Nether-...` | **Nether and End worlds are never created** (`disableNether`, `disableEnd`; on by default). Portals lead nowhere. |
| `0147-Tolium-disable-world-...` | **No world generation, no natural spawning, no redstone** (`disableWorldGeneration`, `disableMobSpawning`, `disableRedstone`; on by default). Ungenerated chunks come back empty; the natural spawner and mob-spawner blocks produce nothing; wires/torches/diodes/comparators/pistons/dispensers/hoppers stay frozen in their loaded state. Also rebrands the server name shown in the log banner and `/version` to **Tolium**, and `./panda jar` now also writes `tolium.jar`. |
| `0148-Tolium-parallel-entity-...` | **Parallel entity tracker** (`entityTrackerThreads`; default `1` = vanilla single-threaded). Adapted from NachoSpigot's public `async-entity-tracker` implementation: entries split by stride across worker threads (scan, then send; main thread takes a slice and joins by latch). This is the scaling feature for hundreds of players in one place. Verified live: 400 bots held with the tracker enabled and zero tick-overload warnings. |
| `0149-Tolium-allow-worker-...` | Allows the parallel tracker to call `EntityTrackerEntry.updatePlayer` from worker threads (comments out Spigot's `AsyncCatcher` guard for that one call, same as NachoSpigot). Entries are stride-partitioned so each is touched by one thread at a time. |

### New settings (`pandaspigot.yml`, per-world)

```yaml
worlds:
  default:
    explosionBlockDamage: false   # true = vanilla behaviour
    pinChunks: true               # never unload chunks
    preloadChunks: true           # load all chunks on disk at startup
    entityActivationRange: 64     # blocks; -1 disables
    maxDroppedItems: 512          # oldest removed past this; -1 disables
    disableVillages: true         # villages/sieges never tick
    disableWeather: true          # weather stays clear
    disableSleeping: true         # beds refuse entry; no time skip
    disableHunger: true           # full bar, no starvation (see patch notes)
    disableWorldGeneration: true  # ungenerated chunks are void (needs pre-built worlds)
    disableMobSpawning: true      # no natural spawns; spawner blocks produce nothing
    disableRedstone: true         # redstone logic frozen in its loaded state
    entityTrackerThreads: 4       # 1 = vanilla single-threaded tracking
```

Existing PandaSpigot options worth knowing about: `disableEntityAi`, `disableChunkSaving`, `smoothTeleportation`, `optimizeLiquidExplosions`, and the entity tracking ranges (`playerTrackingRange`, `monsterTrackingRange`, `monsterActivationRange`, `animalTrackingRange`, `miscTrackingRange`, `otherTrackingRange`).

### What is deliberately NOT changed

- **No gameplay mechanics were removed.** Sleeping, hunger, weather, villagers, redstone, portals, etc. all still exist; see the "Status" section below. We tuned the world-work paths first.
- **Player tracking range stays at full distance.** Shortening it would save CPU but make enemies pop in and out of existence in PvP.
- **Mob classes stay.** Launchpads and kill effects spawn real mobs (chicken, bat, silverfish, horse, villager, iron golem, …), so deleting mob code would break them. Their AI can be disabled with `disableEntityAi`.
- **The block registry is untouched.** Arenas already contain those block IDs; only behaviour (ticking, breaking) is gated.

## Test server

`test-server/` is a runnable bench for the fork, already wired to the network's BungeeCord proxy:

| | |
|---|---|
| Port | **25570** |
| BungeeCord name | `tolium` → `localhost:25570` in the proxy's `config.yml` |
| Jar | `tolium.jar` — currently a Tolium build (`paperclip.jar` copied over after `./panda jar`) |
| Settings | `pandaspigot.yml`, `spigot.yml`, `bukkit.yml`, `server.properties` tuned for static arenas (no mob spawning, no growth, no saving, 6-chunk view distance, 40 chunks/tick) |

Join **through the proxy** (25565) and `/server tolium`. A direct connection to 25570 is refused while `bungeecord: true` is set — that's the IP-forwarding guard, not a bug. For standalone testing set `settings.bungeecord: false` in `spigot.yml`.

BungeeCord only reads `servers:` at startup, so **restart the proxy** after adding or renaming an entry.

## Building

Requires **JDK 17+**, Git, `patch`, `curl` and a Bash-compatible shell. Run the built jar on **Java 21 or newer, not Java 8** — verified booting on JDK 25 (the bytecode itself remains Java 8-compatible, but Tolium targets modern runtimes for the GC and Netty wins).

```bash
./panda setup   # first time: remaps + decompiles vanilla 1.8.8 and applies all patches
./panda patch   # re-apply patches after pulling upstream
./panda jar     # builds ./paperclip.jar
./panda rb      # rebuild patch files from the work trees
```

Patch workflow: edit in `PandaSpigot-Server` / `PandaSpigot-API`, commit there, run `./panda rb` at the root, then commit the regenerated files in `patches/`. Only push from the repository root.

### Windows build note

The upstream scripts hand native Windows tools (`java`, `git`, `curl`) POSIX paths like `/f/Tolia Network/...`, which those tools cannot open, so `./panda setup` fails part-way on a stock Windows setup. Two workarounds, both used for the first successful build here:

1. Pre-seed `base/mc-dev/1.8.8.jar` (the vanilla server jar, MD5 must match `BuildData/info.json`) in case the in-script download stalls.
2. Session-local shims in front of `java`/`jar`/`javac`/`git`/`curl` that translate leading `/f/...` arguments to `F:/...`. Alternatively run the whole thing under WSL.

None of this is committed — it's an environment workaround, not a fork change.

## Status

Done:
- [x] All five patches above, compiling and producing a working `paperclip.jar`
- [x] Tuned test-server configs (`pandaspigot.yml`, `spigot.yml`, `bukkit.yml`, `server.properties`)
- [x] Proxy registration as `tolium` on port 25570
- [x] **Load test**: 400 headless bots held for 2 minutes with **zero** `Can't keep up`
      warnings (see `loadtest/README.md`). The few early drops are harness-side, not server kicks.
- [x] **Feature removal (core set)**: villages, weather, sleeping, hunger, Nether, End,
      world generation, natural spawning and redstone are all off by default (see patch table).
      Deeper cuts (enchanting/brewing/crafting/XP/statistics) remain available if wanted.
- [x] **Branding**: server name is now Tolium (log banner, `/version`), and `./panda jar`
      also writes `tolium.jar`. The config file keeps its upstream name `pandaspigot.yml`
      (renaming it would silently reset tuning on existing servers).

Not done yet (deliberately):
- [ ] **Heavier combat simulation.** The bots walk and swing but do not attack or place blocks yet.
- [ ] **Plugin changes.** The PvP plugin itself (per-tick tasks, world entity scans) has known hot spots that were deliberately left untouched here. Later, on purpose.

## Licence & upstream

Tolium is a fork of **PandaSpigot** (GPL-3.0), which is itself a fork of **Paper** 1.8.8, which extends **Spigot**. Upstream copyright notices are preserved; the original PandaSpigot README follows below.

---

# PandaSpigot [![Build](https://img.shields.io/github/actions/workflow/status/hpfxd/PandaSpigot/build.yml?branch=master&label=Build)](https://github.com/hpfxd/PandaSpigot/actions/workflows/build.yml) [![Discord](https://img.shields.io/discord/1048733138655924274?label=Discord)](https://discord.gg/m6vCCX6Hvr) [![Servers](https://img.shields.io/bstats/servers/15154?label=Servers)](https://bstats.org/plugin/bukkit/PandaSpigot/15154)
Fork of Paper for 1.8.8 focused on improved performance and stability.

## Highlights
- **Backported API enhancements from newer versions**
    - Native Adventure API
    - ServerTickStartEvent & ServerTickEndEvent
    - PlayerChunkLoadEvent & PlayerChunkUnloadEvent
    - PlayerHandshakeEvent
    - EntityMoveEvent

- **Greatly improved network performance**
    - **Updating to Netty 4.1** offers the ability to use newer Java versions with epoll on Linux.
    - **Improved flush handling** to massively improve entity tracker performance.
    - **Support for Unix domain sockets** to avoid the overhead of TCP when using a proxy on the same machine.

- **More configuration options**, such as:
    - Customizable knockback
    - World and player data saving

See a full list of patches [here](./patches/).

## Using
You can download the latest pre-built server JAR by clicking the download button below.  
[![Download](https://custom-icon-badges.demolab.com/badge/-Download-blue?style=for-the-badge&logo=download&logoColor=white)](https://downloads.hpfxd.com/v2/projects/pandaspigot/versions/1.8.8/builds/latest/downloads/paperclip)

For support, please join our [Discord](https://discord.gg/m6vCCX6Hvr).

## API 
See our API patches [here](./patches/api/).  
[![Javadocs](https://repo.hpfxd.com/api/badge/latest/releases/com/hpfxd/pandaspigot/pandaspigot-api?name=Javadocs)](https://repo.hpfxd.com/javadoc/releases/com/hpfxd/pandaspigot/pandaspigot-api/1.8.8-R0.1-SNAPSHOT/raw/index.html)
<details>
<summary>Maven</summary>

```xml
<repositories>
    <repository>
        <id>hpfxd-repo</id>
        <url>https://repo.hpfxd.com/releases/</url>
    </repository>
</repositories>

<dependencies>
    <dependency>
        <groupId>com.hpfxd.pandaspigot</groupId>
        <artifactId>pandaspigot-api</artifactId>
        <version>1.8.8-R0.1-SNAPSHOT</version>
        <scope>provided</scope>
    </dependency>
</dependencies>
```
</details>

<details>
<summary>Gradle (kts)</summary>

```kotlin
repositories {
    mavenCentral()
    maven(url = "https://repo.hpfxd.com/releases/")
}

dependencies {
    compileOnly("com.hpfxd.pandaspigot:pandaspigot-api:1.8.8-R0.1-SNAPSHOT")
}
```

</details>

## Requirements
To work with PandaSpigot, you will need:
- JDK 17 or higher
- Git
- Bash

🧩 Although JDK 17 is required for building, the compiled JAR remains fully compatible with Java 8.

### Panda Bash build script
The `panda` Bash script is the entry point for setup, patching, and builds.
Run it from a Bash-compatible shell on your platform. Run `./panda` without
arguments to print its command list.

Normal commands:

| Command | Description |
| --- | --- |
| `rb`, `rebuild` | Rebuild patches, can be called from anywhere. |
| `setup` | Remap, decompile, and patch Minecraft. Can be run from anywhere. |
| `p`, `patch` | Apply all patches to the project without building it. Can be run from anywhere. |
| `j`, `jar` | Build the project, `paperclip.jar` will be output. Can be run from anywhere. |
| `c`, `clean` | Removes build files under `PandaSpigot-API`, `PandaSpigot-Server`. |
| `dc`, `distclean` | Removes all generated files, `PandaSpigot-API`, `PandaSpigot-Server`, `base`, and `work`. |
| `con`, `continue` | Shortcut command for running `git am --continue` or `git rebase --continue`. |

Commands that require `. ./panda install` first:

| Command | Description |
| --- | --- |
| `r`, `root` | Change directory to the root of the project. |
| `a`, `api` | Move to the `PandaSpigot-API` directory. |
| `s`, `server` | Move to the `PandaSpigot-Server` directory. |
| `e`, `edit` | Use to edit a specific patch, give it the argument `server` or `api` respectively to edit the correct project. Use the argument `continue` after the changes have been made to finish and rebuild patches. Can be called from anywhere. |
| `install` | Add an alias to `$RCPATH` to allow full functionality of this script. |

Install the default `panda` alias with:

```bash
. ./panda install
```

You can also provide a custom alias name:

```bash
. ./panda install example
```

`PandaSpigot-API` and `PandaSpigot-Server` are generated work trees created by
the build scripts. The patch creation process follows Paper's contributing guide,
which is linked below; `./panda rb` is the PandaSpigot command that saves those
work tree commits back into `patches/api` and `patches/server`.

### Patch workflow
PandaSpigot uses a patch-based workflow. Changes are committed once inside the
generated work tree, then committed again from the repository root after the
patch files are rebuilt.

Use this order:

1. Make your changes in `PandaSpigot-API` or `PandaSpigot-Server`.
2. Commit those changes inside that generated work tree.
3. Return to the repository root and run `./panda rb`.
4. Review the regenerated files in `patches/api` or `patches/server`.
5. Commit the regenerated patch files from the repository root.

Only push commits from the repository root. Do not push or pull from
`PandaSpigot-API` or `PandaSpigot-Server`; their commits are only used to create
patch files. Commit work tree changes before rebuilding or reapplying patches,
because those commands can reset the generated work trees.

## Contributing
You can mostly follow [Paper's contributing guide](https://github.com/PaperMC/Paper-archive/blob/ver/1.16.5/CONTRIBUTING.md), just remember:
- Multi-line changes start with `// PandaSpigot start` and end with `// PandaSpigot end`
- If the change isn't obvious, add a small explanation like this: `// PandaSpigot start - reason`
- One-line changes should have `// PandaSpigot` at the end of the line.
- Follow Java code style (aka. Oracle style), with some exceptions:
  - If you are modifying upstream files, keep your diff size minimal. Going over 80 characters per line is fine to make this happen.
  - When in doubt or the code around your change is in a clearly different style, use the same style as the surrounding code.

When contributing, please think about the side effects of any changes you write.
Plugin compatibility is important, and we wish to minimize any breakage.

Please do not open pull requests for features that you cannot justify the existence of,
and the added maintenance costs of that come along with them. If you are thinking of
adding a feature that may be controversial, please open an issue first!
