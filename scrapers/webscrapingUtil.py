import datetime as dt
import pandas as pd
import asyncio
        

def current_time():
    now = dt.datetime.now(dt.timezone.utc)
    curr_date = now.strftime('%Y%m%d')
    curr_datetime = now.strftime('%Y%m%d-%H%M')
    curr_datehour = now.strftime('%Y%m%d-%H')
    return now, curr_date, curr_datetime, curr_datehour

'''
To use function below in .py, do this:

async def main():
    async with async_playwright() as p:
        #position window off-screen so it does not appear during running
        browser = await p.chromium.launch(channel="msedge", args=["--window-position=-10000,-10000"])
        context = await browser.new_context()
        page = await context.new_page()
        df = await gate_top_perp(page)
        await browser.close()

asyncio.run(main())


To use the function below in .ipynb, do this:

async with async_playwright() as p:
    browser = await p.chromium.launch(channel="msedge", args=["--window-position=-10000,-10000"])
    context = await browser.new_context()
    page = await context.new_page()
    df = await gate_top_perp(page)
    await browser.close()
'''

async def gate_top_perp(page):
    '''
    Retrieves the top ranked perpetual futures pairs from Gate.io
    Open the futures page, expand the market list, and scrape instruments info
    Return RAW dataframe of scraped information
    '''
    now, _, _, _ = current_time()

    #navigate to BTC perp page and wait for the page to appear
    await page.goto("https://www.gate.io/futures/USDT/BTC_USDT", wait_until="domcontentloaded",timeout=30000)
    await asyncio.sleep(2)

    #attempt to close any pop-up that may appear
    try:
        await page.wait_for_selector('button.mantine-Modal-close', timeout=5000)
        await page.click('button.mantine-Modal-close')
        print('Closed popup', flush=True)
        await asyncio.sleep(1)
    except:
        print('Failed to close popup', flush=True)
        await asyncio.sleep(1)

    #hover over the symbol to load the selector
    try:
        leftmost_icon_selector = "span.coin-title" 
        await page.wait_for_selector(leftmost_icon_selector, timeout=10000)
        await page.hover(leftmost_icon_selector)
    except:
        leftmost_icon_selector = "h1.coin-title" 
        await page.wait_for_selector(leftmost_icon_selector, timeout=10000)
        await page.hover(leftmost_icon_selector)
    await asyncio.sleep(2)
    modal_selector = "div.market-list-modal-content"
    await page.wait_for_selector(modal_selector, timeout=10000)
    
    #check if search_selector exists
    search_selector = "div.market-list-modal-content div[class*='SearchInput']"
    await page.wait_for_selector(search_selector, timeout=10000)
    await page.click(search_selector, force=True)

    #explicitly select futures tab
    try:
        futures_path = "//button[@role='tab']//span[normalize-space()='Futures']"
        await page.wait_for_selector(futures_path, state="visible", timeout=5000)
        await page.click(futures_path)
    except:
        print('Futures button not found', flush=True)
    await asyncio.sleep(2)

    #scrape rows
    data = []
    rows = await page.query_selector_all("div.market-list-modal-content div div div div > div")
    for row in rows:
        anchor = await row.query_selector("a")
        if anchor:
            divs = await anchor.query_selector_all("div")
            texts = [await d.inner_text() for d in divs]
            data.append(texts)
            
    #add timestamp information
    df = pd.DataFrame(data)
    df['Timestamp'] = now
    return df


async def gate_top_spot():
    now, _, _, _ = current_time()

    #navigate to BTC spot page and wait for the page to appear
    await page.goto("https://www.gate.io/trade/BTC_USDT", wait_until="domcontentloaded",timeout=30000)
    await asyncio.sleep(2)

    #hover over the symbol to load the selector
    leftmost_icon_selector = "h1.coin-title" 
    await page.wait_for_selector(leftmost_icon_selector, timeout=10000)
    await page.hover(leftmost_icon_selector)
    await asyncio.sleep(2)
    modal_selector = "div.market-list-modal-content"
    await page.wait_for_selector(modal_selector, timeout=10000)
    
    #check if search_selector exists
    search_selector = "div.market-list-modal-content div[class*='SearchInput']"
    await page.wait_for_selector(search_selector, timeout=10000)
    await page.click(search_selector, force=True)

    #explicitly select spot tab
    try:
        spot_path = "//button[@role='tab']//span[normalize-space()='Spot']"
        await page.wait_for_selector(spot_path, state="visible", timeout=5000)
        await page.click(spot_path)
    except:
        print('Spot button not found', flush=True)
    await asyncio.sleep(2)

    data = []
    rows = await page.query_selector_all("div.market-list-modal-content div div div div > div")
    for row in rows:
        anchor = await row.query_selector("a")
        if anchor:
            divs = await anchor.query_selector_all("div")
            texts = [await d.inner_text() for d in divs]
            data.append(texts)

    #add timestamp information
    df = pd.DataFrame(data)
    df['Timestamp'] = now
    return df