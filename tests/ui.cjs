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
          ...(['legacy','studio'].includes(scenario) ? {window_frame: async action=>{
            (window.actions ||= []).push(action);
            return {maximized: true};
          }} : {}),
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
      if (scenario === 'legacy' || scenario === 'studio') {
        const caption = page.locator('.wolf-caption');
        await caption.waitFor({timeout:3000});
        for (const width of [980,1171,1280,1451,1541,1920]) {
          await page.setViewportSize({width,height:820});
          const geometry = await page.evaluate(() => {
            const header = document.querySelector('header');
            const scroll = document.querySelector('.wolf-scroll');
            const content = scroll.firstElementChild;
            content.style.minHeight = '200vh';
            scroll.scrollTop = 160;
            const box = header.getBoundingClientRect();
            const close = document.querySelector('.wolf-caption button:last-child').getBoundingClientRect();
            const result = [box.top, box.bottom - scroll.getBoundingClientRect().top,
              window.innerWidth - close.right, scroll.scrollTop, window.scrollY,
              document.documentElement.scrollHeight - innerHeight];
            scroll.scrollTop = 0;
            content.style.minHeight = '';
            return result;
          });
          assert.deepEqual(geometry,[0,0,0,160,0,0],scenario+' '+width+' '+geometry);
          const info = await page.evaluate(() => {
            const header = document.querySelector('header');
            const controls = header.querySelector('.wolf-caption').getBoundingClientRect();
            const overlap = [...header.querySelectorAll('button, label')].some(b=>{
              const r = b.getBoundingClientRect();
              return !b.closest('.wolf-caption') && r.right > controls.left && r.top < controls.bottom;
            });
            return [getComputedStyle(header).appRegion, getComputedStyle(header.querySelector('button')).appRegion,
              overlap, header.scrollWidth > header.clientWidth, Math.round(controls.right - header.getBoundingClientRect().right)];
          });
          assert.deepEqual(info,['drag','no-drag',false,false,0],scenario+' width '+width+' '+JSON.stringify(info));
        }
        for (const button of ['Minimize','Restore','Close'])
          await caption.getByRole('button',{name:button}).click({timeout:2000});
        assert.deepEqual(await page.evaluate(()=>window.actions.slice(-3)),['minimize','toggle','close']);
        await page.setViewportSize({width:1360,height:820});
        const picker = page.locator('.wolf-theme select').first();
        await picker.waitFor({state:'attached'});
        assert.deepEqual(await picker.locator('option').allTextContents(), ['Classic','GitHub','Office']);
        for (const theme of ['microsoft','github','amber']) {
          await picker.selectOption(theme,{timeout:2500});
          await page.waitForTimeout(360);
          assert.equal(await picker.locator('..').locator('span').first().textContent(),
            {amber:'Classic',github:'GitHub',microsoft:'Office'}[theme]);
          const info = await page.evaluate(() => ({
            theme: document.documentElement.dataset.theme,
            background: getComputedStyle(document.body).backgroundColor,
            overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
            end:document.querySelector('.wolf-theme').getBoundingClientRect().right
          }));
          assert.equal(info.theme,theme);
          if (theme === 'github') {
            const surfaces = await page.evaluate(() => ['page','panel','input'].map(key =>
              getComputedStyle(document.documentElement).getPropertyValue('--wf-'+key).trim()));
            assert.deepEqual(surfaces, Array(3).fill('#010409'));
          }
          assert.equal(info.overflow,false);
          assert.ok(info.end <= page.viewportSize().width);
          assert.equal(info.background, {microsoft:'rgb(245, 245, 245)',github:'rgb(1, 4, 9)',amber:'rgb(18, 13, 10)'}[theme]);
          if (process.env.WOLF_SCREENSHOTS)
            await page.screenshot({path:path.join(process.env.WOLF_SCREENSHOTS, scenario+'-'+theme+'.png')});
        }
        const scroll = page.locator('.wolf-scroll');
        await scroll.evaluate(el => {
          el.firstElementChild.style.minHeight = '200vh';
          el.scrollTop = 168;
        });
        const tabs = page.locator('header nav button');
        await tabs.nth(1).click({timeout:2000});
        await page.waitForFunction(()=>document.querySelector('.wolf-scroll').scrollTop === 0,null,{timeout:2000});
        await tabs.first().click({timeout:2000});
        await page.waitForFunction(()=>document.querySelector('.wolf-scroll').scrollTop === 168,null,{timeout:2000});
        await page.setViewportSize({width:1000,height:680});
        await picker.selectOption("microsoft");
        await page.reload();
        await picker.waitFor({state:"attached"});
        assert.equal(await picker.inputValue(), "microsoft");
        const box = await picker.boundingBox();
        assert.ok(box && box.x > 0 && box.x + box.width <= 1000);
      }

      if (scenario === 'malformed' || scenario === 'boundary')
        assert.equal(await page.locator('.wolf-caption').count(),0);
      assert.deepEqual(errors,[]);
      await page.close();
      console.log('PASS',scenario);
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1});
