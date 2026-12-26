"""WolfMedia — UE 5.8 IoStore overlay builder for Wolf Mod Ecosystem.
Copyright (c) 2026 Minekcio. Builds non-destructive patches without editing base archives."""
import sys, os, struct, json, zipfile, subprocess, re, time, threading, shutil, ctypes as ct
from pathlib import Path
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

NAME = "WolfMedia_9_P"
# retoc's container identifier for this exact filename. Checked after packing.
CID = bytes.fromhex("fd833cebf6053c60")
U32 = struct.Struct("<I")
_PROGRESS_LOCK = threading.Lock()
tools = None
_language = "en"


def _tr(pl_text, en_text):
    return pl_text if _language == "pl" else en_text


if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def emit_progress(percent: int, phase: str, message: str, detail: str = "", current: int = 0, total: int = 0):
    payload = {
        "percent": max(0, min(100, int(percent))),
        "phase": phase,
        "message": message,
        "detail": detail,
        "current": int(current),
        "total": int(total),
    }
    line = "@@WML_PROGRESS@@" + json.dumps(payload, ensure_ascii=True)
    with _PROGRESS_LOCK:
        sys.stdout.write(line + "\n")
        sys.stdout.flush()

def check(valid, msg):
    if not valid:
        raise ValueError(msg)

def _resolve_tool(tool: str) -> Path:
    exe_name = tool + ".exe"
    script_dir = Path(__file__).resolve().parent
    candidates = [
        script_dir / "tools" / exe_name,
        script_dir / exe_name,
    ]
    if tool == "ffmpeg":
        # Check WML root, sibling Wolf Mod Studio (root, Data, Data/tools), and shared ecosystem config
        candidates.extend([
            script_dir.parent / exe_name,
            script_dir.parent.parent / "Wolf Mod Studio" / exe_name,
            script_dir.parent.parent / "Wolf Mod Studio" / "Data" / exe_name,
            script_dir.parent.parent / "Wolf Mod Studio" / "Data" / "tools" / exe_name,
            script_dir.parent.parent / exe_name,
        ])
        try:
            eco_base = os.environ.get("LOCALAPPDATA") or str(Path.home())
            eco_cfg = Path(eco_base) / "WolfModEcosystem" / "config.json"
            if eco_cfg.is_file():
                shared_ff = str(json.loads(eco_cfg.read_text(encoding="utf-8")).get("ffmpegPath") or "").strip()
                if shared_ff:
                    candidates.append(Path(shared_ff))
        except Exception:
            pass
    if tools:
        candidates.append(tools / exe_name)
    for cand in candidates:
        if cand.is_file():
            return cand
    found = shutil.which(exe_name) or shutil.which(tool)
    if found:
        return Path(found)
    if tool == "ffmpeg":
        local_app = os.environ.get("LOCALAPPDATA") or ""
        if local_app:
            wg = Path(local_app) / "Microsoft" / "WinGet" / "Packages"
            if wg.is_dir():
                for pkg in wg.iterdir():
                    if pkg.is_dir() and "ffmpeg" in pkg.name.lower():
                        hit = next(pkg.rglob("ffmpeg.exe"), None)
                        if hit and hit.is_file():
                            return hit
    if tool == "ffmpeg":
        raise FileNotFoundError(
            _tr("Brak ffmpeg.exe. Umieść go w Data/tools/ lub zainstaluj poleceniem winget install Gyan.FFmpeg i uruchom ponownie WML.",
            "Missing required tool: ffmpeg.exe (needed for audio/voice conversion). "
            "Download ffmpeg-release-essentials.zip from https://www.gyan.dev/ffmpeg/builds/ "
            "and place bin/ffmpeg.exe into Data/tools/ffmpeg.exe (or install via 'winget install Gyan.FFmpeg' on Windows 11), then restart WML.")
        )
    raise FileNotFoundError(
        _tr(f"Brak narzędzia {exe_name}. Dodaj je do Data/tools/ lub PATH.",
            f"Missing required tool: {exe_name}. Place it inside Data/tools/{exe_name} (or add it to PATH).")
    )

def _ensure_oo2core(tools_dir: Path, utoc_path: str = ""):
    """Locate oo2core_9_win64.dll from the user's game/FModel/WMS folders if not already in Data/tools/.
    Never redistributed with WML for copyright compliance; retoc.exe also supports automatic fetching."""
    target = tools_dir / "oo2core_9_win64.dll"
    if target.is_file():
        return target
    search_roots = []
    if utoc_path:
        up = Path(utoc_path).resolve()
        for parent in up.parents:
            search_roots.append(parent)
            if len(search_roots) >= 4:
                break
    script_dir = Path(__file__).resolve().parent
    search_roots.extend([
        script_dir.parent.parent / "Wolf Mod Studio" / "Data",
        script_dir.parent.parent / "FModel" / "Output" / ".data",
        Path.home() / "Downloads",
    ])
    for root in search_roots:
        if not root or not root.is_dir():
            continue
        for rel in (
            "oo2core_9_win64.dll",
            "Output/.data/oo2core_9_win64.dll",
            "Engine/Binaries/ThirdParty/Oodle/Win64/oo2core_9_win64.dll",
            "Engine/Binaries/Win64/oo2core_9_win64.dll",
        ):
            cand = root / rel
            if cand.is_file():
                try:
                    tools_dir.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(cand, target)
                    return target
                except OSError:
                    return cand
    return None

def run(tool, *args):
    exe_path = _resolve_tool(tool)
    result = subprocess.run([exe_path, *args], cwd=exe_path.parent,
                            capture_output=True, creationflags=0x08000000)
    if result.returncode:
        raise RuntimeError(tool + ": " + (result.stderr or result.stdout)[-500:].decode(errors="replace"))
    return result.stdout

def make_header(base, ids):
    check(base[:8]==b"nCoI\x05\0\0\0", _tr('Nieznana wersja nagłówka IoStore', 'Unknown IoStore header version'))
    n, = U32.unpack_from(base,16)
    packages = {base[i:i+8]: (i-20)*2 for i in range(20,20+n*8,8)}
    end=20+8*n
    records=base[end+4:end+4+U32.unpack_from(base,end)[0]]
    keys=sorted(ids, key=lambda x:int.from_bytes(x,"little"))
    table=bytearray(16*len(keys))
    for row,key in enumerate(keys):
        for offset,width in [(0,8),(8,20)]:
            pos=packages[key]+offset
            count,delta=struct.unpack_from("<II",records,pos)
            if count:
                data=records[pos+delta:pos+delta+width*count]
                check(len(data)==width*count, _tr('Uszkodzona tabela zależności', 'Corrupt dependency table'))
                field=row*16+offset
                struct.pack_into("<II",table,field,count,len(table)-field)
                table.extend(data)
    prefix=base[:8]+CID+U32.pack(len(keys))+b"".join(keys)+U32.pack(len(table))+table+bytes(20)
    return prefix+struct.pack("<QQI",len(prefix)+16,4,0)

def texture(data, path):
    out=bytearray(data)
    for m in re.finditer(rb"PF_(BC7|DXT[15]|B8G8R8A8|G8)\0",data):
        w,h,depth,slen=struct.unpack_from("<IIII",data,m.start()-16)
        if slen==len(m[0]) and depth==1 and 0<w<=16384 and 0<h<=16384:
            break
    else:
        raise ValueError(_tr('Nieobsługiwany format tekstury ', 'Unsupported texture format: ')+path.name)
    fmt=m[1]
    skip,levels=struct.unpack_from("<II",data,m.end())
    check(not skip and 0<levels<=16, _tr('Nieznany układ mipmap', 'Unknown mipmap layout'))
    pos=m.end()+8
    with Image.open(path) as src:
        im=src.convert("RGBA")
    if im.size!=(w,h):
        im=im.resize((w,h),Image.Resampling.LANCZOS)
    for level in range(levels):
        check(U32.unpack_from(data,pos)[0]==level, _tr('Błędny indeks mipmapy', 'Invalid mipmap index'))
        pos+=4
        if fmt==b"B8G8R8A8":
            encoded=im.tobytes("raw","BGRA")
        elif fmt==b"G8":
            encoded=im.convert("L").tobytes()
        else:
            pw,ph=(w+3)&~3,(h+3)&~3
            padded=im
            if (pw,ph)!=(w,h):
                padded=Image.new("RGBA",(pw,ph))
                padded.paste(im)
                if pw>w:
                    padded.paste(im.crop((w-1,0,w,h)).resize((pw-w,h)),(w,0))
                if ph>h:
                    padded.paste(padded.crop((0,h-1,pw,h)).resize((pw,ph-h)),(0,h))
            if fmt==b"BC7":
                encoded=_compress_bc7(padded.tobytes(),pw,ph)
            elif fmt==b"DXT5":
                encoded=_compress_bc3(padded.tobytes(),pw,ph)
            else:
                encoded=_compress_bc1(padded.tobytes(),pw,ph)[:pw*ph//2]
        end=pos+len(encoded)
        check(data[end:end+12]==struct.pack("<III",w,h,1),_tr('Nieobsługiwana zewnętrzna mipmapa ', 'Unsupported external mipmap: ')+path.name)
        out[pos:end]=encoded
        pos=end+12
        if level+1<levels:
            w,h=max(1,w//2),max(1,h//2)
            im=im.resize((w,h),Image.Resampling.LANCZOS)
    return out

def sound(data,bulk,path):
    at=data.rfind(b"ABEU")
    check(at>0 and data.count(b"ABEU")==1, _tr('Nieznany format Bink Audio', 'Unknown Bink Audio format'))
    channels=data[at+5]
    rate,samples=struct.unpack_from("<II",data,at+8)
    check(channels in (1,2) and 8000<=rate<=96000 and 0<samples<=rate*600,_tr('Nieprawidłowy nagłówek audio', 'Invalid audio header'))
    pcm=run("ffmpeg","-v","error","-nostdin","-protocol_whitelist","file,pipe","-i",path,
            "-map","0:a:0","-af",f"aresample={rate},apad,atrim=end_sample={samples}",
            "-ac",str(channels),"-ar",str(rate),"-f","s16le","pipe:1")
    check(len(pcm)==channels*samples*2, _tr('Zła długość PCM', 'Invalid PCM length'))
    buf=ct.create_string_buffer(max(65536,len(pcm)+32768))
    used=ct.c_int()
    rc=encode(pcm,len(pcm),rate,channels,4,1,buf,len(buf),ct.byref(used))
    check(not rc and 28<used.value<=len(buf),_tr('Bink Audio kod {}', 'Bink Audio code {}').format(rc))
    snd=buf[:used.value]
    check(snd[:4]==b"ABEU" and snd[5]==channels and snd[8:16]==data[at+8:at+16],_tr('Błędny nagłówek Bink', 'Invalid Bink header'))
    count,stride=struct.unpack_from("<HH",snd,24)
    check(count>0 and stride==1,_tr('Nieobsługiwana tabela Bink', 'Unsupported Bink table'))
    lengths=list(struct.unpack_from(f"<{count}H",snd,28))
    frames=snd[28+2*count:]
    if lengths[0]==0:
        lengths=lengths[1:]+[len(frames)-sum(lengths)]
    check(sum(lengths)==len(frames) and min(lengths)>0,_tr('Niepełne ramki Bink', 'Incomplete Bink frames'))
    out=bytearray(data)
    out[at:at+28]=snd[:24]+b"\0\0"+snd[26:28]
    stream=bytearray()
    old=cursor=0
    desc=at+36
    while old<len(bulk):
        flag,index,size,again,start=struct.unpack_from("<5I",data,desc)
        check(flag==3 and size==again and size>15 and bulk[old:old+4]==b"SEEK",_tr('Nieznany układ SEEK', 'Unknown SEEK layout'))
        resource=data.find(struct.pack("<QQQI",old,0xffffffffffffffff,size,0x10501),0,at)
        check(resource>0,_tr('Brak opisu danych SoundWave', 'Missing SoundWave metadata'))
        num=U32.unpack_from(bulk,old+11)[0] if old+size<len(bulk) else len(lengths)
        part,lengths=lengths[:num],lengths[num:]
        check(num>0 and len(part)==num,_tr('Zła liczba ramek w bloku', 'Invalid frame count in block'))
        limit=cursor+sum(part)
        block=bulk[old:old+11]+struct.pack(f"<IH{num-1}H",num,0,*part[:-1])+frames[cursor:limit]
        struct.pack_into("<Q",out,resource,len(stream))
        struct.pack_into("<Q",out,resource+16,len(block))
        struct.pack_into("<II",out,desc+8,len(block),len(block))
        stream.extend(block)
        cursor=limit
        old+=size
        desc+=20
    check(old==len(bulk) and cursor==len(frames) and not lengths,_tr('Niepełne dane audio', 'Incomplete audio data'))
    return out,stream

def expand_sprite(raw):
    """Expand only cooked Paper2D quads, preserving the original pivot and pixel scale."""
    if len(raw)<204 or raw[-4:]!=bytes.fromhex("c1832a9e") or U32.unpack_from(raw,len(raw)-204)[0]!=6:
        return None
    vertices=list(struct.iter_unpack("<4d",raw[-200:-8]))
    for axis in (0,1):
        uv=sorted(set(v[axis+2] for v in vertices))
        coords=sorted(set(v[axis] for v in vertices),reverse=axis==1)
        if len(uv)!=2 or len(coords)!=2 or not (0<=uv[0]<uv[1]<=1):
            return None
        scale=round((coords[1]-coords[0])/(uv[1]-uv[0]))
        if abs(scale) not in (1440,2160,2560,2880,3840,5120):
            return None
        origin=round(coords[0]-scale*uv[0])
        if any(abs(v[axis]-origin-scale*v[axis+2])>0.1 for v in vertices):
            return None
        for i,v in enumerate(vertices):
            value=float(v[axis+2]==uv[1])
            row=list(v)
            row[axis]=origin+scale*value
            row[axis+2]=value
            vertices[i]=row
    return raw[:-200]+b"".join(struct.pack("<4d",*row) for row in vertices)+raw[-8:]

_LOCRES_MAGIC = struct.pack("<4I", 0x7574140E, 0xFC034A67, 0x9D90154A, 0x1B7F37C3)


def _locres_read_fstring(data: bytes, pos: int):
    check(pos + 4 <= len(data), _tr('Uszkodzony FString w .locres (EOF)', 'Corrupt FString in .locres (unexpected end of file)'))
    length = struct.unpack_from("<i", data, pos)[0]
    pos += 4
    if length == 0:
        return "", pos
    if length > 0:
        check(pos + length <= len(data), _tr('Uszkodzony ANSI/UTF-8 FString w .locres', 'Corrupt ANSI/UTF-8 FString in .locres'))
        raw = data[pos : pos + length]
        pos += length
        if raw.endswith(b"\x00"):
            raw = raw[:-1]
        try:
            return raw.decode("utf-8"), pos
        except UnicodeDecodeError:
            return raw.decode("latin-1", errors="replace"), pos
    byte_len = (-length) * 2
    check(pos + byte_len <= len(data), _tr('Uszkodzony UTF-16LE FString w .locres', 'Corrupt UTF-16LE FString in .locres'))
    raw = data[pos : pos + byte_len]
    pos += byte_len
    txt = raw.decode("utf-16-le", errors="replace")
    if txt.endswith("\x00"):
        txt = txt[:-1]
    return txt, pos


def _locres_write_fstring(text: str) -> bytes:
    if not text:
        return struct.pack("<i", 0)
    if all(ord(ch) < 128 and ch != "\x00" for ch in text):
        raw = text.encode("ascii") + b"\x00"
        return struct.pack("<i", len(raw)) + raw
    raw16 = text.encode("utf-16-le") + b"\x00\x00"
    return struct.pack("<i", -(len(raw16) // 2)) + raw16


def _parse_locres_bytes(data: bytes) -> dict:
    check(len(data) >= 4, _tr('Pusty plik .locres', 'Empty .locres file'))
    if len(data) >= 25 and data[:16] == _LOCRES_MAGIC:
        version = data[16]
        check(version in (1, 2, 3), _tr('Nieobsługiwana wersja .locres: {}', 'Unsupported .locres version: {}').format(version))
        str_offset = struct.unpack_from("<q", data, 17)[0]
        check(25 <= str_offset < len(data), _tr('Nieprawidłowy offset tablicy napisów .locres', 'Invalid .locres string table offset'))
        spos = str_offset
        str_count = struct.unpack_from("<I", data, spos)[0]
        spos += 4
        string_table = []
        for _ in range(str_count):
            s_val, spos = _locres_read_fstring(data, spos)
            if version >= 2:
                spos += 4
            string_table.append(s_val)
        pos = 25
        if version >= 2:
            pos += 4  # entries_count
        ns_count = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        entries = []
        for _ in range(ns_count):
            ns_hash = None
            if version >= 2:
                ns_hash = struct.unpack_from("<I", data, pos)[0]
                pos += 4
            ns_name, pos = _locres_read_fstring(data, pos)
            key_count = struct.unpack_from("<I", data, pos)[0]
            pos += 4
            for _ in range(key_count):
                key_hash = None
                if version >= 2:
                    key_hash = struct.unpack_from("<I", data, pos)[0]
                    pos += 4
                key_name, pos = _locres_read_fstring(data, pos)
                source_hash = struct.unpack_from("<I", data, pos)[0]
                pos += 4
                str_idx = struct.unpack_from("<i", data, pos)[0]
                pos += 4
                text_val = string_table[str_idx] if 0 <= str_idx < len(string_table) else ""
                entries.append({
                    "namespace": ns_name,
                    "key": key_name,
                    "text": text_val,
                    "nsHash": ns_hash,
                    "keyHash": key_hash,
                    "sourceHash": source_hash,
                })
        return {"version": version, "entries": entries}

    # Legacy v0
    pos = 0
    ns_count = struct.unpack_from("<I", data, pos)[0]
    pos += 4
    entries = []
    for _ in range(ns_count):
        ns_name, pos = _locres_read_fstring(data, pos)
        key_count = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        for _ in range(key_count):
            key_name, pos = _locres_read_fstring(data, pos)
            source_hash = struct.unpack_from("<I", data, pos)[0]
            pos += 4
            text_val, pos = _locres_read_fstring(data, pos)
            entries.append({
                "namespace": ns_name,
                "key": key_name,
                "text": text_val,
                "nsHash": None,
                "keyHash": None,
                "sourceHash": source_hash,
            })
    return {"version": 0, "entries": entries}


def _patch_locres_bytes(orig_bytes: bytes, overrides: dict) -> tuple[bytes, int]:
    """Patch ONLY overridden (namespace, key) entries in .locres, preserving all untouched strings & hashes."""
    parsed = _parse_locres_bytes(orig_bytes)
    version = parsed["version"]
    entries = parsed["entries"]

    applied = 0
    ns_order = []
    ns_hashes = {}
    ns_entries = {}
    for e in entries:
        ns = e["namespace"]
        key = e["key"]
        new_e = dict(e)
        if (ns, key) in overrides:
            new_val = str(overrides[(ns, key)])
            if new_val != new_e["text"]:
                new_e["text"] = new_val
                applied += 1
        if ns not in ns_entries:
            ns_order.append(ns)
            ns_hashes[ns] = e["nsHash"]
            ns_entries[ns] = []
        ns_entries[ns].append(new_e)

    if applied == 0:
        return orig_bytes, 0

    out = bytearray()
    if version == 0:
        out.extend(struct.pack("<I", len(ns_order)))
        for ns in ns_order:
            out.extend(_locres_write_fstring(ns))
            items = ns_entries[ns]
            out.extend(struct.pack("<I", len(items)))
            for e in items:
                out.extend(_locres_write_fstring(e["key"]))
                out.extend(struct.pack("<I", int(e["sourceHash"]) & 0xFFFFFFFF))
                out.extend(_locres_write_fstring(e["text"]))
    else:
        str_to_idx = {}
        str_list = []
        str_refs = []
        for ns in ns_order:
            for e in ns_entries[ns]:
                txt = e["text"]
                if txt not in str_to_idx:
                    str_to_idx[txt] = len(str_list)
                    str_list.append(txt)
                    str_refs.append(1)
                else:
                    str_refs[str_to_idx[txt]] += 1

        out.extend(_LOCRES_MAGIC)
        out.extend(struct.pack("<B", version))
        out.extend(struct.pack("<q", 0))
        if version >= 2:
            total_count = sum(len(ns_entries[ns]) for ns in ns_order)
            out.extend(struct.pack("<I", total_count))
        out.extend(struct.pack("<I", len(ns_order)))
        for ns in ns_order:
            if version >= 2:
                out.extend(struct.pack("<I", int(ns_hashes[ns] or 0) & 0xFFFFFFFF))
            out.extend(_locres_write_fstring(ns))
            items = ns_entries[ns]
            out.extend(struct.pack("<I", len(items)))
            for e in items:
                if version >= 2:
                    out.extend(struct.pack("<I", int(e["keyHash"] or 0) & 0xFFFFFFFF))
                out.extend(_locres_write_fstring(e["key"]))
                out.extend(struct.pack("<I", int(e["sourceHash"]) & 0xFFFFFFFF))
                out.extend(struct.pack("<i", str_to_idx[e["text"]]))

        str_offset = len(out)
        struct.pack_into("<q", out, 17, str_offset)
        out.extend(struct.pack("<I", len(str_list)))
        for txt, ref_cnt in zip(str_list, str_refs):
            out.extend(_locres_write_fstring(txt))
            if version >= 2:
                out.extend(struct.pack("<i", ref_cnt))

    patched = bytes(out)
    verify = _parse_locres_bytes(patched)
    check(len(verify["entries"]) == len(entries), _tr('Weryfikacja spójności .locres nie powiodła się', '.locres consistency check failed'))
    return patched, applied


def _patch_pak_json_bytes(orig_bytes: bytes, overrides: dict) -> tuple[bytes, int]:
    obj = json.loads(orig_bytes.decode("utf-8-sig"))
    applied = 0

    def _walk(node, prefix=""):
        nonlocal applied
        if isinstance(node, dict):
            for k, v in list(node.items()):
                nxt = f"{prefix}.{k}" if prefix else str(k)
                if isinstance(v, str):
                    if ("", nxt) in overrides and overrides[("", nxt)] != v:
                        node[k] = str(overrides[("", nxt)])
                        applied += 1
                else:
                    _walk(v, nxt)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                nxt = f"{prefix}[{i}]"
                if isinstance(v, str):
                    if ("", nxt) in overrides and overrides[("", nxt)] != v:
                        node[i] = str(overrides[("", nxt)])
                        applied += 1
                else:
                    _walk(v, nxt)

    _walk(obj)
    if applied == 0:
        return orig_bytes, 0
    return json.dumps(obj, indent=2, ensure_ascii=False).encode("utf-8"), applied


def _patch_pak_lines_bytes(orig_bytes: bytes, overrides: dict) -> tuple[bytes, int]:
    try:
        text_str = orig_bytes.decode("utf-8-sig")
        enc = "utf-8"
    except UnicodeDecodeError:
        text_str = orig_bytes.decode("utf-16", errors="ignore")
        enc = "utf-16"
    lines = text_str.splitlines()
    applied = 0
    for idx in range(len(lines)):
        key = f"L{idx + 1:05d}"
        if ("", key) in overrides and overrides[("", key)] != lines[idx]:
            lines[idx] = str(overrides[("", key)])
            applied += 1
    if applied == 0:
        return orig_bytes, 0
    nl = "\r\n" if "\r\n" in text_str else "\n"
    trailing = nl if text_str.endswith(("\n", "\r")) else ""
    return (nl.join(lines) + trailing).encode(enc), applied


def _resolve_pak_text_vpath(req_vpath: str, rel_fallback: str, pak_by_lower: dict, text_by_tail: dict, text_by_pair: dict):
    for raw in (req_vpath, rel_fallback):
        clean = str(raw or "").replace("\\", "/").lstrip("/")
        if not clean:
            continue
        if clean.lower().endswith(".json") and ".locres.json" in clean.lower():
            clean = clean[:-5]
        low = clean.casefold()
        if low in pak_by_lower:
            return pak_by_lower[low]
        pos = low.find("content/")
        tail = low[pos + len("content/") :] if pos >= 0 else low
        if tail in text_by_tail and len(text_by_tail[tail]) == 1:
            return text_by_tail[tail][0]
        parts = [p for p in tail.split("/") if p]
        if len(parts) >= 2:
            pair = f"{parts[-2]}/{parts[-1]}"
            if pair in text_by_pair and len(text_by_pair[pair]) == 1:
                return text_by_pair[pair][0]
    return None

def _zen_export(data):
    # UE 5.8, unversioned package with one contiguous export and package tag.
    h=struct.unpack_from("<10I",data)
    start,entry=h[1],h[8]
    check(h[0]==0 and 40<=entry and entry+72==h[9]<=start and
          data[-4:]==bytes.fromhex("c1832a9e") and
          struct.unpack_from("<QQ",data,entry)==(0,len(data)-start-4),
          _tr('Nieobsługiwany układ eksportu Zen', 'Unsupported Zen export layout'))
    return start,entry+8

def _zen_string(value,wide=False):
    if not value:
        return bytes(4)
    check("\0" not in value,_tr('Znak NUL w tłumaczeniu', 'Embedded NUL in translation'))
    wide=wide or not value.isascii()
    payload=(value+"\0").encode("utf-16le" if wide else "ascii")
    return struct.pack("<i",-len(payload)//2 if wide else len(payload))+payload

def _locale_fields(data):
    pos,_=_zen_export(data)
    def take(n):
        nonlocal pos
        check(0<=n<=len(data)-4-pos,_tr('Nieprawidłowe pole lokalizacji', 'Invalid localization field'))
        pos+=n
        return data[pos-n:pos]
    def number():
        return struct.unpack("<i",take(4))[0]
    def string():
        n=number()
        if not n:
            return ""
        s=take(max(n,-2*n)).decode("utf-16le" if n<0 else "ascii")
        check(s.endswith("\0") and "\0" not in s[:-1],_tr('Nieprawidłowy FString', 'Invalid FString'))
        return s[:-1]
    check(take(2)==b"\x01\x05" and number()==15,_tr('Nieznana tabela języków', 'Unknown language table'))
    langs=[string() for _ in range(15)]
    check(len(set(langs))==15 and "pl" in langs,_tr('Nieprawidłowe języki', 'Invalid languages'))
    count=number()
    check(0<=count<=100000,_tr('Nieprawidłowa liczba wierszy', 'Invalid row count'))
    for _ in range(count):
        check(take(2)==b"\0\x05",_tr('Nieznany wiersz lokalizacji', 'Unknown localization row'))
        key=string()
        check(number()==len(langs),_tr('Nieprawidłowa liczba tłumaczeń', 'Incorrect translation count'))
        for lang in langs:
            begin=pos
            value=string()
            yield begin,pos,key,lang,value
    check(take(4)==bytes(4) and pos==len(data)-4,_tr('Nieoczekiwane dane na końcu lokalizacji', 'Unexpected localization tail'))

def _native_texts(docs,paths,source,chunks,output,matched=None):
    exact=defaultdict(dict)
    patterns=[]
    for doc in docs:
        path=doc.get("virtualPath","").replace("\\","/").lstrip("./").casefold()
        for item in doc.get("overrides") or []:
            if item.get("original") and isinstance(item.get("text"),str):
                exact[path][item["original"]]=item["text"]
        for rule in doc.get("rules") or []:
            if not rule.get("find") or rule.get("enabled") is False:
                continue
            pat=re.escape(rule["find"])
            if rule.get("wholeWord"):
                pat=r"(?<!\w)"+pat+r"(?!\w)"
            patterns.append((re.compile(pat,0 if rule.get("caseSensitive") else re.I),rule.get("replace","")))
    counts={}
    if not exact and not patterns:
        return counts
    for key,v in paths.items():
        path=v.lstrip("./").casefold()
        local="/bacchus/text/da_localizetextdata_" in path
        credits="/bacchus/eventscript/staffroll/" in path and Path(path).stem.startswith(("da_staffroll","dt_staffroll"))
        mapping=exact.get(path,{})
        if not path.endswith(".uasset") or not ((local and (mapping or patterns)) or (credits and mapping)):
            continue
        data=(source/key).read_bytes()
        start,size_at=_zen_export(data)
        edits=[]
        if local:
            for a,b,_,_,old in _locale_fields(data):
                if not old:
                    continue
                new=mapping.get(old,old)
                for pattern,repl in patterns:
                    new=pattern.sub(lambda m: repl,new)
                if new!=old:
                    edits.append((a,b,_zen_string(new,data[a+3]==255)))
                    if matched is not None and mapping.get(old)==new:
                        matched.add((path,old,new))
        else:
            # Only complete, explicitly requested serialized strings in credits.
            for old,new in mapping.items():
                for raw in {_zen_string(old),_zen_string(old,True)}:
                    for match in re.finditer(re.escape(raw),data[start:-4]):
                        edits.append((start+match.start(),start+match.end(),_zen_string(new,raw[3]==255)))
                        if matched is not None:
                            matched.add((path,old,new))
        if not edits:
            continue
        out=bytearray()
        prev=0
        for a,b,raw in sorted(edits):
            check(prev<=a and start<=a<b<=len(data)-4,_tr('Nakładające się pola tłumaczeń', 'Overlapping translation fields'))
            out.extend(data[prev:a])
            out.extend(raw)
            prev=b
        out.extend(data[prev:])
        struct.pack_into("<Q",out,size_at,len(out)-start-4)
        _zen_export(out)
        if local:
            list(_locale_fields(out))
        (chunks/key).write_bytes(out)
        output[key]=v
        counts[Path(v).stem]=len(edits)
    return counts

def build_native_texts(docs,paths,source,chunks,output):
    matched=set()
    counts=_native_texts(docs,paths,source,chunks,output,matched)
    requested=[(doc.get("virtualPath","").replace("\\","/").lstrip("./").casefold(),
                item.get("original"),item.get("text"))
               for doc in docs for item in doc.get("overrides") or []]
    missing=sum(x not in matched for x in requested)
    return dict(nativeTexts=counts,nativeTextMissing=missing,
                nativeTextComplete=bool(requested and not missing))

_ep = None


def _compress_bc7(rgba: bytes, pw: int, ph: int) -> bytes:
    if bc is not None:
        surf = bc.RGBASurface(rgba, pw, ph)
        return bc.compress_blocks_bc7(surf, bc.BC7EncSettings.from_profile("alpha_fast"))
    params = _ep.BC7CompressBlockParams()
    params.m_max_partitions = 16
    params.m_uber_level = 0
    return _ep.compress_bc7(rgba, pw, ph, params)


def _compress_bc3(rgba: bytes, pw: int, ph: int) -> bytes:
    if bc is not None:
        return bc.compress_blocks_bc3(bc.RGBASurface(rgba, pw, ph))
    return _ep.compress_bc3(rgba, pw, ph)


def _compress_bc1(rgba: bytes, pw: int, ph: int) -> bytes:
    if bc is not None:
        return bc.compress_blocks_bc1(bc.RGBASurface(rgba, pw, ph))
    return _ep.compress_bc1(rgba, pw, ph)


def main(job):
    global tools,bc,_ep,encode,_language
    cfg=json.loads(job.read_text("utf-8"))
    _language = cfg.get("lang", "en")
    script_dir=Path(__file__).resolve().parent
    local_tools=script_dir/"tools"
    cfg_tools=Path(cfg["tools"]) if cfg.get("tools") else None
    tools=local_tools if (local_tools/"retoc.exe").is_file() else (cfg_tools or local_tools)
    for extra_sys in (local_tools, cfg_tools, script_dir, (cfg_tools.parent/"_internal") if cfg_tools else None):
        if extra_sys and extra_sys.is_dir() and str(extra_sys) not in sys.path:
            sys.path.append(str(extra_sys))
    bc = None
    _ep = None
    try:
        import ispc_texcomp._ispc_texcomp as _bc_mod
        bc = _bc_mod
    except Exception:
        try:
            import _etcpak_none as _ep_mod
            _ep = _ep_mod
        except Exception as exc:
            raise RuntimeError(
                _tr(f"Brak kompresora BC7/DXT w Data/tools/ (ispc_texcomp lub _etcpak_none.pyd): {exc}",
                    _tr(f"Brak kompresora BC7/DXT w Data/tools/ (ispc_texcomp lub _etcpak_none.pyd): {exc}",
                    f"Missing BC7/DXT texture compressor in Data/tools/ (ispc_texcomp or _etcpak_none.pyd): {exc}"))
            ) from exc
    binka_path=next((p for p in (local_tools/"binka.dll", script_dir/"binka.dll", (cfg_tools/"binka.dll") if cfg_tools else None) if p and p.is_file()), None)
    check(binka_path is not None, _tr('Brak biblioteki binka.dll w Data/tools/', 'Missing binka.dll in Data/tools/'))
    encode=ct.CDLL(str(binka_path)).prism_encode_binka
    encode.argtypes=[ct.c_void_p]+[ct.c_int]*5+[ct.c_void_p,ct.c_int,ct.POINTER(ct.c_int)]
    root=job.parent
    original=root/"original"
    patch=root/"patch"
    chunks=patch/"chunks"
    chunks.mkdir(parents=True)
    emit_progress(4, "unpack_utoc", _tr('Rozpakowywanie kontenera gry (retoc)...', 'Unpacking base game container (retoc)...'), Path(cfg["utoc"]).name)
    _ensure_oo2core(tools, cfg.get("utoc", ""))
    run("retoc","unpack-raw",cfg["utoc"],original)
    manifest=json.loads((original/"manifest.json").read_text("utf-8"))
    check(manifest["version"]=="ReplaceIoChunkHashWithIoHash",_tr('Nieznana wersja UTOC', 'Unknown UTOC version'))
    paths=manifest["chunk_paths"]
    source=original/"chunks"
    targets=defaultdict(list)
    for key,v in paths.items():
        if v.endswith(".uasset") and "/Content/" in v and "/Movie/" not in v:
            targets[Path(v).stem.casefold()].append(key)
    # FileMediaSource and .locres can be opened early at boot before Lua hooks run.
    emit_progress(14, "index_movies", _tr('Indeksowanie filmów i plików tekstowych z archiwum gry (repak)...',
        'Indexing movies and text files in the game archive (repak)...'))
    pak_tree=root/"pak_overlay"
    pak_tree.mkdir()
    base_pak=Path(cfg["utoc"]).with_suffix(".pak")
    original_pak_files=run("repak","list",base_pak).decode("utf-8").splitlines()
    by_name=defaultdict(list)
    pak_by_lower={}
    text_by_tail=defaultdict(list)
    text_by_pair=defaultdict(list)
    for virtual in original_pak_files:
        vlow=virtual.casefold()
        pak_by_lower[vlow]=virtual
        if virtual.startswith("PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/") and virtual.lower().endswith(".mp4"):
            by_name[Path(virtual).name.casefold()].append(virtual)
        if vlow.endswith((".locres", ".json", ".csv", ".txt", ".po")):
            pos=vlow.find("content/")
            tail=vlow[pos+len("content/"):] if pos>=0 else vlow
            text_by_tail[tail].append(virtual)
            parts=[p for p in tail.split("/") if p]
            if len(parts)>=2:
                text_by_pair[f"{parts[-2]}/{parts[-1]}"].append(virtual)
    movies=set()
    text_deltas=defaultdict(dict)
    native_docs=[]
    raw_patched_texts=set()
    selected={}
    skipped=[]
    duplicates=0
    total_mods=len(cfg["mods"])
    emit_progress(18, "extract_mods", _tr('Odczyt i rozpakowywanie zasobów z paczek .wolfmod...',
        'Reading and extracting .wolfmod assets...'), "", 0, total_mods)
    for mod_idx, package in enumerate(cfg["mods"], 1):
        emit_progress(18 + int((mod_idx - 1) * 4 / max(1, total_mods)), "extract_mods", _tr('Rozpakowywanie paczki {} / {}...', 'Extracting package {} / {}...').format(mod_idx, total_mods), Path(package).name, mod_idx, total_mods)
        with zipfile.ZipFile(package) as z:
            man=json.loads(z.read("wolfmod.json").decode("utf-8-sig"))
            refs=defaultdict(deque)
            for kind in ("textures", "audio"):
                items = man.get(kind)
                if not isinstance(items, list):
                    continue
                for item in items:
                    if isinstance(item, dict):
                        name = item.get("file") or item.get("filename")
                        if isinstance(name, str):
                            refs[name.casefold()].append(item)
            for entry in z.infolist():
                folder,_,name=entry.filename.replace("\\","/").partition("/")
                if folder=="movies" and name.lower().endswith(".mp4"):
                    options=by_name[Path(name).name.casefold()]
                    if len(options)==1:
                        dst=(pak_tree/options[0]).resolve()
                        check(dst.is_relative_to(pak_tree),_tr('Zła ścieżka wideo', 'Invalid video path'))
                        dst.parent.mkdir(parents=True,exist_ok=True)
                        dst.write_bytes(z.read(entry))
                        movies.add(options[0])
                    continue
                if folder=="texts" and not entry.is_dir():
                    if name.lower().endswith(".json"):
                        try:
                            tdoc=json.loads(z.read(entry).decode("utf-8-sig"))
                        except Exception:
                            skipped.append(Path(name).name)
                            continue
                        if str(tdoc.get("sourceType") or "") in ("ue_runtime_text", "runtime_rules"):
                            native_docs.append(tdoc)
                            continue
                        req_vp=str(tdoc.get("virtualPath") or "")
                        matched_vp=_resolve_pak_text_vpath(req_vp, name, pak_by_lower, text_by_tail, text_by_pair)
                        if not matched_vp:
                            skipped.append(Path(name).name)
                            continue
                        for ov in tdoc.get("overrides") or []:
                            if isinstance(ov, dict) and "text" in ov:
                                key_pair=(str(ov.get("namespace") or ""), str(ov.get("key") or ""))
                                if key_pair in text_deltas[matched_vp]:
                                    duplicates+=1
                                text_deltas[matched_vp][key_pair]=str(ov["text"])
                    elif name.lower().endswith(".locres"):
                        matched_vp=_resolve_pak_text_vpath("", name, pak_by_lower, text_by_tail, text_by_pair)
                        if matched_vp:
                            dst=(pak_tree/matched_vp).resolve()
                            check(dst.is_relative_to(pak_tree),_tr('Zła ścieżka .locres', 'Invalid .locres path'))
                            dst.parent.mkdir(parents=True,exist_ok=True)
                            dst.write_bytes(z.read(entry))
                            raw_patched_texts.add(matched_vp)
                        else:
                            skipped.append(Path(name).name)
                    continue
                if folder not in ("textures","audio") or entry.is_dir():
                    continue
                audio=folder=="audio"
                name=Path(name).name
                queue=refs[name.casefold()]
                meta=queue.popleft() if queue else {}
                stem=Path(name).stem.casefold()
                requested=str(meta.get("targetKey" if audio else "targetPattern") or "").replace("\\","/").split("/")[-1].split(".")[0].casefold()
                def candidates(x):
                    return [k for k in targets[x] if ("/Audio/" in paths[k])==audio and "/Bacchus/" in paths[k]]
                matches=candidates(requested) or candidates(re.sub(r"__wml[0-9]+$", "", stem))
                if len(matches)>1 and audio:
                    label=(str(meta.get("label",""))+" "+str(meta.get("sourceGroup",""))+" "+str(meta.get("targetKey",""))).casefold()
                    sub="/SE/" if "sfx" in label or "efekty" in label or "/se/" in label else "/Voice/"
                    matches=[k for k in matches if sub in paths[k]]
                if len(matches)!=1:
                    skipped.append(name)
                    continue
                key=matches[0]
                if key in selected:
                    duplicates+=1
                local=root/(key+(".audio" if audio else ".png"))
                local.write_bytes(z.read(entry))
                selected[key]=(audio,local)
    output={}
    total_selected=len(selected)
    done_count=0
    last_emit=0.0
    counter_lock=threading.Lock()
    if total_selected:
        emit_progress(22, "convert", _tr('Konwersja tekstur i audio Bink (0 / {})...',
            'Converting textures and Bink audio (0 / {})...').format(total_selected), "", 0, total_selected)
    def convert(key):
        nonlocal done_count, last_emit
        audio,local=selected[key]
        try:
            data=(source/key).read_bytes()
            if audio:
                bulkkey=key[:-2]+"02"
                check(bulkkey in paths and paths[bulkkey][:-6]==paths[key][:-7],_tr('Brak zgodnego ubulk', 'No matching ubulk file'))
                data,bulk=sound(data,(source/bulkkey).read_bytes(),local)
                (chunks/bulkkey).write_bytes(bulk)
                output[bulkkey]=paths[bulkkey]
            else:
                data=texture(data,local)
            (chunks/key).write_bytes(data)
            output[key]=paths[key]
            now=time.monotonic()
            should_emit=False
            with counter_lock:
                done_count+=1
                cur=done_count
                if cur==1 or cur==total_selected or (now-last_emit)>=0.12:
                    last_emit=now
                    should_emit=True
            if should_emit:
                pct=22+int((cur/max(1,total_selected))*56)
                asset_name=Path(paths[key]).stem
                emit_progress(pct, "convert", _tr('Konwersja zasobów ({} / {})...', 'Converting assets ({} / {})...').format(cur, total_selected), asset_name, cur, total_selected)
        except Exception as e:
            raise RuntimeError(paths[key]+": "+str(e)) from e
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(convert,selected))
    emit_progress(79, "sprites", _tr("Dopasowywanie geometrii sprite'ów Paper2D...", 'Adjusting Paper2D sprite geometry...'))
    sprite_count=0
    for key,(is_sound,_) in selected.items():
        if is_sound: continue
        target=paths[key][:-7]+"_Sprite.uasset"
        for sprite in targets.get(Path(target).stem.casefold(),[]):
            if paths[sprite]!=target: continue
            expanded=expand_sprite((source/sprite).read_bytes())
            if expanded:
                (chunks/sprite).write_bytes(expanded)
                output[sprite]=target
                sprite_count+=1
    patched_texts=set(raw_patched_texts)
    total_text_overrides=0
    if text_deltas:
        total_td=len(text_deltas)
        for td_idx, (target_vp, ov_map) in enumerate(text_deltas.items(), 1):
            if not ov_map:
                continue
            emit_progress(79 + int((td_idx - 1) * 3 / max(1, total_td)), "patch_texts", _tr('Łatanie tekstów / .locres ({} / {})...', 'Patching text and .locres ({} / {})...').format(td_idx, total_td), Path(target_vp).name, td_idx, total_td)
            orig_bytes=run("repak","get",base_pak,target_vp)
            low_vp=target_vp.lower()
            if low_vp.endswith(".locres"):
                patched_bytes, applied=_patch_locres_bytes(orig_bytes, ov_map)
            elif low_vp.endswith(".json"):
                patched_bytes, applied=_patch_pak_json_bytes(orig_bytes, ov_map)
            else:
                patched_bytes, applied=_patch_pak_lines_bytes(orig_bytes, ov_map)
            if applied>0:
                dst=(pak_tree/target_vp).resolve()
                check(dst.is_relative_to(pak_tree),_tr('Zła ścieżka pliku tekstowego', 'Invalid text file path'))
                dst.parent.mkdir(parents=True,exist_ok=True)
                dst.write_bytes(patched_bytes)
                patched_texts.add(target_vp)
                total_text_overrides+=applied

    pak_entries=movies | patched_texts
    native=build_native_texts(native_docs,paths,source,chunks,output)
    if output or pak_entries:
        emit_progress(83, "pack_iostore", _tr('Pakowanie kontenera IoStore (WolfMedia_9_P.utoc / .ucas)...',
            'Packing IoStore container (WolfMedia_9_P.utoc / .ucas)...'))
        base=next(source.glob("????????????????00000006")).read_bytes()
        (chunks/(CID.hex()+"00000006")).write_bytes(make_header(base,{bytes.fromhex(k[:16]) for k in output if k.endswith("01")}))
        manifest["chunk_paths"]=output
        (patch/"manifest.json").write_text(json.dumps(manifest),encoding="utf-8")
        toc=root/(NAME+".utoc")
        run("retoc","pack-raw",patch,toc)
        check(toc.read_bytes()[56:64]==CID,_tr('Nieprawidłowy identyfikator IoStore', 'Invalid IoStore identifier'))
        emit_progress(90, "verify_iostore", _tr('Weryfikacja integralności IoStore (retoc verify)...',
            'Verifying IoStore integrity (retoc verify)...'))
        run("retoc","verify",toc)
        emit_progress(94, "pack_movies", _tr('Pakowanie WolfMedia_9_P.pak (filmy: {}, teksty: {})...',
            'Packing WolfMedia_9_P.pak (movies: {}, text files: {})...').format(len(movies), len(patched_texts)))
        pak=root/(NAME+".pak")
        run("repak","pack",pak_tree,pak,"--version","V11")
        check(set(run("repak","list",pak).decode("utf-8").splitlines())==pak_entries,_tr('Niezgodny indeks pak (filmy/teksty)', 'PAK index mismatch for movies or text files'))
    emit_progress(100, "done", _tr('Zakończono budowanie nakładki WolfMedia.', 'WolfMedia overlay built.'))
    voices=sum(v[0] for v in selected.values())
    result=dict(movies=len(movies),texts=len(patched_texts),textOverrides=total_text_overrides,sprites=sprite_count,audio=voices,textures=len(selected)-voices,skipped=skipped,duplicates=duplicates)
    result.update(native)
    result["textOverrides"]+=sum(native["nativeTexts"].values())
    (root/"result.json").write_text(json.dumps(result),encoding="utf-8")
if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())

