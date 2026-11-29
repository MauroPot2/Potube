"""Generate app icons from a simple original vector-like monogram."""
from pathlib import Path
from PIL import Image, ImageDraw

out = Path("build/icons")
out.mkdir(parents=True, exist_ok=True)
im = Image.new("RGBA", (1024, 1024))
d = ImageDraw.Draw(im)
d.rounded_rectangle((64, 64, 960, 960), radius=205, fill="#C52E42")
d.rounded_rectangle((300, 240, 430, 790), radius=55, fill="white")
d.rounded_rectangle((360, 240, 755, 595), radius=160, fill="white")
d.rounded_rectangle((435, 365, 625, 470), radius=52, fill="#C52E42")
im.save(out / "potube.png")
im.save(out / "potube.ico", sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])
im.save(out / "potube.icns")
