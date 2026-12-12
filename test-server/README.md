# Tolium test server (Minecraft 1.8.8)

A local bench for the fork, wired into the network proxy as the server **`tolium`**.

| | |
|---|---|
| Port | **25570** (25565 proxy, 25566 lobby, 25567 pvp, 25568 parkour, 25569 practice, 30000 auth) |
| BungeeCord name | `tolium` - `servers:` entry in the proxy `config.yml` |
| Forwarding | proxy `ip_forward: true` + `spigot.yml` `settings.bungeecord: true`, `online-mode=false` |
| Memory | 1-2 GB (`start.bat`) |

## Running

`tolium.jar` in this folder is currently the **upstream PandaSpigot paperclip build**, so the bench is
usable before we have a fork build of our own.

To run our code instead:

```bash
cd "F:/Tolia Network/Tolium"
./panda setup      # first time only: fetches the Paper 1.8.8 submodule
./panda jar        # builds ./paperclip.jar in the repo root
cp paperclip.jar "test-server/tolium.jar"
```

Then double-click `start.bat`.

## Joining

Connect **through the proxy** (port 25565) and `/server tolium`. A direct connection to 25570 is
refused while `bungeecord: true` is set - that is the IP-forwarding guard, not a bug.

For standalone testing (no proxy), set `settings.bungeecord: false` in `spigot.yml` and connect
directly to `localhost:25570`.

## Notes

- The proxy only reads `servers:` at startup, so **restart the proxy** after adding or renaming an entry.
- Runtime output (`world*/`, `logs/`, `cache/`, the jar) is git-ignored; the configs here are tracked
  so the bench can be rebuilt from a clean clone.
