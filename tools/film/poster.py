"""Render cover artwork from the same geometry and recorded scenario as the film."""

from pathlib import Path
import base64
from playwright.sync_api import sync_playwright

here = Path(__file__).resolve().parent
root = here.parents[1]
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.goto((here / 'index.html').as_uri())
    url = page.evaluate("""()=>{
        c.setTransform(1.2,0,0,1.2,0,0)
        block(0,0,1600,900,ink)
        c.save()
        c.beginPath()
        c.rect(678,0,922,900)
        c.clip()
        const k=1.78
        c.translate(1154,459)
        c.scale(k,k)
        c.translate(-1040,-400)
        c.drawImage(street,-500,-300,2600,1440)
        const f=window.cases.crossing[13].frames.find(s=>s[0]===2000)
        const y=555-70*f[1],old=555-70*f[2]
        line(1040,old,1040,y,white,3,[6,7])
        rider(1040,old,0,true)
        rider(1040,y,2)
        for(const v of [y,old]){
          line(1074,v,1160,v,white,2,[6,5])
          line(1145,v,1161,v,white,3)
        }
        line(1153,old,1153,y,white,2)
        c.restore()
        tag('4.01 m',1355,464,orange,ink,'center',43)
        tag('Last report',1026,222,ink,white,'right',31)
        tag('Cyclist now',1026,720,mint,ink,'right',31)
        logo(97,114,white,1.65)
        text('Where is',65,348,96,white,700,'left',562)
        text('the cyclist',65,459,96,white,700,'left',560)
        text('now?',65,570,96,mint,700,'left',560)
        text('A blind junction on QNX 8.0',69,791,34,'#c2d9e3',500)
        return canvas.toDataURL('image/jpeg',.96)
    }""")
    (root / 'build').mkdir(exist_ok=True)
    (root / 'build/BlindClock-Cover.jpg').write_bytes(base64.b64decode(url.split(',')[1]))
    browser.close()
