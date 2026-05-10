# 📈 Binance Futures Testnet Trading Bot

A **production-quality** Python CLI application for placing orders on the [Binance Futures Testnet](https://testnet.binancefuture.com) (USDT-M perpetuals). Built with clean architecture, structured logging, strong validation, and robust error handling — ready for internship submission and GitHub hosting.

---

## 📁 Project Structure

```
trading_bot/
│
├── bot/
│   ├── __init__.py          # Package exports
│   ├── client.py            # Binance API client layer (auth, retry, error mapping)
│   ├── orders.py            # Order logic layer (dispatch, parse, print)
│   ├── validators.py        # Input validation layer + ValidatedOrder dataclass
│   ├── logging_config.py    # Centralised logging (file + coloured console)
│   └── exceptions.py        # Custom exception hierarchy
│
├── logs/
│   └── trading_bot.log      # Rotating log file (auto-created)
│
├── cli.py                   # CLI entry-point (argparse + orchestration)
├── .env.example             # Environment variable template
├── .gitignore
├── requirements.txt
└── README.md
```

---

## ⚙️ Setup Instructions

### 1. Prerequisites

- Python **3.11** or later
- `pip` package manager
- A Binance Futures **Testnet** account

### 2. Get Testnet API Keys

1. Visit [https://testnet.binancefuture.com](https://testnet.binancefuture.com).
2. Log in (GitHub OAuth is supported — no KYC required).
3. Navigate to **Account → API Management**.
4. Generate a new API key and note the **API Key** and **Secret Key**.

### 3. Clone / Download the Project

```bash
git clone https://github.com/your-username/trading_bot.git
cd trading_bot
```

### 4. Create a Virtual Environment (Recommended)

```bash
python -m venv .venv
source .venv/bin/activate        # Linux / macOS
.venv\Scripts\activate           # Windows PowerShell
```

### 5. Install Dependencies

```bash
pip install -r requirements.txt
```

### 6. Configure Environment Variables

```bash
cp .env.example .env
```

Open `.env` and fill in your testnet credentials:

```dotenv
BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_api_secret_here
```

> ⚠️ **Never commit your `.env` file.** It is listed in `.gitignore`.

---

## 🚀 How to Run

### General Syntax

```
python cli.py --symbol <SYMBOL> --side <BUY|SELL> --type <TYPE> --quantity <QTY> [options]
```

### Help

```bash
python cli.py --help
```

---

## 📋 CLI Arguments

| Argument | Required | Description |
|---|---|---|
| `--symbol` | ✅ | Trading pair, e.g. `BTCUSDT`, `ETHUSDT` |
| `--side` | ✅ | `BUY` or `SELL` |
| `--type` | ✅ | `MARKET`, `LIMIT`, or `STOP_MARKET` |
| `--quantity` | ✅ | Base-asset quantity (e.g. `0.001` for BTC) |
| `--price` | ⚠️ LIMIT only | Limit price in USDT |
| `--stop_price` | ⚠️ STOP_MARKET only | Trigger price in USDT |
| `--log-level` | ❌ | Console verbosity: `DEBUG`, `INFO`, `WARNING`, `ERROR` (default: `INFO`) |
| `--no-ping` | ❌ | Skip the connectivity ping before placing the order |

---

## 💡 Example Commands

### ✅ MARKET BUY Order

```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

**Sample output:**
```
╔══════════════════════════════════════════════════════╗
║     Binance Futures Testnet — Trading Bot v1.0      ║
╚══════════════════════════════════════════════════════╝

───────────────────────────────────────────────────────
  📤  REQUEST SUMMARY
───────────────────────────────────────────────────────
  Symbol              : BTCUSDT
  Side                : BUY
  Order Type          : MARKET
  Quantity            : 0.001
───────────────────────────────────────────────────────

───────────────────────────────────────────────────────
  ✅  ORDER PLACED SUCCESSFULLY
───────────────────────────────────────────────────────
  Order ID            : 3851290471
  Symbol              : BTCUSDT
  Side                : BUY
  Type                : MARKET
  Status              : FILLED
  Executed Qty        : 0.001
  Avg Price           : 57842.3
───────────────────────────────────────────────────────
```

---

### ✅ LIMIT SELL Order

```bash
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 95000
```

**Sample output:**
```
───────────────────────────────────────────────────────
  ✅  ORDER PLACED SUCCESSFULLY
───────────────────────────────────────────────────────
  Order ID            : 3851291002
  Symbol              : BTCUSDT
  Side                : SELL
  Type                : LIMIT
  Status              : NEW
  Executed Qty        : 0.0
  Avg Price           : N/A (order not yet filled)
───────────────────────────────────────────────────────
```

> LIMIT orders at far-off prices will show status `NEW` — the order is open on the book.

---

### ✅ STOP_MARKET Order (Bonus Feature)

```bash
python cli.py --symbol ETHUSDT --side SELL --type STOP_MARKET --quantity 0.01 --stop_price 2800
```

---

### ✅ Debug Logging

```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --log-level DEBUG
```

---

### ❌ Validation Error Example

```bash
python cli.py --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.001
# Missing --price → ValidationError
```

Output:
```
❌  Validation Error: Price is required for LIMIT orders. Provide --price <value>.
```

---

## 📝 Logging

Logs are written to **two destinations simultaneously**:

| Destination | Level | Format |
|---|---|---|
| `logs/trading_bot.log` | DEBUG and above | Plain text, rotating (5 MB × 3 files) |
| Console (stdout) | INFO and above | Colour-coded by level |

**Log format:**
```
2025-07-14 10:22:01 | INFO     | bot.client                    | Ping successful — exchange is reachable.
```

Log files rotate automatically when they reach 5 MB; up to 3 backups are retained.

---

## 🏗️ Architecture Overview

```
CLI (cli.py)
  │
  ├─► OrderValidator  (bot/validators.py)    ← validates all inputs
  │         │
  │         └─► ValidatedOrder dataclass
  │
  ├─► BinanceClient   (bot/client.py)        ← auth, retry, error mapping
  │
  └─► OrderManager    (bot/orders.py)        ← dispatches order, parses response
            │
            └─► OrderResult dataclass        ← structured result
```

**Key design decisions:**
- **No circular imports** — each layer only imports from layers below it.
- **Exceptions** are domain-specific (`ValidationError`, `AuthenticationError`, `OrderError`, …) so the CLI can give targeted messages.
- **Retry logic** in the client layer is transparent to the order layer.
- **`ValidatedOrder` and `OrderResult` are dataclasses** — immutable-by-convention, easy to test and log.

---

## 🔧 Troubleshooting

| Symptom | Likely Cause | Fix |
|---|---|---|
| `BINANCE_API_KEY is not set` | `.env` file missing or not loaded | Copy `.env.example` → `.env` and add your keys |
| `Authentication failed [-1022]` | Wrong secret or clock skew | Re-generate keys; sync system clock (`ntpdate`) |
| `Network error during ping` | No internet / testnet down | Check connectivity; visit https://testnet.binancefuture.com |
| `Order rejected [-4003]` | Quantity below symbol minimum | Increase `--quantity` (BTC min is typically 0.001) |
| `Order rejected [-1111]` | Too many decimal places in quantity | Round `--quantity` to the symbol's step size |
| `ModuleNotFoundError` | Dependencies not installed | Run `pip install -r requirements.txt` |
| `LIMIT order shows status NEW` | Price far from market | Normal — the order is open on the book |

---

## 🔒 Security Best Practices

1. **Store secrets in `.env`**, never hardcode them in source files.
2. **Add `.env` to `.gitignore`** (already done) — double-check before every push.
3. **Use Testnet keys only** for development; keep Mainnet keys in a separate, restricted scope.
4. **Restrict API key permissions** on Binance — enable only "Futures Trading", disable withdrawals.
5. **Rotate keys regularly** and immediately if suspected of exposure.
6. **Do not log raw API keys** — the client layer only logs the key prefix in DEBUG mode.
7. Use a **secrets manager** (AWS Secrets Manager, HashiCorp Vault) in production instead of `.env` files.
8. **Validate all inputs** before they reach the network layer (already enforced by `OrderValidator`).
9. Run the application in a **read-only filesystem** (e.g. Docker) with only the `logs/` directory writable.

---

## 🚀 Recommended Improvements

### Short-term
- [ ] **Symbol info validation** — fetch `futures_exchange_info` once on startup and validate symbol, quantity step, price tick against live exchange constraints.
- [ ] **`--dry-run` flag** — log what would be sent without actually placing the order.
- [ ] **Output to JSON** — add `--output json` for machine-readable results.
- [ ] **Unit tests** — `pytest` with mocked Binance responses for validators and order logic.

### Medium-term
- [ ] **Position management** — query open positions, cancel orders, close positions.
- [ ] **WebSocket price feed** — stream real-time prices to trigger orders.
- [ ] **Configuration file** (`config.yaml`) for default symbol, leverage, and risk parameters.
- [ ] **Leverage control** — `futures_change_leverage` before placing orders.
- [ ] **Margin type** — switch between ISOLATED and CROSS margin.

### Long-term
- [ ] **Strategy engine** — plug-in architecture for algorithmic strategies (SMA crossover, RSI, VWAP).
- [ ] **Dashboard** — FastAPI + React real-time PnL and order monitor.
- [ ] **Alerting** — Telegram / Slack notifications on fill events.
- [ ] **Backtesting harness** — replay historical Binance kline data through strategies.

---

## 📦 Dependencies

| Package | Version | Purpose |
|---|---|---|
| `python-binance` | 1.0.19 | Binance REST + WebSocket client |
| `python-dotenv` | 1.0.1 | `.env` file loading |
| `requests` | 2.32.3 | HTTP (transitive) |
| `cryptography` | 42.0.8 | HMAC signature (transitive) |

---

## 📄 Assumptions

1. The bot targets **USDT-M perpetual futures** on the Binance Futures **Testnet** only.
2. LIMIT orders use **GTC (Good Till Cancelled)** time-in-force.
3. STOP_MARKET orders use the **CONTRACT_PRICE** working type (default).
4. Quantity precision is the caller's responsibility; the exchange will reject invalid step sizes.
5. `avgPrice` is reported as `None` for unfilled or partially filled orders where `avgPrice == "0"`.
6. The application is **single-threaded** and places one order per invocation.

---

## 📜 License

MIT — see `LICENSE` for details.
