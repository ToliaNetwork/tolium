#!/usr/bin/env python3
"""Tolium load-test bot: headless Minecraft 1.8.8 (protocol 47) clients.

Joins the bench server in offline mode, walks in small circles and swings its arm,
so the server's movement, tracking and chunk code runs under real load without
needing real players. It reports how many bots stayed connected and why any left.

Usage:
    python loadtest/bot.py --bots 100 --duration 120
    python loadtest/bot.py --bots 400 --duration 60 --host 127.0.0.1 --port 25571

The server log is the other half of the signal: watch it for
"Can't keep up! Is the server overloaded?" while this runs.
"""

import argparse
import asyncio
import math
import struct
import sys
import time
import zlib

PROTOCOL = 47


def encode_varint(n: int) -> bytes:
    out = bytearray()
    n &= 0xFFFFFFFF
    while True:
        chunk = n & 0x7F
        n >>= 7
        if n:
            out.append(chunk | 0x80)
        else:
            out.append(chunk)
            return bytes(out)


def decode_varint(buf: bytes, pos: int):
    """Returns (value, new_pos) or (None, pos) if the buffer is incomplete."""
    result = 0
    shift = 0
    while True:
        if pos >= len(buf):
            return None, pos
        byte = buf[pos]
        pos += 1
        result |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return result, pos
        shift += 7
        if shift >= 35:
            raise ValueError("varint too long")


def encode_string(text: str) -> bytes:
    data = text.encode("utf-8")
    return encode_varint(len(data)) + data


class Connection:
    """One bot's protocol state: framing, compression, login -> play."""

    def __init__(self, name: str, host: str, port: int, stats: dict):
        self.name = name
        self.host = host
        self.port = port
        self.stats = stats
        self.threshold = -1  # -1 = compression not negotiated yet
        self.in_play = False
        self.play_since = 0.0
        self.sent_log = []  # Tolium debug: recent (time, packet_id, threshold) we sent
        self.debug_threshold_at = None
        self.entity_id = -1
        self.spawn = None  # (x, y, z) from the first position packet
        self.alive = True
        self.read_buf = bytearray()
        self.reader = None
        self.writer = None
        self.angle = 0.0

    def frame(self, packet_id: int, payload: bytes = b"") -> bytes:
        data = encode_varint(packet_id) + payload
        if self.threshold >= 0:
            if len(data) < self.threshold:
                body = encode_varint(0) + data
            else:
                body = encode_varint(len(data)) + zlib.compress(data)
        else:
            body = data
        return encode_varint(len(body)) + body

    async def send(self, packet_id: int, payload: bytes = b""):
        # Tolium debug: remember what we sent, to diagnose server-side decode failures.
        self.sent_log.append((round(time.monotonic(), 3), packet_id, self.threshold))
        if len(self.sent_log) > 30:
            self.sent_log.pop(0)
        self.writer.write(self.frame(packet_id, payload))
        await self.writer.drain()

    async def connect_and_login(self):
        self.reader, self.writer = await asyncio.open_connection(self.host, self.port)
        # Handshake (login state)
        payload = (
            encode_varint(PROTOCOL)
            + encode_string(f"{self.host}:{self.port}")
            + struct.pack(">H", self.port)
            + encode_varint(2)
        )
        await self.send(0x00, payload)
        # Login Start
        await self.send(0x00, encode_string(self.name))

    async def read_loop(self):
        try:
            while self.alive:
                chunk = await asyncio.wait_for(self.reader.read(65536), timeout=30)
                if not chunk:
                    self._leave("connection closed by server")
                    return
                self.read_buf.extend(chunk)
                await self._drain_frames()
        except asyncio.TimeoutError:
            self._leave("no data for 30s (keepalive timeout on our side)")
        except (ConnectionResetError, BrokenPipeError):
            self._leave("connection reset")
        except Exception as exc:  # keep one bad bot from killing the run
            self._leave(f"error: {exc!r}")

    async def _drain_frames(self):
        while True:
            length, pos = decode_varint(bytes(self.read_buf), 0)
            if length is None or len(self.read_buf) < pos + length:
                return
            raw = bytes(self.read_buf[pos:pos + length])
            del self.read_buf[:pos + length]
            await self._handle(raw)

    async def _handle(self, raw: bytes):
        # Unpack compression if negotiated.
        if self.threshold >= 0:
            size, pos = decode_varint(raw, 0)
            if size is None:
                return
            raw = raw[pos:] if size == 0 else zlib.decompress(raw[pos:])
        packet_id, pos = decode_varint(raw, 0)
        if packet_id is None:
            return
        payload = raw[pos:]

        if not self.in_play:
            if packet_id == 0x03:  # Set Compression
                self.threshold, _ = decode_varint(payload, 0)
                self.debug_threshold_at = round(time.monotonic(), 3)
                return
            if packet_id == 0x02:  # Login Success -> play state
                self.in_play = True
                self.play_since = time.monotonic()
                self.stats["joined"] += 1
                return
            if packet_id == 0x00:  # Disconnect (login)
                self._leave("login refused: " + self._read_string(payload))
                return
            return

        if packet_id == 0x00:  # Keep Alive: echo the id back
            await self.send(0x00, payload[:4])
            self.stats["keepalives"] += 1
        elif packet_id == 0x01:  # Join Game: first int is our entity id
            if len(payload) >= 4:
                self.entity_id = struct.unpack(">i", payload[:4])[0]
        elif packet_id == 0x0F:  # Player Position and Look (spawn): remember it
            if self.spawn is None and len(payload) >= 32:
                x, y, z = struct.unpack(">ddd", payload[:24])
                self.spawn = (x, y, z)
        elif packet_id == 0x40:  # Disconnect (play)
            self._leave("kicked: " + self._read_string(payload))

    @staticmethod
    def _read_string(payload: bytes) -> str:
        length, pos = decode_varint(payload, 0)
        if length is None:
            return "<unreadable>"
        return payload[pos:pos + length].decode("utf-8", "replace")

    def _leave(self, reason: str):
        if self.alive:
            self.alive = False
            self.stats["left"] += 1
            self.stats["reasons"][reason] = self.stats["reasons"].get(reason, 0) + 1
            # Tolium debug: what had we just sent when the server dropped us?
            if "closed by server" in reason:
                print(f"[debug] {self.name} dropped; threshold_at={self.debug_threshold_at} "
                      f"threshold_now={self.threshold} last_sends={self.sent_log[-8:]}", flush=True)

    async def run(self, duration: float):
        try:
            await self.connect_and_login()
        except Exception as exc:
            self._leave(f"connect failed: {exc!r}")
            return
        reader_task = asyncio.ensure_future(self.read_loop())
        start = time.monotonic()
        swing_at = 0.0
        try:
            while self.alive and time.monotonic() - start < duration:
                if not self.in_play:
                    # Server is still in login state; anything sent now is a bad packet.
                    await asyncio.sleep(0.05)
                    continue
                if self.threshold < 0 and time.monotonic() - self.play_since < 15.0:
                    # Compression not negotiated yet. The reader task can be starved under
                    # heavy load (300 bots draining chunk data), so wait generously;
                    # sending raw frames now would be misread by the server.
                    await asyncio.sleep(0.01)
                    continue
                if self.spawn is not None:
                    self.angle += 0.05
                    x = self.spawn[0] + math.cos(self.angle) * 4.0
                    y = self.spawn[1]
                    z = self.spawn[2] + math.sin(self.angle) * 4.0
                    yaw = math.degrees(self.angle) % 360.0
                    payload = struct.pack(">dddffb", x, y, z, yaw, 0.0, 1)
                    await self.send(0x06, payload)
                    now = time.monotonic()
                    if self.entity_id >= 0 and now - swing_at > 1.0:
                        swing_at = now
                        await self.send(0x0A, encode_varint(self.entity_id))
                else:
                    # Stay silent until the server sends our spawn position. Sending play
                    # packets in the gap between Login Success and Join Game races the
                    # server's decoder switch and gets us kicked ("Bad packet id 3").
                    pass
                await asyncio.sleep(0.05)
        except (ConnectionResetError, BrokenPipeError):
            self._leave("connection reset while sending")
        finally:
            self.alive = False
            reader_task.cancel()
            try:
                self.writer.close()
            except Exception:
                pass


async def main():
    parser = argparse.ArgumentParser(description="Tolium 1.8.8 load-test bots")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=25571)
    parser.add_argument("--bots", type=int, default=50)
    parser.add_argument("--duration", type=float, default=60.0, help="seconds each bot stays online")
    parser.add_argument("--prefix", default="Bot")
    parser.add_argument("--join-delay", type=float, default=0.05, help="seconds between joins")
    args = parser.parse_args()

    stats = {"joined": 0, "left": 0, "keepalives": 0, "reasons": {}}
    bots = []
    started = time.monotonic()
    for i in range(args.bots):
        bot = Connection(f"{args.prefix}{i:04d}", args.host, args.port, stats)
        bots.append(bot)
        asyncio.ensure_future(bot.run(args.duration))
        await asyncio.sleep(args.join_delay)
        if i % 25 == 0 and i:
            print(f"  queued {i}/{args.bots} bots...", flush=True)

    # Wait until every bot's own duration has elapsed (plus slack).
    deadline = started + args.duration + args.bots * args.join_delay + 15
    while time.monotonic() < deadline:
        if all(not b.alive for b in bots):
            break
        await asyncio.sleep(1.0)
    # Gentle close for anything still connected.
    for bot in bots:
        bot.alive = False
        if bot.writer is not None:
            try:
                bot.writer.close()
            except Exception:
                pass
    await asyncio.sleep(1.0)

    elapsed = time.monotonic() - started
    print("\n=== load test summary ===")
    print(f"bots requested : {args.bots}")
    print(f"joined         : {stats['joined']}")
    print(f"left early     : {stats['left']}")
    print(f"keepalives     : {stats['keepalives']}")
    print(f"elapsed        : {elapsed:.1f}s")
    if stats["reasons"]:
        print("leave reasons:")
        for reason, count in sorted(stats["reasons"].items(), key=lambda kv: -kv[1]):
            print(f"  {count:4d} x {reason}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(130)
