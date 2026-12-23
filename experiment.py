"""Produce an audit trail and a vector chart with no dependencies."""
import argparse
import csv
from dataclasses import asdict
from pathlib import Path

from backtest import simulate, synthetic, violations


def chart(curves, path):
    values = [1.] + [row.nav for rows in curves.values() for row in rows]
    lo, hi = min(values) - .05, max(values) + .05

    def y(v):
        return 235 - (v - lo) * 165 / (hi - lo)

    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 820 292" role="img">',
           '<title>Simulated NAV. The dashed curve uses unpublished data.</title>',
           '<rect width="820" height="292" fill="#f6f8f7" rx="14"/>',
           '<g font-family="Arial, sans-serif" fill="#203835" font-size="13">',
           '<text x="24" y="29" font-size="17" font-weight="bold">Synthetic NAV</text>',
           '<text x="794" y="28" text-anchor="end">Dashed line uses future information</text>']
    for i in range(5):
        v = lo + (hi - lo) * i / 4
        svg.append(f'<path d="M62 {y(v):.1f}h730" stroke="#dce3df"/>')
        svg.append(f'<text x="18" y="{y(v)+4:.1f}">{v:.2f}</text>')
    for i, ((label, rows), color) in enumerate(zip(curves.items(), ["#00876c", "#435e9d", "#bf5327"])):
        points = " ".join(f"{62+730*j/len(rows):.1f},{y(v):.1f}"
                          for j, v in enumerate([1.] + [r.nav for r in rows]))
        dash = 'stroke-dasharray="6 4"' if label == "leaky" else ""
        svg.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.6" {dash}/>')
        x = 65 + i * 212
        legend = {"asof": "As published", "fixed": "Fixed 45%", "leaky": "Look-ahead control"}[label]
        svg.append(f'<path d="M{x} 52h26" stroke="{color}" stroke-width="3" {dash}/>')
        svg.append(f'<text x="{x+34}" y="56">{legend}</text>')
    for j in range(5):
        svg.append(f'<text x="{62+730*j/4}" y="254" text-anchor="middle">{len(rows)*j/4:g}</text>')
    svg.append('<text x="428" y="279" text-anchor="middle">Elapsed periods</text></g></svg>')
    path.write_text("\n".join(svg) + "\n", encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--delay", type=int, default=2)
    parser.add_argument("--bps", type=float, default=10)
    parser.add_argument("--out", type=Path, default=Path("output"))
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    obs, returns = synthetic(seed=args.seed, delay=args.delay)
    curves = {}
    print("mode        NAV    max DD    turnover   violations")
    for mode in ("asof", "fixed", "leaky"):
        rows = curves[mode] = simulate(obs, returns, mode, args.bps)
        print(f"{mode:7} {rows[-1].nav:7.4f} {min(r.drawdown for r in rows):9.2%}"
              f" {sum(r.turnover for r in rows):10.3f} {violations(rows):10d}")
        with (args.out / (mode + ".csv")).open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=asdict(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(map(asdict, rows))
    chart(curves, args.out / "nav.svg")


if __name__ == "__main__":
    main()
