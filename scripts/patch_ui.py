"""Reapply the UI fix to the two identical v1.0.0 production bundles.
Upstream distributes no JSX sources. Fail on changed anchors rather than guessing.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARDS = """
function wolfManifest(raw, filename) {
  const m = raw && typeof raw === 'object' ? raw : {};
  const text = (value, fallback = '') =>
    typeof value === 'string' || typeof value === 'number' ? String(value).trim() || fallback : fallback;
  const list = key => Array.isArray(m[key]) ? m[key].filter(Boolean) : [];
  const names = key => list(key).map(v => text(v.file ?? v.relPath ?? v)).filter(Boolean);
  const entries = key => list(key).map(v => ({
    file: text(v.file ?? v.filename ?? v.virtualPath ?? v),
    targetPattern: text(v.targetPattern), targetKey: text(v.targetKey),
    virtualPath: text(v.virtualPath), kind: text(v.kind), overrideCount: v.overrideCount
  })).filter(v => v.file);
  return { ...m, id: text(m.id, filename), name: text(m.name, filename),
    author: text(m.author, 'Unknown'), version: text(m.version, '—'),
    description: text(m.description), gameEdition: text(m.gameEdition, 'unknown'),
    movies: names('movies'), paks: names('paks'), audio: entries('audio'),
    textures: entries('textures'), texts: entries('texts') };
}
class WolfErrorBoundary extends T.Component {
  constructor(props) { super(props); this.state = {failed: false}; }
  static getDerivedStateFromError() { return {failed: true}; }
  componentDidCatch(error, info) { console.error('Wolf UI', error, info.componentStack); }
  render() {
    if (!this.state.failed) return this.props.children;
    const pl = document.documentElement.lang === 'pl';
    return $.jsxs('main', {role:'alert', style:{padding:36,color:'#F6EFE6'}, children:[
      $.jsx('h1',{children:pl ? 'Nie udało się wyświetlić okna.' : 'The interface could not be displayed.'}),
      $.jsx('p',{children:pl ? 'Jeśli błąd wystąpił po imporcie, przenieś ostatnią paczkę poza Data/Library i spróbuj ponownie.' :
        'If this happened after importing a mod, move the last package out of Data/Library and retry.'}),
      $.jsx('button',{style:{marginTop:16,padding:12,background:'#92400e'},
        onClick:()=>location.reload(),children:pl ? 'Wczytaj ponownie' : 'Reload'})
    ]});
  }
}
"""


def patch(js):
    if 'class WolfErrorBoundary extends T.Component' in js:
        return js
    for old, new in [
        ('Y=T.useCallback((e,t)=>{e&&(e.librarySignature',
         'Y=T.useCallback((e,t)=>{if(Array.isArray(e?.mods))e={...e,mods:e.mods.filter(Boolean).map(m=>({...m,manifest:wolfManifest(m.manifest,m.filename||"Mod")}))};e&&(e.librarySignature'),
        ('let a=JSON.parse(await r.async(`text`)),o=null,s=n.file(`cover.png`)',
         'let a=wolfManifest(JSON.parse(await r.async(`text`)),e),o=null,s=n.file(`cover.png`)'),
        ('an.createRoot(document.getElementById(`root`)).render($.jsx(ir,',
         GUARDS + 'an.createRoot(document.getElementById(`root`)).render($.jsx(WolfErrorBoundary,{children:$.jsx(ir,'),
    ]:
        if js.count(old) != 1:
            raise ValueError(old)
        js = js.replace(old, new)
    if not js.rstrip().endswith('}));'):
        raise ValueError('Unexpected React root')
    return js.rstrip()[:-2] + '}));\n'


if __name__ == '__main__':
    for app in ('Loader', 'Studio'):
        target = ROOT / app / 'ui_dist/assets/index-BGh5pZPM.js'
        target.write_bytes(patch(target.read_text('utf-8')).encode())
