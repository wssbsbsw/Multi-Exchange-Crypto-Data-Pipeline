import asyncio
from playwright.async_api import async_playwright
from scrapers.webscrapingUtil import gate_top_perp, current_time
import os

async def main():
    # Defensive check: the code will use the folders you just created
    os.makedirs('data/raw', exist_ok=True)
    
    async with async_playwright() as p:
        # We'll use Chromium as it's the most stable for Mac
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        
        print("--- Fetching Gate.io Perpetual Market Data ---")
        try:
            df = await gate_top_perp(page)
            
            # Generate a unique filename using your teammate's time utility
            _, _, curr_datetime, _ = current_time()
            file_path = f"data/raw/gate_perp_{curr_datetime}.csv"
            
            # Save the 'Bronze' level raw data
            df.to_csv(file_path, index=False)
            print(f"Success! Captured {len(df)} pairs in {file_path}")
            
        except Exception as e:
            print(f"Scraper encountered an error: {e}")
        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(main())