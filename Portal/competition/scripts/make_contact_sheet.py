"""Create a labeled contact sheet used only for human visual slide review."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parents[1] / "rendered"
files = sorted(root.glob("slide-*.png"), key=lambda path: int(path.stem.split("-")[-1]))
cols, cell_w, image_h, gap, label_h = 4, 409, 230, 24, 40
rows = (len(files) + cols - 1) // cols
sheet = Image.new("RGB", (cols * (cell_w + gap) + gap, rows * (image_h + label_h + gap) + gap), "#DCE6DF")
draw = ImageDraw.Draw(sheet)
for index, file in enumerate(files):
    x = gap + (index % cols) * (cell_w + gap)
    y = gap + (index // cols) * (image_h + label_h + gap)
    with Image.open(file) as image:
        tile = image.convert("RGB").resize((cell_w, image_h), Image.Resampling.LANCZOS)
        sheet.paste(tile, (x, y))
    draw.text((x + 3, y + image_h + 8), f"SLIDE {index + 1:02d}", fill="#163B46")
sheet.save(root / "review-contact.png")
print(f"Prepared contact sheet for {len(files)} slides at {sheet.size[0]}x{sheet.size[1]}.")
