import asyncio
import json
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
import pandas as pd

from config import COMMODITIES, MT5_TIMEFRAME, LOOKBACK_BARS, DEFAULT_LOT_SIZE
from hlt_indicator import MultiAssetHLT
from mt5_executor import MT5CommodityConnector

app = FastAPI(title="Aegis 15 Commodity HLT & ML Engine", version="4.1.0")

hlt_engine = MultiAssetHLT(lookback=LOOKBACK_BARS)
mt5_conn = MT5CommodityConnector(max_concurrent_trades=15)

live_market_state = {symbol: {"status": "WAITING", "structure": "N/A", "price": 0.0, "swing_high": 0.0, "swing_low": 0.0} for symbol in COMMODITIES}
bot_settings = {"auto_execution": False, "interval_seconds": 10, "active_trades_count": 0, "max_trades_limit": 15}

async def scan_all_commodities():
    mt5_conn.initialize()
    while True:
        # Update active open position count from MT5
        bot_settings["active_trades_count"] = mt5_conn.get_open_positions_count()

        for symbol in COMMODITIES:
            df = mt5_conn.fetch_rates(symbol, timeframe=MT5_TIMEFRAME, count=50)
            if df is not None and not df.empty:
                result = hlt_engine.analyze_symbol(df)
                current_price = df['close'].iloc[-1]
                
                live_market_state[symbol] = {
                    "status": result["status"],
                    "structure": result["structure"],
                    "price": round(current_price, 4),
                    "swing_high": round(result["swing_high"], 4),
                    "swing_low": round(result["swing_low"], 4)
                }

                if bot_settings["auto_execution"]:
                    if result["status"] == "BULLISH_HLT":
                        mt5_conn.execute_market_order(symbol, "BUY", DEFAULT_LOT_SIZE)
                    elif result["status"] == "BEARISH_HLT":
                        mt5_conn.execute_market_order(symbol, "SELL", DEFAULT_LOT_SIZE)

        await asyncio.sleep(bot_settings["interval_seconds"])

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(scan_all_commodities())

@app.get("/api/state")
async def get_state():
    return {"bot_settings": bot_settings, "market_data": live_market_state}

@app.post("/api/toggle-auto")
async def toggle_auto():
    bot_settings["auto_execution"] = not bot_settings["auto_execution"]
    return {"status": "SUCCESS", "auto_execution": bot_settings["auto_execution"]}

@app.get("/", response_class=HTMLResponse)
async def dashboard_interface():
    return """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Aegis - 15 Commodity HLT & ML Engine</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background-color: #0d0d0d; color: #e3e3e3; padding: 20px; }
        
        .header { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #1e1e1e; padding-bottom: 15px; margin-bottom: 20px; }
        .header h1 { font-size: 20px; color: #38bdf8; font-weight: 600; }
        
        .stats-bar { display: flex; gap: 20px; align-items: center; background: #161616; padding: 10px 18px; border-radius: 10px; border: 1px solid #262626; margin-bottom: 20px; }
        .stat-item { font-size: 13px; color: #a3a3a3; }
        .stat-val { color: #ffffff; font-weight: bold; font-family: monospace; }

        .btn-toggle { background: #1e293b; color: #38bdf8; border: 1px solid #0284c7; padding: 8px 18px; border-radius: 20px; cursor: pointer; font-weight: 500; }
        .btn-toggle.active { background: #0284c7; color: white; }

        .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 16px; }
        .card { background-color: #161616; border: 1px solid #262626; border-radius: 12px; padding: 16px; display: flex; flex-direction: column; gap: 10px; }
        .card-header { display: flex; justify-content: space-between; font-weight: bold; font-size: 16px; color: #ffffff; }
        
        .badge { padding: 4px 10px; border-radius: 12px; font-size: 11px; font-weight: 600; }
        .badge-BULLISH_HLT { background-color: #064e3b; color: #34d399; border: 1px solid #059669; }
        .badge-BEARISH_HLT { background-color: #7f1d1d; color: #f87171; border: 1px solid #dc2626; }
        .badge-NEUTRAL { background-color: #1f2937; color: #9ca3af; border: 1px solid #374151; }

        .metric-row { display: flex; justify-content: space-between; font-size: 13px; color: #a3a3a3; }
        .metric-val { color: #ffffff; font-family: monospace; }
    </style>
</head>
<body>

<div class="header">
    <h1>Aegis Engine — HLT Structure & ML Loss Analyzer</h1>
    <button id="toggleBtn" class="btn-toggle" onclick="toggleAuto()">Enable Auto Trading</button>
</div>

<div class="stats-bar">
    <div class="stat-item">Auto Execution: <span id="auto-status" class="stat-val">OFF</span></div>
    <div class="stat-item">Active Open Trades: <span id="trades-count" class="stat-val">0 / 15</span></div>
    <div class="stat-item">ML Guardrail: <span class="stat-val" style="color: #34d399;">ACTIVE</span></div>
</div>

<div class="grid" id="commodityGrid"></div>

<script>
    async function updateDashboard() {
        try {
            const res = await fetch('/api/state');
            const data = await res.json();
            
            const btn = document.getElementById('toggleBtn');
            const statusTxt = document.getElementById('auto-status');
            const tradesTxt = document.getElementById('trades-count');
            
            tradesTxt.innerText = `${data.bot_settings.active_trades_count} / ${data.bot_settings.max_trades_limit}`;

            if (data.bot_settings.auto_execution) {
                btn.classList.add('active');
                btn.innerText = 'Disable Auto Trading';
                statusTxt.innerText = 'ACTIVE';
                statusTxt.style.color = '#34d399';
            } else {
                btn.classList.remove('active');
                btn.innerText = 'Enable Auto Trading';
                statusTxt.innerText = 'OFF';
                statusTxt.style.color = '#a3a3a3';
            }

            const grid = document.getElementById('commodityGrid');
            grid.innerHTML = '';

            for (const [symbol, info] of Object.entries(data.market_data)) {
                const card = document.createElement('div');
                card.className = 'card';
                card.innerHTML = `
                    <div class="card-header">
                        <span>${symbol}</span>
                        <span class="badge badge-${info.status}">${info.status}</span>
                    </div>
                    <div class="metric-row"><span>Market Price:</span><span class="metric-val">${info.price}</span></div>
                    <div class="metric-row"><span>Structure:</span><span class="metric-val">${info.structure}</span></div>
                    <div class="metric-row"><span>Swing High:</span><span class="metric-val">${info.swing_high}</span></div>
                    <div class="metric-row"><span>Swing Low:</span><span class="metric-val">${info.swing_low}</span></div>
                `;
                grid.appendChild(card);
            }
        } catch(e) {
            console.error(e);
        }
    }

    async function toggleAuto() {
        await fetch('/api/toggle-auto', { method: 'POST' });
        updateDashboard();
    }

    setInterval(updateDashboard, 2000);
    updateDashboard();
</script>
</body>
</html>"""
