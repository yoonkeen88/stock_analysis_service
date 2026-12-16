import yfinance as yf
import pandas as pd

def test_download():
    symbol = "AAPL"
    print(f"Testing yf.download for {symbol}...")
    
    try:
        hist = yf.download(symbol, period="1mo", interval="1d", progress=False)
        print("Download successful")
        print(f"Shape: {hist.shape}")
        print(f"Columns: {hist.columns}")
        
        if isinstance(hist.columns, pd.MultiIndex):
            print("MultiIndex detected")
            if len(hist.columns.levels[1]) == 1:
                # 단일 심볼인 경우
                symbol_name = hist.columns.levels[1][0]
                hist = hist.xs(symbol_name, axis=1, level=1, drop_level=True)
                print(f"Extracted single symbol: {symbol_name}")
            else:
                # 여러 심볼인 경우 첫 번째 레벨만 사용
                hist.columns = hist.columns.get_level_values(0)
                print(f"Using first level columns")
        
        print(f"Processed Columns: {hist.columns}")
        
        # Check required columns
        required = ['Close']
        for col in required:
            if col in hist.columns:
                print(f"Column '{col}' found")
            else:
                print(f"Column '{col}' NOT found")
                
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_download()
