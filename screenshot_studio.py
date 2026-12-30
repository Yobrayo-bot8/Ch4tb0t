"""Prompt-guided, source-preserving screenshot annotation using multimodal AI + vector overlays."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont


SYSTEM = """You are the visual perception and annotation director for YOBRIX AI. You MUST inspect and understand the attached screenshot before planning any mark. Treat the image as visual evidence, not as an optional attachment. Read visible UI text; recognize buttons, fields, tabs, icons, section boundaries and spatial relationships. Match each phrase in the user's instruction to the exact visible target. Distinguish controls from nearby labels and identify the full bounds of requested sections. Ground every coordinate in the screenshot's actual layout; never guess from common website layouts. If a target is not visible or cannot be identified confidently, omit that mark and explain why in notes. Plan only requested marks on the EXISTING screenshot. Never redesign, recreate, retouch, crop, blur, recolor or rewrite it. Never invent UI elements. Preserve every original pixel except where an annotation is explicitly requested.

Return one JSON object only:
{
  "actions": [
    {
      "type": "arrow|circle|bracket|number|rectangle|underline|highlight|freehand",
      "points": [[x,y], ...],
      "box": [x,y,width,height],
      "label": "optional short text",
      "number": "optional number",
      "style": "solid|handdrawn|circled|plain|curly",
      "side": "left|right",
      "color": "#E51B23",
      "width": 0.006
    }
  ],
  "notes": "brief note about any ambiguity"
}

All coordinates are normalized from 0 to 1, with (0,0) at the image's top-left.
Use points for arrows/freehand/underlines. Arrow points run from the tail to the exact target tip.
Use box for circles, rectangles, highlights and brackets. A box is [left, top, width, height].
For a number action, use points[0] as its centre and set number. Style may be circled, plain, bracketed (parentheses) or square-bracketed.
For brackets, box must enclose the full grouped region and side says left or right.
Use no more than 18 actions. Match the user's requested order. Use red (#E51B23) by default,
unless the user specifies another colour. Use clear, thick, polished tutorial marks. Match the supplied visual examples: vivid red arrows with broad triangular heads; large, slightly irregular hand-sketched circles/ovals; long red curly braces spanning a complete group; and step numbers that may be circled, parenthesized or plain according to the prompt. Keep the same red visual language across a screenshot unless the user requests otherwise.
Handdrawn circles should look naturally hand-sketched, not geometrically perfect; keep them
legible. Curly braces should visibly group the whole requested section. Arrowheads must point
precisely to the intended control/region. Do not place labels unless the user asked for them.
If the user says "number 1, 2, 3", use those exact numbers and order. Do not add extra marks.
If an instruction is ambiguous, add a note and omit only the uncertain mark rather than guessing.
Never include personal data in notes or labels. Do not return markdown or explanatory prose."""


def _json_payload(raw: str) -> dict:
    text = (raw or "").strip()
    text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text, flags=re.I)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("The visual model did not return a JSON annotation plan.")
        data = json.loads(text[start:end + 1])
    if not isinstance(data, dict) or not isinstance(data.get("actions"), list):
        raise ValueError("The visual model response must contain an actions array.")
    return data


def build_annotation_prompt(instruction: str, width: int, height: int) -> str:
    return f"""Annotate the attached screenshot according to these exact user instructions:

{instruction.strip()}

Screenshot dimensions: {width} × {height} pixels.
Return only the JSON annotation plan described in your system instructions.
First locate each requested target by reading the screenshot itself, then choose coordinates
from its visible position and boundaries. Never infer coordinates from a generic template or
assume where a control normally appears. Aim each arrow tip at the exact requested control,
not merely its general area. Circle the complete visible control or section the user names.
Make brackets enclose the complete requested group. Keep every mark inside the screenshot.
Follow the order in the user's instructions. Do not add explanatory labels
unless requested. If the user says circle/arrow/number/bracket, use that exact visual mark."""


def _point(value: Any) -> tuple[float, float]:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError("A point must contain x and y.")
    x, y = float(value[0]), float(value[1])
    if not (0 <= x <= 1 and 0 <= y <= 1):
        raise ValueError("Annotation point is outside the image.")
    return x, y


def validate_actions(payload: dict) -> list[dict]:
    actions = payload.get("actions", [])
    if len(actions) > 18:
        raise ValueError("The visual model returned too many marks (maximum 18).")
    allowed = {"arrow", "circle", "bracket", "number", "rectangle", "underline", "highlight", "freehand"}
    valid = []
    for item in actions:
        if not isinstance(item, dict):
            continue
        kind = str(item.get("type", "")).lower().strip()
        if kind not in allowed:
            continue
        action = dict(item)
        action["type"] = kind
        action["color"] = str(item.get("color") or "#E51B23")
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", action["color"]):
            action["color"] = "#E51B23"
        try:
            action["width"] = min(0.025, max(0.0015, float(item.get("width", 0.006))))
        except (TypeError, ValueError):
            action["width"] = 0.006
        if kind in {"arrow", "underline", "freehand"}:
            points = item.get("points")
            if not isinstance(points, list) or len(points) < (2 if kind != "freehand" else 3):
                continue
            try:
                action["points"] = [_point(p) for p in points[:24]]
            except (TypeError, ValueError):
                continue
        if kind in {"circle", "bracket", "rectangle", "highlight"}:
            box = item.get("box")
            try:
                if not isinstance(box, (list, tuple)) or len(box) != 4:
                    continue
                x, y, w, h = [float(v) for v in box]
                if not all(0 <= v <= 1 for v in (x, y, w, h)) or w <= 0 or h <= 0 or x + w > 1.001 or y + h > 1.001:
                    continue
                action["box"] = (x, y, w, h)
            except (TypeError, ValueError):
                continue
        if kind == "number":
            try:
                action["points"] = [_point(item.get("points", [])[0])]
                action["number"] = str(item.get("number", len(valid) + 1))[:4]
            except (TypeError, ValueError, IndexError):
                continue
        if kind == "bracket":
            action["side"] = "right" if str(item.get("side", "left")).lower() == "right" else "left"
        action["style"] = str(item.get("style", "solid")).lower()
        action["label"] = str(item.get("label", ""))[:50]
        valid.append(action)
    if not valid:
        raise ValueError("The visual model could not identify any valid annotation positions. Try a more specific prompt.")
    return valid


def _font(size: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf", size=size)
    except OSError:
        return ImageFont.load_default()


def _smooth_path(points: list[tuple[float, float]], steps: int = 10) -> list[tuple[float, float]]:
    if len(points) < 3:
        return points
    result = []
    for i in range(len(points) - 1):
        p0 = points[max(0, i - 1)]
        p1 = points[i]
        p2 = points[i + 1]
        p3 = points[min(len(points) - 1, i + 2)]
        for j in range(steps):
            t = j / steps
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2*p1[0]) + (-p0[0]+p2[0])*t + (2*p0[0]-5*p1[0]+4*p2[0]-p3[0])*t2 + (-p0[0]+3*p1[0]-3*p2[0]+p3[0])*t3)
            y = 0.5 * ((2*p1[1]) + (-p0[1]+p2[1])*t + (2*p0[1]-5*p1[1]+4*p2[1]-p3[1])*t2 + (-p0[1]+3*p1[1]-3*p2[1]+p3[1])*t3)
            result.append((x, y))
    result.append(points[-1])
    return result


def _arrow(draw: ImageDraw.ImageDraw, points: list[tuple[int, int]], color: str, width: int) -> None:
    path = _smooth_path(points, 9)
    draw.line(path, fill=color, width=width, joint="curve")
    if len(path) < 2:
        return
    tip = path[-1]
    prev = path[-min(8, len(path))]
    angle = math.atan2(tip[1] - prev[1], tip[0] - prev[0])
    length = max(width * 3.8, 22)
    spread = math.radians(27)
    left = (tip[0] - length * math.cos(angle - spread), tip[1] - length * math.sin(angle - spread))
    right = (tip[0] - length * math.cos(angle + spread), tip[1] - length * math.sin(angle + spread))
    draw.polygon([tip, left, right], fill=color)


def _hand_circle(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], color: str, width: int, seed: int) -> None:
    x, y, w, h = box
    cx, cy = x + w / 2, y + h / 2
    rx, ry = w / 2, h / 2
    for pass_no, offset in enumerate((0.0, 0.018)):
        pts = []
        for i in range(121):
            a = 2 * math.pi * i / 120
            wobble = 1 + 0.012 * math.sin(5*a + seed) + 0.009 * math.sin(9*a + seed*0.7)
            if pass_no:
                wobble += 0.012 * math.sin(3*a + seed*1.3)
            pts.append((cx + (rx * (1 + offset) * wobble) * math.cos(a),
                        cy + (ry * (1 + offset) * wobble) * math.sin(a)))
        draw.line(pts, fill=color, width=width if pass_no == 0 else max(2, width // 2), joint="curve")


def _curly_brace(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], side: str, color: str, width: int) -> None:
    x, y, w, h = box
    edge = x if side == "left" else x + w
    direction = 1 if side == "left" else -1
    inset = max(12, min(w * 0.18, h * 0.12))
    pts = []
    for i in range(101):
        t = i / 100
        # A continuous brace profile with two lobes meeting at a central pinch.
        profile = abs(math.sin(2 * math.pi * t))
        px = edge + direction * inset * profile
        pts.append((px, y + t * h))
    draw.line(pts, fill=color, width=width, joint="curve")
    cap = max(5, width // 2)
    draw.ellipse((edge-cap, y-cap, edge+cap, y+cap), fill=color)
    draw.ellipse((edge-cap, y+h-cap, edge+cap, y+h+cap), fill=color)


def render_annotations(source: bytes, actions: list[dict]) -> bytes:
    """Render a transparent vector-style overlay and composite it without resizing the source."""
    import io
    base = Image.open(io.BytesIO(source))
    base.load()
    original_size = base.size
    longest = max(base.size)
    scale = 3 if longest <= 1800 else (2 if longest <= 3500 else 1)
    W, H = base.width * scale, base.height * scale
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay, "RGBA")
    for index, action in enumerate(actions):
        kind = action["type"]
        color = action["color"]
        rgb = tuple(int(color[i:i+2], 16) for i in (1, 3, 5))
        rgba = (*rgb, 255)
        stroke = max(3, int(min(W, H) * action["width"] * scale))
        if kind in {"arrow", "underline", "freehand"}:
            pts = [(int(x * W), int(y * H)) for x, y in action["points"]]
            if kind == "arrow":
                _arrow(draw, pts, rgba, stroke)
            else:
                path = _smooth_path(pts, 8) if kind == "freehand" else pts
                draw.line(path, fill=rgba, width=stroke, joint="curve")
        elif kind in {"circle", "rectangle", "highlight", "bracket"}:
            x, y, w, h = action["box"]
            box = (int(x * W), int(y * H), int((x+w) * W), int((y+h) * H))
            if kind == "circle":
                _hand_circle(draw, box, rgba, stroke, index + 3)
            elif kind == "bracket":
                _curly_brace(draw, box, action.get("side", "left"), rgba, stroke)
            elif kind == "rectangle":
                draw.rounded_rectangle(box, radius=max(8, stroke*2), outline=rgba, width=stroke)
            else:
                draw.rounded_rectangle(box, radius=max(8, stroke*2),
                    fill=(*rgb, 62), outline=(*rgb, 220), width=max(2, stroke//2))
        elif kind == "number":
            x, y = action["points"][0]
            cx, cy = int(x * W), int(y * H)
            radius = max(22 * scale, int(min(W, H) * 0.022))
            if action.get("style") == "plain":
                font = _font(int(radius * 1.55))
                draw.text((cx, cy), action["number"], fill=rgba, font=font, anchor="mm",
                          stroke_width=max(1, stroke//5), stroke_fill=(255,255,255,255))
            else:
                draw.ellipse((cx-radius, cy-radius, cx+radius, cy+radius),
                             fill=rgba, outline=(255,255,255,255), width=max(2, stroke//3))
                font = _font(int(radius * 1.25))
                draw.text((cx, cy), action["number"], fill=(255,255,255,255), font=font, anchor="mm",
                          stroke_width=1, stroke_fill=rgba)
        if action.get("label"):
            label = action["label"]
            anchor = action.get("points", [None])[0] if action.get("points") else None
            if anchor:
                lx, ly = int(anchor[0] * W), int(anchor[1] * H)
                font = _font(max(16, int(min(W,H) * 0.018)))
                draw.text((lx, ly), label, fill=(255,255,255,255), font=font,
                          stroke_width=max(2, stroke//4), stroke_fill=rgba)
    # Downsample only the transparent annotation layer. The untouched source pixels are
    # never resampled, which preserves the original screenshot's decoded pixel data.
    overlay = overlay.resize(original_size, Image.Resampling.LANCZOS)
    composed = Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")
    output = io.BytesIO()
    composed.save(output, format="PNG", optimize=True)
    return output.getvalue()


def annotate_with_ai(image_bytes: bytes, mime_type: str, instruction: str,
                     provider_configs: dict, preferred_provider: str = "openrouter",
                     task_routes: dict | None = None) -> tuple[bytes, dict]:
    """Ask a configured vision model for a grounded annotation plan, then render it locally."""
    import io
    from ai_providers import complete_image_for_task
    with Image.open(io.BytesIO(image_bytes)) as image:
        width, height = image.size
    prompt = build_annotation_prompt(instruction, width, height)
    raw, provider, model = complete_image_for_task(
        "visual_analysis", provider_configs, prompt, image_bytes, mime_type,
        preferred_provider=preferred_provider, task_routes=task_routes,
    )
    payload = _json_payload(raw)
    actions = validate_actions(payload)
    output = render_annotations(image_bytes, actions)
    metadata = {
        "provider": provider,
        "model": model,
        "actions": actions,
        "notes": str(payload.get("notes", ""))[:1200],
        "source_dimensions": [width, height],
        "output_format": "PNG",
    }
    return output, metadata
