#!/usr/bin/env python3
"""caveman vs wenyan-99 head-to-head benchmark.

Runs bench.py's exact corpora through the local caveman MCP server and
compares both compressors with the same tiktoken o200k_base tokenizer, so
the comparison is apples-to-apples instead of trusting either tool's own
estimator.

The caveman column is optional: without the binary (or without tiktoken)
the script prints the wenyan-99 numbers with the caveman column marked
n/a and exits 0. CI never needs the binary.

Usage:
    CAVEMAN_MCP=/path/to/caveman-mcp python3 bench_caveman.py
    python3 bench_caveman.py --caveman-bin ~/.caveman/bin/caveman-mcp.exe
    python3 bench_caveman.py --records 40

The caveman server is spoken to over stdio JSON-RPC (MCP): initialize,
notifications/initialized, then tools/call caveman_compress. Stdlib only.
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench  # noqa: E402
import compact  # noqa: E402

try:
    import tiktoken

    _ENCODING = tiktoken.get_encoding("o200k_base")
    HAS_TIKTOKEN = True
except ImportError:
    HAS_TIKTOKEN = False

PROTOCOL_VERSION = "2024-11-05"


def count_tokens(text: str) -> int:
    return len(_ENCODING.encode(text))


class CavemanMCP:
    """Minimal stdio MCP client: just enough to call caveman_compress."""

    def __init__(self, command: str):
        self.proc = subprocess.Popen(
            [command],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        self.next_id = 0
        self.request("initialize", {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "wenyan-bench", "version": "0.1"},
        })
        self.notify("notifications/initialized", {})

    def send(self, message: dict) -> None:
        self.proc.stdin.write(json.dumps(message) + "\n")
        self.proc.stdin.flush()

    def notify(self, method: str, params: dict) -> None:
        self.send({"jsonrpc": "2.0", "method": method, "params": params})

    def request(self, method: str, params: dict) -> dict:
        self.next_id += 1
        self.send({"jsonrpc": "2.0", "id": self.next_id, "method": method, "params": params})
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError("caveman MCP closed the connection")
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                continue
            if message.get("id") == self.next_id:
                if "error" in message:
                    raise RuntimeError(message["error"])
                return message["result"]

    def compress(self, text: str, content_type: str = None) -> dict:
        arguments = {"input": text}
        if content_type:
            arguments["content_type"] = content_type
        result = self.request("tools/call", {"name": "caveman_compress", "arguments": arguments})
        return json.loads(result["content"][0]["text"])

    def close(self) -> None:
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=5)
        except Exception:
            self.proc.kill()


def workloads(records: int) -> list:
    """(name, baseline_text, caveman_content_type, wenyan_text)."""
    rows = [("prose (Tier 1-3)", bench.PROSE_BASELINE, None, bench.PROSE_WENYAN)]
    for name, payload in (
        (f"tool output, adversarial ({records} recs)", bench.make_traffic(records)),
        ("tool output, redundant (60 recs)", bench.make_redundant(60)),
        ("tool output, id-heavy (200 recs)", bench.make_id_heavy(200)),
    ):
        rows.append((name, json.dumps(payload, indent=2, ensure_ascii=False), "json", compact.compact(payload)))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="caveman vs wenyan-99 compression benchmark")
    parser.add_argument("--caveman-bin", help="path to caveman-mcp (default: $CAVEMAN_MCP)")
    parser.add_argument("--records", type=int, default=40, help="adversarial record count (default 40)")
    args = parser.parse_args()

    caveman = None
    skip_reason = None
    if not HAS_TIKTOKEN:
        skip_reason = "tiktoken not installed"
    else:
        binary = args.caveman_bin or os.environ.get("CAVEMAN_MCP")
        if not binary:
            skip_reason = "pass --caveman-bin or set CAVEMAN_MCP"
        elif not Path(binary).exists():
            skip_reason = f"binary not found: {binary}"
        else:
            try:
                caveman = CavemanMCP(binary)
            except Exception as error:
                skip_reason = f"MCP start failed: {error}"

    try:
        print("tokenizer: tiktoken o200k_base (exact) for every column")
        if skip_reason:
            print(f"caveman: SKIPPED ({skip_reason})")
        header = f"{'workload':32} {'base':>6} {'caveman':>8} {'saved':>6} {'hnd':>4} {'wenyan':>7} {'saved':>6}"
        print(header)
        inferred = []
        for name, baseline, content_type, wenyan in workloads(args.records):
            base = count_tokens(baseline)
            wenyan_count = count_tokens(wenyan)
            if caveman:
                result = caveman.compress(baseline, content_type)
                output = result.get("compressed") or baseline
                caveman_count = count_tokens(output)
                saved = (1 - caveman_count / base) * 100 if base else 0.0
                handle = "yes" if result.get("recovery_handle") else "no"
                inferred.append((name, result.get("ratio", 0) * 100))
                caveman_cell, saved_cell, handle_cell = f"{caveman_count:>8}", f"{saved:>5.1f}%", f"{handle:>4}"
            else:
                caveman_cell, saved_cell, handle_cell = f"{'n/a':>8}", f"{'n/a':>6}", f"{'n/a':>4}"
            wenyan_saved = (1 - wenyan_count / base) * 100 if base else 0.0
            print(f"{name:32} {base:>6} {caveman_cell} {saved_cell} {handle_cell} {wenyan_count:>7} {wenyan_saved:>5.1f}%")
        if inferred:
            print()
            print("caveman's own reported ratio (inferred, not tiktoken):",
                  ", ".join(f"{name.split(' (')[0]}={ratio:.1f}%" for name, ratio in inferred))
        print("note: caveman is lossy in context (recover via its handle); wenyan-99 is lossless inline")
    finally:
        if caveman:
            caveman.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
