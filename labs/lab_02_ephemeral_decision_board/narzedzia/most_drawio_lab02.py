#!/usr/bin/env python3
"""
most_drawio_lab02.py (v1.2.1 — Clean Synthetic Vector SVG & Draw.io XML Bridge)
Generuje wektorowe diagramy A3/A0 SVG oraz pliki Draw.io XML wyłącznie z danych stanu planszy.
"""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Dict, List
import xml.etree.ElementTree as ET


def parse_level_int(val: Any, default: int = 1) -> int:
    try:
        lvl = int(val)
        return max(1, min(9, lvl))
    except (TypeError, ValueError):
        return default


def level_from_y(y: float) -> int:
    idx = round((y - 140.0) / 165.0)
    return max(1, min(9, 9 - idx))


def compute_a0_drawio_positions(state: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
    cols = [c.get("key") for c in ((state.get("profile") or {}).get("columns") or []) if isinstance(c, dict)]
    col_map = {k: i for i, k in enumerate(cols)}
    positions: Dict[str, Dict[str, float]] = {}
    row_counter: Dict[tuple[int, int], int] = {}
    for item in state.get("items") or []:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        lvl = parse_level_int(item.get("level"), 1)
        cidx = col_map.get(item.get("project_col"), 0)
        key = (lvl, cidx)
        offset = row_counter.get(key, 0)
        row_counter[key] = offset + 1
        lay = item.get("layout_a0") or {}
        x = float(lay.get("x") or (180 + cidx * 420))
        y = float(lay.get("y") or (140 + (9 - lvl) * 165 + offset * 108))
        positions[str(item["id"])] = {"x": x, "y": y, "w": float(lay.get("w") or 320), "h": float(lay.get("h") or 92)}
    return positions


def export_drawio_from_state(state: Dict[str, Any], out_path: Path) -> Dict[str, Any]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    mxfile = ET.Element("mxfile", host="solaris-lab02", version="1.2.1")
    diagram = ET.SubElement(mxfile, "diagram", name="Solaris_LAB02_P9_P1", id="lab02-diag")
    model = ET.SubElement(diagram, "mxGraphModel", dx="1600", dy="1200", grid="1", gridSize="10", page="1", pageWidth="1920", pageHeight="1720")
    root = ET.SubElement(model, "root")
    ET.SubElement(root, "mxCell", id="0")
    ET.SubElement(root, "mxCell", id="1", parent="0")

    positions = compute_a0_drawio_positions(state)
    items = [it for it in (state.get("items") or []) if isinstance(it, dict) and it.get("id")]
    for it in items:
        nid = str(it["id"])
        pos = positions[nid]
        label = f"P{parse_level_int(it.get('level'))} · {it.get('title_pl') or nid}"
        cell = ET.SubElement(
            root,
            "mxCell",
            id=nid,
            value=label,
            style="rounded=1;whiteSpace=wrap;html=0;fillColor=#1e293b;strokeColor=#38bdf8;fontColor=#f8fafc;",
            vertex="1",
            parent="1",
        )
        ET.SubElement(
            cell,
            "mxGeometry",
            x=str(int(pos["x"])),
            y=str(int(pos["y"])),
            width=str(int(pos["w"])),
            height=str(int(pos["h"])),
            **{"as": "geometry"},
        )

    valid_ids = {str(it["id"]) for it in items}
    for edge in state.get("edges") or []:
        if not isinstance(edge, dict):
            continue
        src = str(edge.get("source") or "")
        tgt = str(edge.get("target") or "")
        if src in valid_ids and tgt in valid_ids:
            ec = ET.SubElement(
                root,
                "mxCell",
                id=str(edge.get("id") or f"{src}_{tgt}"),
                value=str(edge.get("label_pl") or ""),
                style="edgeStyle=orthogonalEdgeStyle;rounded=1;strokeColor=#64748b;fontColor=#cbd5e1;",
                edge="1",
                parent="1",
                source=src,
                target=tgt,
            )
            ET.SubElement(ec, "mxGeometry", relative="1", **{"as": "geometry"})

    xml_bytes = ET.tostring(mxfile, encoding="utf-8", xml_declaration=True)
    out_path.write_bytes(xml_bytes)
    return {"path": str(out_path), "nodes": len(items), "bytes": len(xml_bytes)}


def generate_print_svg(state: Dict[str, Any], fmt: str = "A3") -> str:
    width = 1600 if fmt.upper() == "A3" else 1920
    height = 1720
    positions = compute_a0_drawio_positions(state)
    cols = [c for c in ((state.get("profile") or {}).get("columns") or []) if isinstance(c, dict)]
    lines: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        f'<rect width="{width}" height="{height}" fill="#0f172a"/>',
        '<text x="48" y="48" fill="#f8fafc" font-family="system-ui, sans-serif" font-size="24" font-weight="700">'
        + html.escape(str((state.get("metadata") or {}).get("title") or "Solaris LAB-02"))
        + "</text>",
    ]
    for sl in state.get("scale_levels") or []:
        lvl = parse_level_int(sl.get("level"), 1)
        by = 120 + (9 - lvl) * 165
        lines.append(f'<rect x="24" y="{by}" width="{width - 48}" height="150" rx="10" fill="{html.escape(str(sl.get("band_color") or "rgba(148,163,184,0.06)"))}" stroke="#1e293b"/>')
        lines.append(f'<text x="42" y="{by + 28}" fill="{html.escape(str(sl.get("color") or "#94a3b8"))}" font-family="system-ui, sans-serif" font-size="14" font-weight="700">P{lvl}</text>')

    for idx, col in enumerate(cols):
        cx = 180 + idx * 420
        lines.append(f'<text x="{cx}" y="96" fill="{html.escape(str(col.get("color") or "#38bdf8"))}" font-family="system-ui, sans-serif" font-size="15" font-weight="600">{html.escape(str(col.get("label_pl") or col.get("key")))}</text>')

    valid_ids = set(positions.keys())
    for edge in state.get("edges") or []:
        src = str(edge.get("source") or "")
        tgt = str(edge.get("target") or "")
        if src in valid_ids and tgt in valid_ids:
            p1 = positions[src]
            p2 = positions[tgt]
            lines.append(
                f'<line x1="{int(p1["x"] + p1["w"] / 2)}" y1="{int(p1["y"] + p1["h"])}" '
                f'x2="{int(p2["x"] + p2["w"] / 2)}" y2="{int(p2["y"])}" stroke="#475569" stroke-width="2"/>'
            )

    for it in state.get("items") or []:
        nid = str(it.get("id") or "")
        if nid not in positions:
            continue
        p = positions[nid]
        title = html.escape(str(it.get("title_pl") or nid))
        sym = html.escape(str(it.get("exec_symbol") or ""))
        lines.append(f'<rect x="{int(p["x"])}" y="{int(p["y"])}" width="{int(p["w"])}" height="{int(p["h"])}" rx="10" fill="#1e293b" stroke="#334155" stroke-width="1.5"/>')
        lines.append(f'<text x="{int(p["x"] + 12)}" y="{int(p["y"] + 28)}" fill="#f8fafc" font-family="system-ui, sans-serif" font-size="12" font-weight="600">{title}</text>')
        lines.append(f'<text x="{int(p["x"] + 12)}" y="{int(p["y"] + 50)}" fill="#94a3b8" font-family="monospace" font-size="11">{sym}</text>')

    lines.append("</svg>")
    return "\n".join(lines)


if __name__ == "__main__":
    default_state = Path(__file__).resolve().parent.parent / "dane" / "stan_planszy_lab02.json"
    st = json.loads(default_state.read_text(encoding="utf-8"))
    out = Path(__file__).resolve().parent.parent / "eksport_drawio" / "plansza_lab02_pelna.drawio"
    print(json.dumps(export_drawio_from_state(st, out), ensure_ascii=False))
