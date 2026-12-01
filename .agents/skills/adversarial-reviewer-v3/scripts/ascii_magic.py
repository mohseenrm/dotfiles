#!/usr/bin/env python3
"""Cache GIFs from ASCII Magic's Landscapes category, or pick one offline."""

import argparse
import json
import random
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from uuid import uuid4

HOST = "www.ascii-magic.com"
GALLERY = f"https://{HOST}/ascii"
DOMAINS = f"{HOST},cdn.jsdelivr.net,pub-76499eb758d942ca8ea20206de006180.r2.dev"
CACHE = Path(__file__).resolve().parents[1] / "assets" / "ascii-magic"
MAX_BYTES = 10_000_000
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def usable_gif(path):
    try:
        if path.is_symlink() or not path.is_file() or not 14 < path.stat().st_size < MAX_BYTES:
            return False
        with path.open("rb") as gif:
            header = gif.read(6)
            gif.seek(-1, 2)
            return header in (b"GIF87a", b"GIF89a") and gif.read(1) == b";"
    except OSError:
        return False


@contextmanager
def gallery_browser():
    command = [
        "agent-browser", "--session", f"ascii-{uuid4().hex[:12]}",
        "--engine", "chrome", "--allowed-domains", DOMAINS, "--json",
    ]

    def run(*args, script=None, timeout=90):
        result = subprocess.run(
            [*command, *args], input=script, capture_output=True, text=True, timeout=timeout,
        )
        try:
            response = json.loads(result.stdout)
        except ValueError:
            raise RuntimeError(result.stderr.strip() or "No JSON from agent-browser") from None
        if result.returncode or not response.get("success"):
            raise RuntimeError(response.get("error") or result.stderr.strip() or "agent-browser failed")
        return response["data"]

    try:
        run("open", GALLERY)
        yield run
    finally:
        try:
            run("close", timeout=10)
        except (OSError, RuntimeError, subprocess.TimeoutExpired):
            pass


def landscape_pieces():
    with urlopen(f"{GALLERY}/index.json", timeout=30) as response:
        try:
            data = json.load(response)
            pieces = data["pieces"]
            slugs = [piece["slug"] for piece in pieces]
            count = data["count"]
            valid = all(SLUG.fullmatch(slug) for slug in slugs)
            landscapes = [piece["slug"] for piece in pieces if piece["category"] == "landscapes"]
        except (KeyError, TypeError, ValueError):
            raise RuntimeError("Could not read the ASCII Magic catalog") from None
    if not slugs or not valid or not len(set(slugs)) == len(slugs) == count:
        raise RuntimeError(f"ASCII Magic catalog has an invalid list of {len(slugs)} pieces")
    if not landscapes:
        raise RuntimeError("ASCII Magic catalog contains no Landscapes pieces")
    return sorted(landscapes)


def export_gif(browser, slug, target):
    browser("eval", "--stdin", script=f"""(async () => {{
      const previous = document.querySelector('#ascii-magic-cache-download');
      if (previous) {{
        URL.revokeObjectURL(previous.href);
        previous.remove();
      }}
      const {{ gifBlob }} = await import('/ascii/exporters.js');
      const slug = {json.dumps(slug)};
      const piece = await import('/ascii/pieces/' + slug + '.js');
      if (piece.meta.slug !== slug) throw new Error('Gallery slug does not match piece metadata');
      for (const cell of [3.2, 2.4, 1.6]) {{
        const blob = await gifBlob(piece, {{
          cell, t0: 0, secs: piece.meta.loop || 4, maxFps: 12, bg: '#000000'
        }});
        if (blob.size >= {MAX_BYTES}) continue;
        const link = document.createElement('a');
        link.id = 'ascii-magic-cache-download';
        link.textContent = 'Save local GIF';
        link.style.cssText = 'position:fixed;top:0;left:0;z-index:2147483647;background:white;color:black';
        link.href = URL.createObjectURL(blob);
        link.download = slug + '.gif';
        document.body.append(link);
        return true;
      }}
      throw new Error('GIF exceeds the attachment size limit');
    }})()""")
    browser("download", "#ascii-magic-cache-download", str(target))
    if not usable_gif(target):
        raise RuntimeError("Download is missing or is not an attachable GIF")


def download(cache, jobs):
    slugs = landscape_pieces()
    pending = [slug for slug in slugs if not usable_gif(cache / f"{slug}.gif")]
    print(f"{len(slugs)} Landscapes pieces; {len(pending)} GIFs to cache", flush=True)
    if not pending:
        return 0
    cache.mkdir(parents=True, exist_ok=True)

    def fill(batch):
        with gallery_browser() as browser, TemporaryDirectory(dir=cache) as directory:
            for slug in batch:
                target = cache / f"{slug}.gif"
                staging = Path(directory) / target.name
                try:
                    export_gif(browser, slug, staging)
                    staging.replace(target)
                    print(f"Cached {target.name}", flush=True)
                except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
                    print(f"{slug}: {error}", file=sys.stderr, flush=True)

    jobs = min(jobs, len(pending))
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        list(pool.map(fill, (pending[i::jobs] for i in range(jobs))))
    missing = [slug for slug in slugs if not usable_gif(cache / f"{slug}.gif")]
    if missing:
        print(f"{len(missing)} GIFs missing; rerun download to retry.", file=sys.stderr)
        return 1
    print(f"All {len(slugs)} Landscapes GIFs are cached in {cache}")
    return 0


def pick(cache):
    choices = [path for path in cache.glob("*.gif") if usable_gif(path)]
    if not choices:
        print(f"No usable landscape GIFs in {cache}; run the download command to fill the cache.", file=sys.stderr)
        return 1
    print(random.choice(choices))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, default=CACHE)
    commands = parser.add_subparsers(dest="command", required=True)
    sync = commands.add_parser("download", help="Export missing GIFs from the Landscapes category")
    sync.add_argument("--jobs", type=int, choices=range(1, 9), default=2)
    commands.add_parser("pick", help="Print a random usable landscape GIF path without using the network")
    args = parser.parse_args()
    cache = args.cache_dir.resolve()
    try:
        return pick(cache) if args.command == "pick" else download(cache, args.jobs)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
