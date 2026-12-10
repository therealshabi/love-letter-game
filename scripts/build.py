"""Builds the game from src/.

  python3 scripts/build.py

Outputs
  deploy/   - what Vercel serves: index.html + engine.js, libraries and fonts from the jsDelivr CDN
  dist/love-letter.html - one self-contained file (library + fonts inlined), works with no CDN
Run `npm install` first (the standalone build reads the library and fonts from node_modules).
"""
import base64, hashlib, os, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
NM = ROOT / 'node_modules'
src = (ROOT / 'src/index.src.html').read_text()
eng = (ROOT / 'src/engine.js').read_text()

MQTT_VER, FONT_VER = '5.17.0', '5.3.0'
FONTS = [('Cinzel', 'cinzel', 600, 'normal'), ('Cinzel', 'cinzel', 800, 'normal'),
         ('Cormorant Garamond', 'cormorant-garamond', 500, 'normal'),
         ('Cormorant Garamond', 'cormorant-garamond', 700, 'normal'),
         ('Cormorant Garamond', 'cormorant-garamond', 500, 'italic'),
         ('Nunito', 'nunito', 700, 'normal'), ('Nunito', 'nunito', 800, 'normal')]

def build_deploy():
    mq = (NM / 'mqtt/dist/mqtt.min.js').read_bytes() if (NM / 'mqtt').exists() else None
    sri = 'sha384-lZUG9jmSBWAyKNozVczkWRUdfxVgKyhOKY1Do0G71s6q+DxHIsq+JAHZNGb9nFoO'
    if mq is not None:
        assert sri == 'sha384-' + base64.b64encode(hashlib.sha384(mq).digest()).decode(), 'mqtt version changed: update MQTT_VER and sri'
    cdn = 'https://cdn.jsdelivr.net/npm/'
    links = ''.join(f'<link rel="stylesheet" href="{cdn}@fontsource/{p}@{FONT_VER}/{w}{"-italic" if st == "italic" else ""}.css">' for _, p, w, st in FONTS)
    h = src.replace('<style>/*FONTS*/</style>', f'<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>{links}')
    h = h.replace('<script>/*MQTT*/</script>', f'<script src="{cdn}mqtt@{MQTT_VER}/dist/mqtt.min.js" integrity="{sri}" crossorigin="anonymous"></script>')
    h = h.replace('<script>\n/*ENGINE*/\n</script>', '<script src="engine.js"></script>')
    h = h.replace(LIB_MSG_OLD, LIB_MSG_NEW)
    # versioned picture URLs: safe to cache for a year (vercel.json), and a changed picture gets a new URL
    import json
    art = {f.stem: f'art/{f.name}?v={hashlib.sha256(f.read_bytes()).hexdigest()[:10]}' for f in sorted((ROOT / 'art').glob('*.webp'))}
    h = h.replace('null/*ART*/', json.dumps(art))
    assert '/*' + 'ENGINE*/' not in h and '/*' + 'MQTT*/' not in h and '/*' + 'FONTS*/' not in h
    (ROOT / 'deploy').mkdir(exist_ok=True)
    (ROOT / 'deploy/index.html').write_text(h)
    (ROOT / 'deploy/engine.js').write_text(eng)
    (ROOT / 'deploy/art').mkdir(exist_ok=True)
    for f in sorted((ROOT / 'art').glob('*.webp')): (ROOT / 'deploy/art' / f.name).write_bytes(f.read_bytes())

def build_standalone():
    mq = (NM / 'mqtt/dist/mqtt.min.js').read_text()
    assert '</script' not in mq.lower()
    css = ''.join(
        f"@font-face{{font-family:'{n}';font-weight:{w};font-style:{st};font-display:swap;src:url(data:font/woff2;base64,"
        f"{base64.b64encode((NM / f'@fontsource/{p}/files/{p}-latin-{w}-{st}.woff2').read_bytes()).decode()}) format('woff2')}}"
        for n, p, w, st in FONTS)
    import json
    art = {f.stem: 'data:image/webp;base64,' + base64.b64encode(f.read_bytes()).decode() for f in sorted((ROOT / 'art').glob('*.webp'))}
    out = src.replace('null/*ART*/', json.dumps(art)).replace('/*FONTS*/', css).replace('/*ENGINE*/', eng).replace('/*MQTT*/', mq)
    (ROOT / 'dist').mkdir(exist_ok=True)
    (ROOT / 'dist/love-letter.html').write_text(out)

LIB_MSG_OLD = """  if (window.crypto && crypto.subtle && window.mqtt) return true;
  $app.innerHTML = `<div class="col center"><div class="seal">${sealSVG}</div><h2>Open this over https</h2><p>This page needs a secure (https://) address to connect players. Host it on Netlify, GitHub Pages or similar and open that link.</p></div>`;"""
LIB_MSG_NEW = """  if (window.crypto && crypto.subtle && window.mqtt) return true;
  const why = !window.mqtt ? ['Couldn\\'t load the game', 'Part of the game failed to download. Check your internet connection and reload the page.'] : ['Open this over https', 'This page needs a secure (https://) address to connect players.'];
  $app.innerHTML = `<div class="col center"><div class="seal">${sealSVG}</div><h2>${why[0]}</h2><p>${why[1]}</p><button onclick="location.reload()">Reload</button></div>`;"""

if __name__ == '__main__':
    build_deploy(); print('built deploy/')
    if NM.exists(): build_standalone(); print('built dist/love-letter.html')
    else: print('skipped dist/ (run npm install first)')
