from pathlib import Path
import os
from PIL import Image, ImageDraw, ImageFont, ImageOps
root=Path('public')
origin=(os.environ.get('URL') or os.environ.get('RENDER_EXTERNAL_URL') or '').rstrip('/')
production=os.environ.get('CONTEXT','production')=='production'
if not origin.startswith('https://'): raise SystemExit('Missing valid RENDER_EXTERNAL_URL')
for p in root.rglob('*.html'):
    html=p.read_text(encoding='utf-8').replace('__STETFORD_ORIGIN__',origin).replace(' undefined"','"')
    if production: html=html.replace('noindex, nofollow','index, follow')
    p.write_text(html,encoding='utf-8')
codes=["en","ru","uk","de","fr","es","ar","zh","ja","pt","it","ko","hi","tr","pl"]
urls=[origin+('/' if c=='en' else '/'+c+'/') for c in codes]
(root/'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+u+'</loc></url>' for u in urls)+'</urlset>',encoding='utf-8')
(root/'robots.txt').write_text('User-agent: *\nAllow: /\nSitemap: '+origin+'/sitemap.xml\n' if production else 'User-agent: *\nDisallow: /\n',encoding='utf-8')
# Social card: original approved hero art and existing silver S mark.
bg=ImageOps.fit(Image.open(root/'assets/scene-1.webp').convert('RGB'),(1200,630))
bg=Image.blend(bg,Image.new('RGB',bg.size,'#071525'),.78)
d=ImageDraw.Draw(bg)
def bez(a,b,c,e):
    return [tuple((1-t)**3*a[i]+3*(1-t)**2*t*b[i]+3*(1-t)*t*t*c[i]+t**3*e[i] for i in range(2)) for t in [j/40 for j in range(41)]]
points=bez((198,13),(132,-3),(62,20),(49,49))+[(144,39)]+bez((144,39),(122,64),(74,78),(29,82))+bez((29,82),(100,106),(181,64),(190,40))+[(99,49)]+bez((99,49),(123,25),(160,16),(198,13))
d.polygon([(x*2.2+350,y*2.2+65) for x,y in points],fill='#c9dfed')
def font(size):
    for path in ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf','/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf']:
        if Path(path).exists():return ImageFont.truetype(path,size)
    return ImageFont.load_default(size=size)
for y,s,size,color in [(330,'STETFORD',88,'#eef5fc'),(435,'Protection 24/7',47,'#86d6ff'),(520,'Intelligent Security Systems',24,'#d8e6f4')]:
    d.text((600,y),s,font=font(size),fill=color,anchor='mm')
bg.save(root/'assets/social-card.jpg',quality=91)
