from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import yfinance as yf
import logging
from datetime import datetime

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("chanakya-pulse")

app = FastAPI(title="Chanakya Pulse API", version="1.0.0")

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    return {"message": "Welcome to Chanakya Pulse API", "status": "active"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

@app.get("/stock/{symbol}")
async def get_stock_data(symbol: str):
    try:
        stock = yf.Ticker(symbol)

        # Try fast_info first (preferred for performance)
        fast_info = stock.fast_info
        name = None
        price = None

        if fast_info:
            price = fast_info.get("last_price")

        # If name not in fast_info, fallback to full info
        try:
            info = stock.get_info()
            name = info.get("longName", "")
            if not price:
                price = info.get("currentPrice")
        except Exception as e:
            logger.warning(f"Fallback info fetch failed for {symbol}: {e}")

        return {
            "symbol": symbol.upper(),
            "name": name or "",
            "price": price,
        }

    except Exception as e:
        logger.error(f"Error fetching stock data for {symbol}: {e}")
        raise HTTPException(status_code=400, detail=f"Error fetching data for {symbol}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
