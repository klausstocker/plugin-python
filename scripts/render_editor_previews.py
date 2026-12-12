"""Regenerate the static /image previews with the already installed Pillow."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1] / "plugins/programming/resources" / "plugins"
SIZE = (1000, 420)
COLORS = {
    "text": "#303942", "keyword": "#8959a8", "function": "#4271ae",
    "string": "#718c00", "number": "#c65d09",
}
EXAMPLES = {
    "Python": ("main.py", [
        [("def", "keyword"), (" ", "text"), ("greet", "function"), ("():", "text")],
        [("    ", "text"), ("return", "keyword"), (" ", "text"), ('"Hello!"', "string")],
        [],
        [("print", "function"), ("(", "text"), ("greet", "function"), ("())", "text")],
    ]),
    "Cpp": ("answer.cpp", [
        [("int", "keyword"), (" ", "text"), ("main", "function"), ("() {", "text")],
        [("    ", "text"), ("return", "keyword"), (" ", "text"), ("0", "number"), (";", "text")],
        [("}", "text")],
    ]),
    "SQL": ("main.sql", [
        [("SELECT", "keyword"), (" name", "text")],
        [("FROM", "keyword"), (" students", "text")],
        [("WHERE", "keyword"), (" active = ", "text"), ("1", "number"), (";", "text")],
    ]),
}


def render(plugin, filename, lines):
    image = Image.new("RGB", SIZE, "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=30)
    for name in ("DejaVuSansMono.ttf", "C:/Windows/Fonts/consola.ttf"):
        try:
            font = ImageFont.truetype(name, 30)
            break
        except OSError:
            continue
    small = ImageFont.load_default(size=23)
    draw.rectangle((0, 0, 999, 419), outline="#cdd4dd", width=2)
    draw.rectangle((2, 2, 997, 64), fill="#f1f3f6")
    draw.line((2, 65, 997, 65), fill="#d9dfe7", width=2)
    draw.text((28, 20), filename, font=small, fill="#303942")
    label = "C++" if plugin == "Cpp" else plugin
    draw.text((968, 20), label, font=small, fill="#687787", anchor="rt")
    draw.rectangle((2, 67, 76, 365), fill="#f7f8fa")
    draw.rectangle((78, 84, 997, 132), fill="#f5f8fc")
    for row, tokens in enumerate(lines):
        y = 93 + row * 53
        draw.text((54, y), str(row + 1), font=font, fill="#929eaa", anchor="rt")
        x = 106
        for token, style in tokens:
            draw.text((x, y), token, font=font, fill=COLORS[style])
            x += draw.textlength(token, font=font)
    draw.line((2, 366, 997, 366), fill="#d9dfe7", width=2)
    draw.text((28, 384), "Example", font=small, fill="#687787")
    draw.text((968, 384), "Read-only", font=small, fill="#687787", anchor="rt")
    image.save(ROOT / plugin / "editor-preview.png", optimize=True)


if __name__ == "__main__":
    for plugin, (filename, lines) in EXAMPLES.items():
        render(plugin, filename, lines)
