"""Create clearly labelled illustrative visuals from the project's saved outline."""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import textwrap


def generate_outline_roadmap(chapters, output_path):
    if not chapters:
        raise ValueError("Create a chapter outline before generating a roadmap.")
    width, height = 1600, 1050
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    try:
        title_font = ImageFont.truetype("DejaVuSans-Bold.ttf", 42)
        item_font = ImageFont.truetype("DejaVuSans.ttf", 25)
        small_font = ImageFont.truetype("DejaVuSans.ttf", 20)
    except OSError:
        title_font = item_font = small_font = ImageFont.load_default()
    draw.text((70, 45), "BOOK ROADMAP", fill="#17324d", font=title_font)
    draw.text((72, 105), "Illustrative chapter sequence — not factual evidence", fill="#555555", font=small_font)
    cols = 2
    rows = (len(chapters) + cols - 1) // cols
    margin_x, gap_x, top, gap_y = 70, 70, 190, 35
    box_w = (width - 2 * margin_x - gap_x) // cols
    box_h = min(170, (height - top - 100 - (rows - 1) * gap_y) // rows)
    positions = []
    for index, chapter in enumerate(chapters):
        row = index // cols
        col = index % cols
        x = margin_x + col * (box_w + gap_x)
        y = top + row * (box_h + gap_y)
        positions.append((x, y))
        draw.rounded_rectangle((x, y, x + box_w, y + box_h), radius=22,
                               outline="#2b6f91", width=4, fill="#edf5f8")
        draw.ellipse((x + 20, y + 20, x + 72, y + 72), fill="#2b6f91")
        draw.text((x + 35, y + 29), str(index + 1), fill="white", font=item_font)
        title = chapter.get("title", f"Chapter {index + 1}")
        wrapped = textwrap.wrap(title, width=34)[:3]
        for line_no, line in enumerate(wrapped):
            draw.text((x + 95, y + 25 + line_no * 34), line, fill="#17324d", font=item_font)
        objective = chapter.get("objective", "")
        summary = textwrap.wrap(objective, width=48)[:2]
        for line_no, line in enumerate(summary):
            draw.text((x + 24, y + 100 + line_no * 26), line, fill="#4d5963", font=small_font)
    # Connect the chapter boxes in their reading order with subtle arrows.
    for index in range(len(positions) - 1):
        x1, y1 = positions[index]
        x2, y2 = positions[index + 1]
        start = (x1 + box_w // 2, y1 + box_h)
        end = (x2 + box_w // 2, y2)
        if index % 2 == 0 and index + 1 < len(positions):
            start = (x1 + box_w, y1 + box_h // 2)
            end = (x2, y2 + box_h // 2)
        draw.line((start, end), fill="#7a8d99", width=3)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path, format="PNG")
    return output_path
