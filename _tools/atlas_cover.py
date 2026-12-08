# Draws Atlas's hero background, a quiet street map: python3 _tools/atlas_cover.py atlas/images
import random, math, sys
random.seed(7)
W, H, COLS, ROWS = 1600, 900, 19, 11
pts = {}
for r in range(ROWS + 1):
    for c in range(COLS + 1):
        x = c * W / COLS + random.uniform(-26, 26) + r * 6
        y = r * H / ROWS + random.uniform(-22, 22) + math.sin(c / 3) * 18
        pts[r, c] = (x - 40, y)
edges = []
for (r, c) in pts:
    if c < COLS and random.random() > .12: edges.append(((r, c), (r, c + 1)))
    if r < ROWS and random.random() > .18: edges.append(((r, c), (r + 1, c)))
def seg(a, b):
    (x1, y1), (x2, y2) = pts[a], pts[b]
    mx, my = (x1 + x2) / 2 + random.uniform(-8, 8), (y1 + y2) / 2 + random.uniform(-8, 8)
    return f"M{x1:.0f} {y1:.0f}Q{mx:.0f} {my:.0f} {x2:.0f} {y2:.0f}"
minor = "".join(seg(a, b) for a, b in edges)
avenues = "M-20 760L1620 120M-20 180C400 260 900 300 1620 520M300 -20L560 920"
river = "M-40 620C200 560 380 700 620 680S1000 560 1250 640 1560 760 1660 720"
walk_nodes = [(6,2),(6,3),(6,4),(5,4),(5,5),(5,6),(4,6),(4,7),(4,8),(5,8),(6,8),(6,9),(6,10),(5,10),(4,10),(4,11),(4,12),(4,13),(3,13),(3,14),(3,15),(4,15),(5,15)]
walk = "".join(seg(a, b) for a, b in zip(walk_nodes, walk_nodes[1:]))
for name, bg, street, river_c, walk_c in [("light", "#efe9de", "#e7dfcf", "#dfe5e1", "#1f9e4a"), ("dark", "#1a1917", "#232220", "#1b2021", "#34c759")]:
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid slice">
<rect width="{W}" height="{H}" fill="{bg}"/>
<path d="{river}" fill="none" stroke="{river_c}" stroke-width="46" stroke-linecap="round"/>
<path d="{minor}" fill="none" stroke="{street}" stroke-width="5" stroke-linecap="round"/>
<path d="{avenues}" fill="none" stroke="{street}" stroke-width="12" stroke-linecap="round"/>
</svg>'''
    open(f"{sys.argv[1]}/cover-{name}.svg", "w").write(svg)
