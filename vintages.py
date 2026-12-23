"""Hold the information date fixed and measure the effect of UNRATE revisions."""
import argparse
import calendar
import csv
import hashlib
import io
import json
import time
from datetime import date
from decimal import Decimal
from pathlib import Path
from urllib.request import urlopen

from backtest import trade

DATES = [date(y, m, calendar.monthrange(y, m)[1]).isoformat()
         for y in range(2022, 2025) for m in range(1, 13)]
LATE = "2025-12-30"
VINTAGE = "https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=UNRATE&vintage_date="
FX = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXUSEU&cosd=2022-01-01&coed=2025-02-28"
MANIFEST = Path(__file__).with_name("sources.json")


def read_csv(raw, column):
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig")))
    if next(reader) != ["observation_date", column]:
        raise ValueError(f"expected {column}")
    result = {}
    for key, value in reader:
        if not value or value == ".":
            continue
        number = Decimal(value)
        if key in result or not number.is_finite() or (column == "DEXUSEU" and number <= 0):
            raise ValueError("invalid or duplicated observation")
        result[date.fromisoformat(key).isoformat()] = number
    if not result:
        raise ValueError("empty data")
    return result


def load_inputs(cache, fetch, record):
    hashes = {} if record else json.loads(MANIFEST.read_text(encoding="utf8"))
    series = {}
    if fetch:
        cache.mkdir(exist_ok=True, parents=True)
    for key in DATES + [LATE, "DEXUSEU"]:
        url = FX if key == "DEXUSEU" else VINTAGE + key
        col = "DEXUSEU" if key == "DEXUSEU" else "UNRATE_" + key.replace("-", "")
        path = cache / (key + ".csv")
        if fetch and not path.exists():
            with urlopen(url, timeout=60) as response:
                raw = response.read()
            read_csv(raw, col)
            path.write_bytes(raw)
            time.sleep(0.5)
        series[key] = read_csv(path.read_bytes(), col)
        normalized = sorted(series[key].items())
        digest = hashlib.sha256("".join(f"{d},{v}\n" for d, v in normalized).encode()).hexdigest()
        if not record and hashes.get(key) != digest:
            raise ValueError(f"source drift in {key}. Inspect before updating the manifest.")
        hashes[key] = digest
    if record:
        MANIFEST.write_text(json.dumps(hashes, indent=2) + "\n", encoding="utf8", newline="\n")
    return series


def anchors(cutoff, vintage):
    """Freeze the observed month before looking up any later values."""
    last = max(vintage)
    if last > cutoff:
        raise ValueError("future observation in vintage")
    d = date.fromisoformat(last)
    year, month = divmod(12*d.year + d.month - 1 - 3, 12)
    prior = date(year, month+1, 1).isoformat()
    if prior not in vintage:
        raise ValueError("missing three-month comparison")
    return prior, last


def target(change):
    return .25 if change > 0 else .75 if change < 0 else .50


def observations(vintages, cutoffs):
    prices = vintages["DEXUSEU"]
    fx_dates = sorted(prices)
    revised = vintages[LATE]
    for cutoff, following in zip(cutoffs, cutoffs[1:]):
        if not cutoff < following < LATE:
            raise ValueError("invalid vintage order")
        current = vintages[cutoff]
        earlier, latest = anchors(cutoff, current)
        available = current[latest] - current[earlier]
        future = revised[latest] - revised[earlier]
        # First reported price strictly after each cutoff, never the same-day quote.
        start = next(d for d in fx_dates if d > cutoff)
        end = next(d for d in fx_dates if d > following)
        if not start <= following < end:
            raise ValueError("missing FX interval")
        yield dict(cutoff=cutoff, observed=latest, comparison=earlier, entry=start, exit=end,
                   original_delta=available, revised_delta=future,
                   original_weight=target(available), revised_weight=target(future),
                   fx_return=float(prices[end] / prices[start] - 1))


def paths(rows, bps=10):
    if not 0 <= bps < 10000:
        raise ValueError("invalid fee")
    out = [dict(r) for r in rows]
    for mode in ("original", "revised", "fixed"):
        weight = 0.
        nav = 1.
        for row in out:
            w = .50 if mode == "fixed" else row[mode+"_weight"]
            _, fee = trade(weight, w, bps/10000)
            r = row["fx_return"]
            nav *= (1 - fee) * (1 + w*r)
            row[mode+"_nav"] = round(nav, 8)
            weight = w*(1+r) / (1+w*r)
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cache", type=Path, default=Path("data/cache"))
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--record-manifest", action="store_true")
    p.add_argument("--out", type=Path, default=Path("output/vintages.csv"))
    args = p.parse_args()
    series = load_inputs(args.cache, args.fetch, args.record_manifest)
    rows = paths(observations(series, DATES))
    args.out.parent.mkdir(exist_ok=True, parents=True)
    with args.out.open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    changed = [r["cutoff"] for r in rows if r["original_weight"] != r["revised_weight"]]
    print(len(rows), "intervals,", sum(r["original_delta"] != r["revised_delta"] for r in rows), "revised changes")
    print("weights differ", len(changed), changed)
    print({k:v for k,v in rows[-1].items() if k.endswith("_nav")})


if __name__ == "__main__":
    main()
