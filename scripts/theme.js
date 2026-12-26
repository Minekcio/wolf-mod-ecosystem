/* Wolf theme selector. Uses the existing React and JSX runtime in ui_dist. */
const wolfThemes = {amber:"Classic", github:"GitHub", microsoft:"Office"};
function WolfThemePicker() {
  const {lang:language} = ar();
  const [theme,setTheme] = T.useState(document.documentElement.dataset.theme || "github");
  const [failed,setFailed] = T.useState(false);
  const label = language === "pl" ? "Motyw" : "Theme";
  const revision = T.useRef(0);
  const pending = T.useRef(Promise.resolve());
  function show(key) {
    if (!Object.hasOwn(wolfThemes, key)) return;
    document.documentElement.dataset.theme = key;
    setTheme(key);
    try { localStorage.setItem("wolf-theme",key); } catch {}
  }
  T.useEffect(() => {
    let live = true;
    async function sync() {
      const api = window.pywebview?.api;
      if (!api?.get_shared_theme) return;
      const r = revision.current;
      try {
        await pending.current;
        const key = await api.get_shared_theme();
        if (live && r === revision.current) show(key);
      } catch {}
    }
    sync();
    window.addEventListener("pywebviewready",sync);
    window.addEventListener("focus",sync);
    return () => {
      live=false;
      window.removeEventListener("pywebviewready",sync);
      window.removeEventListener("focus",sync);
    };
  },[]);
  function choose(event) {
    const key = event.target.value;
    const r = ++revision.current;
    setFailed(false);
    show(key);
    const api = window.pywebview?.api;
    if (api?.set_shared_theme) pending.current = pending.current.then(async () => {
      try {
        if (await api.set_shared_theme(key)) return;
      } catch {}
      if (r === revision.current) setFailed(true);
    });
  }
  return $.jsxs(T.Fragment,{children:[$.jsx(WolfCaption,{language}),$.jsxs("label",{className:"wolf-theme",title:label+" · "+wolfThemes[theme],children:[
    $.jsx("svg",{width:16,height:16,viewBox:"0 0 24 24",fill:"none",stroke:"currentColor",strokeWidth:1.7,
      "aria-hidden":true,children:$.jsx("path",{d:"M12 2a10 10 0 1 0 0 20c2 0 2.5-2 1.4-3.3-1.3-1.6-.4-3.7 1.7-3.7h2A4.9 4.9 0 0 0 22 10C22 5.6 17.2 2 12 2ZM6 11h2M9 7h2M14 6.8h2M17 10h2"})}),
    $.jsx("span",{children:wolfThemes[theme]}),
    $.jsx("svg",{width:11,height:11,viewBox:"0 0 12 12","aria-hidden":true,children:$.jsx("path",{d:"M2 4l4 4 4-4",stroke:"currentColor",strokeWidth:1.6,fill:"none"})}),
    $.jsx("select",{"aria-label":label,value:theme,onChange:choose,
      children:Object.entries(wolfThemes).map(([key,name])=>$.jsx("option",{value:key,children:name},key))}),
    failed && $.jsx("span",{role:"alert",children:language==="pl"?"Nie zapisano motywu":"Theme not saved"})
  ]})]});
}
// Only replace the caption after the desktop host confirms native drag support.
function WolfCaption({language}) {
  const [state, setState] = T.useState(null);
  const pl = language === "pl";
  T.useEffect(() => {
    let live = true, started = false;
    const root = document.documentElement;
    async function start() {
      if (!live || started || !window.pywebview?.api?.window_frame) return;
      started = true;
      try {
        const status = await window.pywebview.api.window_frame("enable");
        if (!live || !status) return;
        root.classList.add("wolf-frame");
        setState(status);
      } catch {}
    }
    async function sync() {
      if (!root.classList.contains("wolf-frame")) return;
      try {
        const status = await window.pywebview.api.window_frame("state");
        if (live && status) setState(status);
      } catch {}
    }
    // Defer until after React's mount/cleanup pass.
    const initial = setTimeout(start, 0);
    let timer;
    function resized() {
      clearTimeout(timer);
      timer = setTimeout(sync, 90);
    }
    window.addEventListener("pywebviewready",start);
    window.addEventListener("resize",resized);
    return () => {
      live = false;
      clearTimeout(initial);
      clearTimeout(timer);
      window.removeEventListener("pywebviewready",start);
      window.removeEventListener("resize",resized);
      root.classList.remove("wolf-frame");
      if (started) window.pywebview.api.window_frame("disable").catch(()=>{});
    };
  },[]);
  if (!state) return null;
  function control(action, label, path) {
    return $.jsx("button",{type:"button",title:label,"aria-label":label,
      onClick:()=>window.pywebview.api.window_frame(action),
      children:$.jsx("svg",{width:12,height:12,viewBox:"0 0 12 12",fill:"none",stroke:"currentColor",
        "aria-hidden":true,children:$.jsx("path",{d:path})})});
  }
  return $.jsxs("div",{className:"wolf-caption",children:[
    control("minimize",pl?"Minimalizuj":"Minimize","M1 6.5h10"),
    state.maximized ? control("toggle",pl?"Przywr??":"Restore","M1.5 3.5h7v7h-7z M3.5 3V1.5h7v7H9") :
      control("toggle",pl?"Maksymalizuj":"Maximize","M1.5 1.5h9v9h-9z"),
    control("close",pl?"Zamknij":"Close","M1 1l10 10M11 1L1 11")
  ]});
}

// Keep the title bar outside the scrollport, including when navigation wraps.
function WolfShell({children:[header,...content],...props}) {
  return $.jsxs("div",{...props,children:[header,
    $.jsx("div",{className:"wolf-scroll",children:
      $.jsx("div",{className:"wolf-content",children:content})})]});
}
function wolfScrollTarget() {
  return document.querySelector(".wolf-frame .wolf-scroll") || document.scrollingElement;
}
