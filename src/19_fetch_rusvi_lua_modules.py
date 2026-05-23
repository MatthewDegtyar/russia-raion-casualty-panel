"""
19_fetch_rusvi_lua_modules.py — pull the Russian Wikipedia population modules.

Russian Wikipedia stores population data for every settlement and municipality
in a per-federal-subject Lua data module at `Модуль:Statistical/RUS-<CODE>`,
e.g. Module:Statistical/RUS-SVE for Sverdlovsk Oblast. Each module is the
canonical source the `{{Население}}` template reads from — when a Wikipedia
article shows a population, the number comes from these files.

Direct fetch from a US IP works (no Bright Data proxies needed, no geofence,
no rate-limit issues at the modest pace we need). The action=raw endpoint
returns the raw Lua source.

After the modules are fetched, parse them to extract a place-name → most-recent
population mapping per federal subject, then join to the OKTMO-coded panel.

Outputs:
  data/raw/wiki_stat_modules/RUS-<CODE>.lua  — raw Lua source per FS
  data/processed/raion_populations_lua.csv   — parsed (place, FS, pop, year)
"""
from __future__ import annotations

import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "wiki_stat_modules"
RAW_DIR.mkdir(parents=True, exist_ok=True)

UA = "Mozilla/5.0 (ISW-memo research; data verification; matt@example.com)"
BASE = "https://ru.wikipedia.org/w/index.php?title={title}&action=raw"


def fetch_module(code: str) -> str | None:
    """Download Module:Statistical/RUS-<CODE> as raw Lua."""
    title = f"Модуль:Statistical/{code}"
    url = BASE.format(title=urllib.parse.quote(title))
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8", errors="replace")
    except Exception as e:
        print(f"  {code}: ERROR {e}")
        return None


def main() -> None:
    # Parse the codes from the Regions module already pulled to /tmp.
    regions_lua = Path("/tmp/regions.lua").read_text(encoding="utf-8")
    codes: list[tuple[str, str]] = []
    for line in regions_lua.splitlines():
        line = line.strip()
        if line.startswith("--") or not line:
            continue
        m = re.match(r'\["([^"]+)"\]\s*=\s*"(RUS-\w+)"', line)
        if m:
            codes.append((m.group(1), m.group(2)))

    # Dedupe by code; some FSes have multiple Russian-name keys mapped to the same code.
    seen: set[str] = set()
    unique: list[tuple[str, str]] = []
    for ru, code in codes:
        if code not in seen:
            seen.add(code)
            unique.append((ru, code))
    print(f"Fetching {len(unique)} federal-subject Lua modules\n")

    total_bytes = 0
    n_ok = 0
    for ru_name, code in unique:
        out_path = RAW_DIR / f"{code}.lua"
        if out_path.exists() and out_path.stat().st_size > 1000:
            n_ok += 1
            total_bytes += out_path.stat().st_size
            continue
        text = fetch_module(code)
        if text is None:
            continue
        if "return" not in text or len(text) < 200:
            print(f"  {code}: empty/invalid ({len(text)} bytes)")
            continue
        out_path.write_text(text, encoding="utf-8")
        n_ok += 1
        total_bytes += len(text)
        print(f"  {code} ({ru_name}): {len(text):,} bytes")
        time.sleep(0.5)  # gentle pace, no need to hurry

    print(f"\nFetched {n_ok}/{len(unique)} modules, total {total_bytes/1e6:.1f} MB")


if __name__ == "__main__":
    main()
