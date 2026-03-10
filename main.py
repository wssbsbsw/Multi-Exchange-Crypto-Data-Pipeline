import pandas as pd
import subprocess
from ingestion.binance_api import fetch_binance_klines
from transformations.indicators import calculate_moving_averages

# Note: We are commenting out cloudUtil until your permissions are fixed
# from ingestion.cloudUtil import save_csv 

def run_pipeline():
    # --- STEP 1: BINANCE INGESTION (Existing) ---
    print("--- Starting Binance Ingestion ---")
    # Using your existing fetch logic
    raw_df = fetch_binance_klines(["BTCUSDT"], "2026-02-20", "2026-03-05")
    
    # Save locally to 'data/raw' instead of Cloud
    binance_path = "data/raw/binance_btc_raw.csv"
    raw_df.to_csv(binance_path, index=False)
    print(f"Saved Binance raw data to {binance_path}")

    # --- STEP 2: GATE.IO SCRAPING (New) ---
    print("--- Starting Gate.io Scraping ---")
    # We call the script you just verified
    subprocess.run(["python", "run_scrapers.py"], check=True)
    
    # --- STEP 3: TRANSFORMATION (Existing) ---
    print("--- Calculating Indicators ---")
    processed_df = calculate_moving_averages(raw_df, window=7)
    
    # Save processed result to 'data/processed'
    processed_path = "data/processed/btc_with_indicators.csv"
    processed_df.to_csv(processed_path, index=False)
    print(f"✅Saved indicators to {processed_path}")
    
    print("Local Pipeline Complete! Check your 'data' folders.")

if __name__ == "__main__":
    run_pipeline()