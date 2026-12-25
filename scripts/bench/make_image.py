from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

img = Image.new("RGB", (1024, 768), (245, 240, 230))
d = ImageDraw.Draw(img)
d.rectangle([60, 60, 360, 300], fill=(220, 40, 40))
d.ellipse([450, 80, 750, 380], fill=(40, 90, 220))
d.polygon([(820, 340), (960, 80), (1000, 340)], fill=(40, 170, 70))
d.line([(60, 450), (980, 450)], fill=(0, 0, 0), width=6)
try:
    font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 64)
except OSError:
    font = ImageFont.load_default()
d.text((80, 500), "Strata 测试 2026", fill=(20, 20, 20), font=font)
d.text((80, 620), "RTX 4060 8GB", fill=(120, 60, 160), font=font)
img.save(Path(__file__).with_name("test.png"))
