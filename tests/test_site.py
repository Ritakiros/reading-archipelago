"""閱讀群島：讀者功能測試。
用法：python3 tests/test_site.py [網址]   （不給網址就在本機開 http.server 測 index.html）
需要：pip install playwright && playwright install chromium
時間固定在活動表當月第二個星期六 10:00（臺北時間），活動與開館狀態才有固定答案；月份從網頁的 ACT_YM 讀出，每月換活動表也不用改測試。
"""
import asyncio, os, sys, json, subprocess, time, urllib.parse
from playwright.async_api import async_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get('SHOTS')  # 截圖資料夾（選用）
CAT = 'https://book.tpml.edu.tw'
NOW = None  # 由 pick_now() 依網頁的 ACT_YM 決定
FAILS = []

def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond: FAILS.append(msg)

def launch_args():
    exe = '/usr/bin/google-chrome' if os.path.exists('/usr/bin/google-chrome') else None
    return dict(executable_path=exe, args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])

async def open_index(pg):
    await pg.evaluate("()=>{const ix=document.getElementById('index');ix.hidden=false;ix.classList.remove('min')}")

async def pick_now(p, url):
    import datetime
    b = await p.chromium.launch(**launch_args())
    pg = await b.new_page()
    await pg.goto(url, wait_until='domcontentloaded', timeout=60000)
    y, m = await pg.evaluate("()=>ACT_YM")
    await b.close()
    d = datetime.date(y, m, 8)
    while d.weekday() != 5: d += datetime.timedelta(days=1)  # 8–14 日之間的星期六，避開每月第一個星期四
    return d.isoformat() + 'T10:00:00+08:00'

async def run(p, url, name, vp, mobile):
    print(f'[{name}] {vp["width"]}x{vp["height"]}')
    b = await p.chromium.launch(**launch_args())
    c = await b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile, device_scale_factor=2 if mobile else 1,
                            locale='zh-TW', timezone_id='Asia/Taipei', color_scheme='light')
    await c.add_init_script("localStorage.setItem('ra-tour3','1')")
    pg = await c.new_page(); errs = []
    # 外部字型或 CDN 在測試環境連不到時會有 net:: 錯誤，那不是網頁本身的問題
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.clock.install(time=NOW)
    await pg.goto(url, wait_until='networkidle', timeout=60000)
    await pg.clock.run_for(1500)
    await open_index(pg)

    # 1. 查一本書：直接連到北市圖館藏查詢系統
    await pg.fill('#bookQ', '小王子')
    h = await pg.get_attribute('#bookGo', 'href')
    check(h == CAT + '/search?searchField=FullText&searchInput=' + urllib.parse.quote('小王子'), '書名走全文搜尋：' + h)
    check(await pg.get_attribute('#bookGo', 'target') == '_blank' and 'noopener' in (await pg.get_attribute('#bookGo', 'rel')), '查詢連結開新分頁並帶 noopener')
    await pg.fill('#bookQ', '978-986-175-526-7')
    h = await pg.get_attribute('#bookGo', 'href')
    check(h == CAT + '/search?searchField=ISBN&searchInput=9789861755267', 'ISBN 去掉連字號走 ISBN 搜尋：' + h)

    # 2. 隨機推薦書單：5 本、每本連到館藏系統、分類可篩選
    await pg.click('#bookRec')
    bl = await pg.evaluate("()=>[...document.querySelectorAll('#modal .bk')].map(x=>({t:x.querySelector('b').textContent,h:x.querySelector('a').href,g:x.querySelector('.bg').textContent}))")
    if SHOTS: await pg.screenshot(path=f'{SHOTS}/{name}-books.png')
    check(len(bl) == 5, f'書單一次 5 本（{len(bl)}）')
    check(all(x['h'].startswith(CAT + '/bookDetail/') for x in bl), '每本都連到北市圖書目頁')
    await pg.click('#modal [data-bg="樂齡"]')
    g = await pg.evaluate("()=>[...document.querySelectorAll('#modal .bk .bg')].map(x=>x.textContent)")
    check(g and all(x == '樂齡' for x in g), '樂齡篩選只出現樂齡書：' + json.dumps(g, ensure_ascii=False))
    await pg.click('#mx')

    # 3. 分館卡片：活動、行事曆、兒童遊戲與樂齡標示
    lec = await pg.evaluate("""()=>{const t=nowT();const a=ACTS.find(a=>a.kind==='講座'&&a.time&&a.days.some(d=>d.d>=t.ymd));if(!a)return null;
        const d=a.days.find(d=>d.d>=t.ymd);const [h,mi]=a.time.split('-')[0].split(':').map(Number);
        const u=new Date(Date.UTC(+d.d.slice(0,4),+d.d.slice(5,7)-1,+d.d.slice(8),h-8,mi)).toISOString().replace(/[-:]/g,'').replace(/\\.\\d{3}/,'');
        S.actOpen.add(a.n);const [i,bi]=NAMEIDX[a.n];select(i,bi);return {n:a.n,title:a.title,utc:u}}""")
    check(lec is not None, '活動表裡有接下來的講座')
    if lec:
        d = await pg.evaluate("""()=>{const el=document.getElementById('detail');return {text:el.innerText,
            cal:[...el.querySelectorAll('.cal a')].map(a=>a.href)}}""")
        if SHOTS: await pg.screenshot(path=f'{SHOTS}/{name}-講座.png')
        check(lec['title'] in d['text'], f"{lec['n']}卡片列出講座「{lec['title']}」")
        check(any(h.startswith('https://calendar.google.com/calendar/render?action=TEMPLATE') and lec['utc'] in h for h in d['cal']), '講座有 Google 日曆連結，時間換算正確：' + lec['utc'])
        check(any(h.startswith('https://outlook.live.com/') for h in d['cal']), '講座有 Outlook 連結')
    await pg.evaluate("()=>select(0,0)")
    d = await pg.evaluate("()=>({text:document.getElementById('detail').innerText})")
    check('樂齡中心' in d['text'] and '可量血壓' in d['text'], '總館標示樂齡中心可量血壓')
    i, bi = await pg.evaluate("()=>NAMEIDX['柳鄉兒童圖書館']")
    await pg.evaluate(f"()=>select({i},{bi})")
    t = await pg.evaluate("()=>document.getElementById('detail').innerText")
    check('兒童遊戲' in t and '玩具圖書館' in t, '柳鄉標示兒童遊戲區')

    # 4. 常去館：存進瀏覽器、清單上方顯示今天時間
    await pg.click('#detail [data-fav="柳鄉兒童圖書館"]')
    fav = await pg.evaluate("()=>JSON.parse(localStorage.getItem('ra-me-v1')).fav")
    check(fav == ['柳鄉兒童圖書館'], '常去館存進 localStorage')
    m = await pg.evaluate("()=>document.getElementById('mine').innerText")
    check('柳鄉兒童圖書館' in m and '09:00–17:00' in m, '清單上方顯示常去館今日時間：' + m.replace('\n', ' ')[:80])

    # 5. 集章：蓋章、拿到徽章、護照顯示
    await pg.click('#detail [data-stamp="柳鄉兒童圖書館"]')
    st = await pg.evaluate("()=>Object.keys(JSON.parse(localStorage.getItem('ra-me-v1')).stamps)")
    check(st == ['柳鄉兒童圖書館'], '蓋章存進 localStorage')
    await pg.evaluate("()=>closeDetail()")
    await pg.click('#bPass')
    pt = await pg.evaluate("()=>document.getElementById('modal').innerText")
    check('初次登島' in pt and '1/' in pt, '護照顯示第一枚徽章')
    await pg.click('#mx')

    # 6. 離我最近：古亭站，依距離排序，只看開放
    await pg.click('#bNear')
    await pg.fill('#nMrt', '古亭')
    await pg.dispatch_event('#nMrt', 'change')
    near = await pg.evaluate("()=>[...document.querySelectorAll('#modal .nrow')].map(r=>({n:r.querySelector('b').textContent,s:r.querySelector('.st').className}))")
    if SHOTS: await pg.screenshot(path=f'{SHOTS}/{name}-near.png')
    check(len(near) == 5, f'列出最近 5 間（{len(near)}）')
    check(near and near[0]['n'] in ['王貫英先生紀念圖書館', '古亭智慧圖書館', '龍安民眾閱覽室'], '古亭站最近的是附近的館：' + (near[0]['n'] if near else '無'))
    check(all(('open' in x['s']) or ('soon' in x['s']) for x in near), '只看現在開放時都是開放中')
    await pg.select_option('#nKind', 'kids')
    kn = await pg.evaluate("()=>[...document.querySelectorAll('#modal .nrow b')].map(b=>b.textContent)")
    check(kn and all(n in ['柳鄉兒童圖書館', '親子美育數位圖書館', '大同分館', '廣慈分館'] for n in kn), '兒童遊戲區篩選：' + json.dumps(kn, ensure_ascii=False))
    await pg.click('#mx')

    # 7. 活動分頁：依日期列出
    await pg.click('#tab-act')
    rows = await pg.evaluate("()=>document.querySelectorAll('#list .arow').length")
    check(rows > 20, f'活動分頁有近期活動（{rows} 場）')

    cr = await pg.evaluate("()=>document.querySelector('.brand .credit').textContent")
    check(cr == 'Design by YUNG JU KAO', '左上角註明設計者')
    check(errs == [], '主控台沒有錯誤：' + json.dumps(errs, ensure_ascii=False))
    await b.close()

async def main():
    url = sys.argv[1] if len(sys.argv) > 1 else None
    srv = None
    if not url:
        srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8799'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1); url = 'http://localhost:8799/'
    try:
        async with async_playwright() as p:
            global NOW
            NOW = await pick_now(p, url)
            print('測試時間', NOW)
            await run(p, url, 'desktop', {'width': 1440, 'height': 900}, False)
            await run(p, url, 'mobile', {'width': 390, 'height': 844}, True)
    finally:
        if srv: srv.terminate()
    print('\n' + ('全部通過' if not FAILS else f'{len(FAILS)} 項失敗'))
    sys.exit(1 if FAILS else 0)

asyncio.run(main())
