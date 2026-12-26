/* Run with Node and playwright on NODE_PATH. Serve only the local bundle in memory. */
const { chromium } = require('playwright');
const path = require('node:path');
const fs = require('node:fs');
const assert = require('node:assert/strict');
(async () => {
  const browser = await chromium.launch({channel: process.env.WOLF_BROWSER || 'msedge', headless:true});
  try {
    for (const scenario of ['legacy','malformed','boundary','studio']) {
      const page = await browser.newPage();
      const dir = path.resolve(__dirname, '..', scenario === 'studio' ? 'Studio' : 'Loader', 'ui_dist');
      const errors = [];
      page.on('pageerror', e => errors.push(e.message));
      await page.route('**/*', route => {
        const url = new URL(route.request().url());
        if (url.origin !== 'http://wolf.test') return route.abort();
        const file = path.resolve(dir, '.' + url.pathname);
        if (!file.startsWith(dir + path.sep) || !fs.existsSync(file)) return route.abort();
        if (scenario === 'boundary' && file.endsWith('.js')) {
          const js = fs.readFileSync(file, 'utf8');
          return route.fulfill({contentType:'text/javascript',body:js.replace(
            'function(){let{lang:e,setLang:t,tr:n}=ar(),{api:r,isDesktop:i,env:a,prefs:o}=aa()',
            'function(){throw Error("fixture");let{lang:e,setLang:t,tr:n}=ar(),{api:r,isDesktop:i,env:a,prefs:o}=aa()')});
        }
        return route.fulfill({path:file});
      });
      await page.addInitScript(scenario => {
        const manifest = scenario === 'legacy' ? {name:'Ultraviolet'} :
          {author:{},name:null,gameEdition:42,textures:[null,{},'A.png'],movies:'clip',texts:[{file:'a',virtualPath:{}}]};
        const mods = [{id:'test',filename:'test.wolfmod',sizeKb:10,order:0,enabled:true,manifest}];
        window.pywebview = {api:{
          get_shared_lang:async()=>({lang:'en'}),check_integrity:async()=>({verified:true}),
          get_setup_status:async()=>({welcomeDismissed:true}),
          ...(scenario==='studio' ? {get_env_info:async()=>({isDesktop:true})} :
            {get_loader_state:async()=>({mods,ok:true,conflicts:[],profiles:[]})})
        }};
      },scenario);
      await page.goto('http://wolf.test/index.html');
      const expected = {legacy:'Ultraviolet',malformed:'test.wolfmod',boundary:'Reload',studio:'Extractor'}[scenario];
      await page.getByText(expected,{exact:false}).first().waitFor({timeout:5500}).catch(async e=>{
        console.log((await page.locator('body').innerText()).slice(0,400),errors.slice(0,3));throw e;
      });
      if (['legacy','malformed'].includes(scenario)) {
        const search = page.locator('input[placeholder*="earch"]').first();
        await search.fill('unknown',{timeout:3000});
        await page.waitForTimeout(200);
        assert.match(await page.locator('body').innerText(),/Unknown/);
      }
      assert.deepEqual(errors,[]);
      await page.close();
      console.log('PASS',scenario);
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1});
