"""Apply semantic colors to the checked-in Tailwind and React production assets.
Run after patch_ui.py. Preserve original colors as the Amber fallback.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"


def role(code, prop):
    c = code.lower()
    bg = "background" in prop
    border = "border" in prop
    if c in ("00ff00", "000000", "ffffff"):
        return None
    if c in ("e59a3c", "d98829", "f5c076", "c8741e", "f0a84e", "c87f2d", "c87c38"):
        if bg:
            return "over" if c in ("f0a84e", "d98829") else "primary"
        return "primary" if border else "link"
    if c in ("46a758", "53b866"):
        return "goodfill" if bg else "good"
    if c in ("b93838", "cc4646", "b83b3b"):
        return "badfill" if bg else "bad"
    if c in ("140d08", "0b170d", "0b1712", "fff8f4", "fff8f0") and prop == "color":
        return "on"
    if c in ("f6efe6", "fff4e3", "fff4e6"):
        return "ink"
    if c in ("ded1c3", "cbb8a6", "d9c7b5", "d9c4af"):
        return "sub"
    if c in ("8bc4e6", "ffe1b0", "d8a17a"):
        return "link"
    if c == "d6a6f5":
        return "other"
    if c in ("f09a6a", "3c321b", "5b4a2d", "7a542b", "92400e"):
        return "warnbg" if bg else "warn"
    r, g, b = bytes.fromhex(c)
    if g > r and g > b:
        return "goodbg" if bg else "good"
    if (g == b and g < r) or c in ("f4b4a2", "5a2d24", "4a2820", "c84b31", "d45534",
                                    "c85a28", "f07152", "f2a898", "f5b09a", "7d4432"):
        return "badbg" if bg else "bad"
    if border:
        return "line" if r < 100 else "strong"
    if not bg:
        return "muted"
    if c in ("120d0a", "0d0907"):
        return "page"
    if c in ("0e0a08", "140d08", "140f0c", "16100c", "18110d"):
        return "input"
    if c in ("2c2119", "2a1e12", "2b1f11", "261c10", "21170e", "21180e"):
        return "selected"
    if c in ("2e221a", "31251d", "3a2b21", "3c2d22", "453428", "473426"):
        return "hover"
    return "panel" if r < 34 else "raised"


def css_rule(match):
    selector, body = match.groups()
    if "checkerboard" in selector or "shadow-" in selector or "00FF00" in selector:
        return match[0]
    code = re.search(r'\\#([a-fA-F0-9]{6})', selector)
    def decl(d):
        prop, value = d.groups()
        if prop == 'color-scheme':
            return d[0]
        if prop == 'scrollbar-color':
            return 'scrollbar-color:var(--wf-thumb,#4d392b) var(--wf-track,#120d0a)'
        if 'var(' in value or prop.startswith('--'):
            return d[0]
        if not any(p in prop for p in ("color","background","border","outline","shadow","fill")):
            return d[0]
        def themed(m):
            tint = code[1] if code else m[0][1:]
            if tint.lower() == "0a0705":
                return m[0]
            key = role(tint, prop)
            if "scrollbar" in selector:
                key = "thumb" if "thumb" in selector and tint == "3d2d22" else "track" if tint == "140e0b" else key
            if "checkbox]:before" in selector:
                key = "on"
            if "autofill" in selector:
                key = "input" if "shadow" in prop else "ink"
            if "outline" in prop:
                key = "primary"
            if "decoration-" in selector and tint.lower() == "e59a3c":
                key = "active"
            if not key:
                return m[0]
            if m[0].startswith("oklab"):
                if not code:
                    return m[0]
                alpha = float(m[0].split('/')[-1][:-1])
                if not alpha:
                    return m[0]
                return f"color-mix(in srgb,var(--wf-{key},#{tint}) {alpha*100:g}%, transparent)"
            return f"var(--wf-{key},{m[0]})"
        return prop+":"+re.sub(r"#[a-fA-F0-9]{6}\b|oklab\([^)]*/[.\d]+\)",themed,value)
    return selector+"{"+re.sub(r"([\w-]+):([^;]+)",decl,body)+"}"


def inline(match):
    prop, value = match.groups()
    def token(m):
        key = role(m[1], prop)
        if key:
            return f"var(--wf-{key},{m[0]})"
        return m[0]
    def tint(m):
        role = {"229,154,60":"primary", "200,75,49":"bad", "74,222,128":"good"}[m[1]]
        return f"color-mix(in srgb,var(--wf-{role},rgb({m[1]})) {float(m[2])*100:g}%,transparent)"
    value = re.sub(r"rgba\((229,154,60|200,75,49|74,222,128),([.\d]+)\)", tint, value)
    return prop+":"+re.sub(r"#([0-9a-fA-F]{6})\b",token,value)


def patch(app):
    folder = ROOT / app / "ui_dist"
    index = folder / "index.html"
    html = index.read_text("utf-8")
    if "wolf-theme" not in html:
        html = html.replace('<head>', '''<head>
    <script>
      let initialTheme = "github";
      try { initialTheme = localStorage.getItem("wolf-theme") || initialTheme; } catch {}
      document.documentElement.dataset.theme = ["github","microsoft","amber"].includes(initialTheme) ? initialTheme : "github";
    </script>''').replace('color:#B7A492','color:var(--wf-muted,#B7A492)')
        index.write_bytes(html.encode())
    css = folder / "assets/index-zAgTD-yr.css"
    js = folder / "assets/index-BGh5pZPM.js"
    style = css.read_text("utf-8").split("/* Wolf theme tokens.")[0].rstrip()
    source = js.read_text("utf-8")
    if "function WolfThemePicker(" not in source:
        style = re.sub(r"([^{}]+)\{([^{}]*)\}",css_rule,style)
        marker = '$.jsxs(`div`,{className:`flex items-center p-0.5 bg-[#18120E] border border-[#35281F] rounded-lg`,role:`group`,"aria-label":`Language`'
        assert source.count(marker) == 2
        source = source.replace(marker,'$.jsx(WolfThemePicker,{}),'+marker)
        source = source.replace('O===`full`?`bg-[#B93838] text-[#FFF8F4]',
                                'O===`full`?`wolf-edition bg-[#B93838] text-[#FFF8F4]')
        source = source.replace(' · Amber Edition','').replace(' · Edycja bursztynowa','')
        source = re.sub(r"(color|background|border|backgroundColor|borderColor):((?:[\w.]+\?)?[\x60'][^'\\\x60\n]{0,125}[\x60'](?::[\x60'][^'\\\x60\n]{0,90}[\x60'])?)",inline,source)
    else:
        source = source[:source.index('/* Wolf theme selector.')] + source[source.index('an.createRoot(document.getElementById'):]

    before = 'an.createRoot(document.getElementById'
    assert source.count(before)==1
    script = (SCRIPTS/'theme.js').read_text('utf-8-sig')
    source = source.replace(before, script+before)
    js.write_bytes(source.encode())
    css.write_bytes((style+"\n"+(SCRIPTS/'theme.css').read_text('utf-8-sig')).encode())


if __name__ == "__main__":
    for app in ("Loader", "Studio"):
        patch(app)
