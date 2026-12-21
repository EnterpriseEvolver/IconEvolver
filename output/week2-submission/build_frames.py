from pathlib import Path
import json, textwrap
from PIL import Image, ImageDraw, ImageFont, ImageOps
root = Path(__file__).resolve().parents[2]
out = Path(__file__).resolve().parent
scenes = json.loads((out/'scenes.json').read_text(encoding='utf-8-sig'))
font_dir = Path('C:/Windows/Fonts')
def font(size, bold=False):
    return ImageFont.truetype(str(font_dir/('segoeuib.ttf' if bold else 'segoeui.ttf')),size)
for index, scene in enumerate(scenes, 1):
    canvas = Image.new('RGB',(1920,1080),'#102c3c')
    draw = ImageDraw.Draw(canvas)
    draw.text((54,27),scene['title'],font=font(49,True),fill='white')
    screenshot = Image.open(root/scene['image']).convert('RGB')
    if scene['image'] == 'output/pinecone-explainer/render/page-5.png':
        # Enlarge the comparison and source URLs for the video frame.
        screenshot = screenshot.crop((0, 0, screenshot.width, round(screenshot.height * 0.595)))
    screenshot.thumbnail((1810,860),Image.Resampling.LANCZOS)
    canvas.paste(screenshot,((1920-screenshot.width)//2,100+(860-screenshot.height)//2))
    draw.rectangle((0,969,1920,1080),fill='#173e50')
    draw.text((54,990),scene['caption'],font=font(33),fill='#e0f3f5')
    draw.text((1780,1034),f'{index}/{len(scenes)}',font=font(25),fill='white')
    canvas.save(out/f'scene-{index:02}.png')
