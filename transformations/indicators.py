import pandas as pd

def calculate_moving_averages(df, window=7):
    """
    Calculates the moving average for the 'close' price.
    """
    # Ensure the data is sorted by time before calculating
    df = df.sort_values(['symbol', 'open_time'])
    
    # Calculate the Moving Average
    # 'rolling' creates a window of 7 days, and 'mean' averages them
    df[f'ma_{window}'] = df.groupby('symbol')['close'].transform(
        lambda x: x.rolling(window=window).mean()
    )
    
    return df