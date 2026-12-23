"""Rebuild the vintage comparison figure from the public audit table."""
import csv
from pathlib import Path

root = Path(__file__).parent / "output"
with (root / "vintages.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))
w = 864 / len(rows)
body = ['<svg viewBox="0 0 1024 414" xmlns="http://www.w3.org/2000/svg" role="img">',
        '<title>UNRATE vintage audit. Shaded bands show changed allocations.</title>',
        '<rect width="1024" height="414" fill="#f5f7f4" rx="18"/>',
        '<g font-family="system-ui,sans-serif" fill="#243d3a">',
        '<text x="52" y="48" font-size="23" font-weight="bold">When did a revision change the weight?</text>',
        '<text x="52" y="78" font-size="15">EUR exposure  /  35 monthly intervals  /  shaded columns mark disagreements</text>']
for i,row in enumerate(rows):
    x = 92 + w*i
    if row["original_weight"] != row["revised_weight"]:
        body.append(f'<rect x="{x:.2f}" y="110" width="{w:.2f}" height="165" fill="#f5dda6"/>')
    if i % 6 == 0 or i == len(rows)-1:
        body.append(f'<text x="{x:.2f}" y="304" font-size="14" text-anchor="middle">{row["cutoff"][:7]}</text>')
for y, pct in [(126,75),(191,50),(256,25)]:
    body.append(f'<path d="M92 {y}H956" stroke="#c5d5cf"/><text x="39" y="{y+5}">{pct}%</text>')
for j, (key,color,title) in enumerate([("original_weight","#11685f","As published"),("revised_weight","#b84e25","Revised in Dec 2025")]):
    line = ""
    for i,row in enumerate(rows):
        y = 321 - 260 * float(row[key])
        line += (f"M92 {y}" if not i else f"V{y}") + f"H{92+(i+1)*w:.2f}"
    dash = ' stroke-dasharray="8 5"' if j else ""
    body.append(f'<path d="{line}" fill="none" stroke="{color}" stroke-width="4"{dash}/>')
    x=92+j*256
    body.append(f'<path d="M{x} 345h42" stroke="{color}" stroke-width="4"{dash}/><text x="{x+54}" y="350">{title}</text>')
body.append('<text x="92" y="388" font-size="13">Source: BLS, via ALFRED  /  UNRATE, three-month change  /  same observation months</text></g></svg>')
(root / "revisions.svg").write_text("\n".join(body)+"\n", encoding="utf8", newline="\n")
