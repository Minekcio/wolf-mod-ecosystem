/* Wolf theme selector. Uses the existing React and JSX runtime in ui_dist. */
const wolfThemes = {github:"GitHub Dark Colorblind", microsoft:"Microsoft Light", amber:"Amber Classic"};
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
  return $.jsxs("label",{className:"wolf-theme",title:label+" · "+wolfThemes[theme],children:[
    $.jsx("svg",{width:16,height:16,viewBox:"0 0 24 24",fill:"none",stroke:"currentColor",strokeWidth:1.7,
      "aria-hidden":true,children:$.jsx("path",{d:"M12 2a10 10 0 1 0 0 20c2 0 2.5-2 1.4-3.3-1.3-1.6-.4-3.7 1.7-3.7h2A4.9 4.9 0 0 0 22 10C22 5.6 17.2 2 12 2ZM6 11h2M9 7h2M14 6.8h2M17 10h2"})}),
    $.jsx("span",{children:theme==="github"?"GitHub":theme==="microsoft"?"Microsoft":"Amber"}),
    $.jsx("svg",{width:11,height:11,viewBox:"0 0 12 12","aria-hidden":true,children:$.jsx("path",{d:"M2 4l4 4 4-4",stroke:"currentColor",strokeWidth:1.6,fill:"none"})}),
    $.jsx("select",{"aria-label":label,value:theme,onChange:choose,
      children:Object.entries(wolfThemes).map(([key,name])=>$.jsx("option",{value:key,children:name},key))}),
    failed && $.jsx("span",{role:"alert",children:language==="pl"?"Nie zapisano motywu":"Theme not saved"})
  ]});
}
