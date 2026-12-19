"""Render the comparison chart and the five-switch tree diagrams."""

from xml.etree.ElementTree import Element, SubElement, indent, tostring


def comparison(results):
    height = 100 + 82 * len(results)
    svg = Element("svg", xmlns="http://www.w3.org/2000/svg",
                  width="900", height=str(height), viewBox=f"0 0 900 {height}",
                  role="img", **{"aria-label": "STP experiment comparison"})

    def label(x, y, value, size=13):
        SubElement(svg, "text", x=str(x), y=str(y), fill="#152332",
                   **{"font-family": "DejaVu Sans, sans-serif", "font-size": str(size)}).text = str(value)

    def bar(x, y, width, color):
        SubElement(svg, "rect", x=str(x), y=str(y), width=str(width), height="16", fill=color)

    SubElement(svg, "rect", width="900", height=str(height), fill="#f5f8fa")
    label(20, 32, "STP experiment comparison", 22)
    label(195, 62, "Simulated convergence (s)", 15)
    label(550, 62, "Ports after convergence", 15)
    series = [("forwarding", "#176456"), ("blocking", "#956019"), ("disabled", "#606b79")]
    time_scale = max(1, max((row["convergence_ms"] for row in results), default=0))
    port_scale = max(1, max((max(row["state_counts"].values()) for row in results), default=0))
    for i, row in enumerate(results):
        y = 80 + i * 82
        label(20, y + 13, row["experiment"].replace("_", " "))
        elapsed = row["convergence_ms"]
        width = 220 * elapsed / time_scale
        bar(195, y, width, "#356489")
        label(202 + width, y + 13, f"{elapsed / 1000:.3f}")
        for j, (state, color) in enumerate(series):
            count = row["state_counts"][state]
            width = 205 * count / port_scale
            bar(550, y + j * 21, width, color)
            label(557 + width, y + j * 21 + 13, f"{count} {state}")
    indent(svg)
    return tostring(svg, encoding="unicode") + "\n"


def draw(rows):
    svg = Element("svg", xmlns="http://www.w3.org/2000/svg", width="1120", height="1240")
    def add(tag, **attrs):
        return SubElement(svg, tag, {k.replace("_", "-"): str(v) for k, v in attrs.items()})

    def text(x, y, value, size=15, color="#193351", anchor="start"):
        add("text", x=x, y=y, fill=color, font_size=size, font_family="DejaVu Sans",
            text_anchor=anchor).text = str(value)

    add("rect", width=1120, height=1240, fill="white")
    text(25, 34, "Classic STP   /   Five bridges", 24)
    text(25, 62, "Green: forwarding link     Dashed: blocked end     Red: down     Amber: root     Node labels: root cost")
    pos = dict(s1=(170, 60), s2=(74, 135), s3=(266, 135), s4=(74, 228), s5=(266, 228))
    for i, row in enumerate(rows):
        x, y = 12 + 365*(i % 3), 84 + 286*(i // 3)
        add("rect", x=x, y=y, width=356, height=278, rx=9, fill="#f1f5f9")
        text(x+12, y+24, row["experiment"].replace("_", " "), 17)
        down = {tuple(sorted((p["bridge"], p["peer"]))) for p in row["ports"] if p["state"] == "disabled"}
        for name in sorted(row["path_costs"], key=lambda e: e in row["forwarding_links"]):
            a, b = name.split("-")
            ax, ay = pos[a]
            bx, by = pos[b]
            active = name in row["forwarding_links"]
            color = "#008567" if active else "#ca3446" if (a,b) in down else "#92a1b1"
            add("line", x1=x+ax, y1=y+ay, x2=x+bx, y2=y+by, stroke=color,
                stroke_width=4 if active else 2, stroke_dasharray="none" if active else "6 4")
        for b, (dx, dy) in pos.items():
            cost = row["bridges"][b]["root_cost"]
            add("rect", x=x+dx-33, y=y+dy-15, width=66, height=30, rx=6,
                fill="#1d436d" if cost else "#a05209")
            text(x+dx, y+dy+5, f"{b} · {cost}", 14, "white", "middle")
        text(x+12, y+267, f"Convergence   {row['convergence_ms']/1000:.3f} s", 14)
    text(25, 697, "Inter-switch port transitions   /   elapsed simulated seconds", 21)
    colors = dict(listening="#de9817", learning="#3175c5", forwarding="#008567",
                  blocking="#7b4e96", disabled="#ca3446")
    for i, (state, color) in enumerate(colors.items()):
        text(25+185*i, 728, state, 16, color)
    end = max(r["convergence_ms"] for r in rows) or 1
    for i, row in enumerate(rows):
        y = 755 + i*77
        text(25, y+30, row["experiment"].replace("_", " "))
        for j in range(7):
            x = 242 + 135*j
            add("line", x1=x, y1=y, x2=x, y2=y+53, stroke="#cdd5de")
            if i == 0:
                text(x, y-7, round(end*j/6000, 2), 12, anchor="middle")
        ports = {(p["bridge"], p["port"]): k for k, p in enumerate(row["ports"])}
        for change in row["timeline"]:
            if change["kind"] == "port_state":
                x = 242 + 810*(change["time_ms"]-row["trigger_ms"])/end
                add("circle", cx=x, cy=y+ports[change["bridge"], change["port"]]*3.4,
                    r=1.7, fill=colors[change["state"]])
    text(25, 1230, "Rows follow ports.csv order. Overlapping transitions are resolved in timeline.csv.", 13)
    return tostring(svg, encoding="unicode") + "\n"


def render(results, output):
    """Render both SVGs and a report-ready PNG from the same simulation."""
    from cairosvg import svg2png

    svg = comparison(results)
    (output / "comparison.svg").write_text(svg, encoding="utf-8")
    (output / "trees.svg").write_text(draw(results), encoding="utf-8")
    svg2png(bytestring=svg.encode("utf-8"), write_to=str(output / "comparison.png"))
