# moomoo-client

A clean, extensible Python client for the [moomoo OpenAPI](https://openapi.moomoo.com/moomoo-api-doc/en/intro/overview.html).

Provides:
- **Market data fetcher** — historical candles, snapshots, technical indicator enrichment
- **Account data fetcher** — account list, funds, positions

Built as a solid base for a full algorithmic trading / research stack.

---

## Architecture

```
CLI → Services → Connection Layer → moomoo SDK ↔ OpenD Gateway
         ↓
      Utils / Models
```

- Connection layer manages context lifecycle with retry and cleanup
- Services are stateless and return `pandas.DataFrame`
- Utils are pure functions with no SDK coupling
- CLI wires everything together via `click`

---

## Prerequisites

1. **Python 3.11+**
2. **OpenD** — the local gateway daemon that the SDK communicates through
3. A moomoo account (paper trading works for testing)

---

## Setup

### 1 — Clone and create a virtual environment

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

### 2 — Install TA-Lib (must come before pip install)

TA-Lib requires a compiled C library. The Python package is just a wrapper.

#### Windows

Download the pre-built wheel from the unofficial wheels repo:
```
https://github.com/cgohlke/talib-build/releases
```
Pick the wheel matching your Python version and architecture, e.g.:
```
TA_Lib-0.4.28-cp311-cp311-win_amd64.whl
```
Install it directly:
```bash
pip install TA_Lib-0.4.28-cp311-cp311-win_amd64.whl
```

#### macOS (Homebrew)
```bash
brew install ta-lib
pip install TA-Lib
```

#### Ubuntu / Debian
```bash
sudo apt-get install -y libta-lib-dev
pip install TA-Lib
```

### 3 — Install remaining dependencies

```bash
pip install -r requirements.txt
```

Or install the package in editable mode (recommended for development):
```bash
pip install -e ".[dev]"
```

### 4 — Install and run OpenD

OpenD is the **mandatory local gateway** that all moomoo SDK calls go through.
The Python SDK does **not** connect directly to moomoo servers — it connects to OpenD via TCP.

1. Download OpenD from: https://www.moomoo.com/OpenAPI
2. Unzip and note the `OpenD.xml` config file
3. Set the API port in `OpenD.xml`:
   ```xml
   <api_port>11111</api_port>
   ```
4. Start OpenD:
   ```bash
   # macOS / Linux
   ./OpenD

   # Windows
   OpenD.exe
   ```
5. Log in to OpenD using your moomoo credentials (first run will prompt)

### 5 — Configure environment

Copy the example env file:
```bash
cp .env.example .env
```

Edit `.env` with your settings:
```
MOOMOO_HOST=127.0.0.1
MOOMOO_PORT=11111
MOOMOO_TRD_MARKET=US
MOOMOO_TRD_ENV=SIMULATE   # use REAL for live account
```

### 6 — Verify the connection

```bash
python -c "
from moomoo import OpenQuoteContext, RET_OK
ctx = OpenQuoteContext(host='127.0.0.1', port=11111)
ret, data = ctx.get_global_state()
print('Connected OK:', ret == RET_OK, data)
ctx.close()
"
```

If you see `Connected OK: True`, OpenD is running and the SDK can reach it.

---

## Usage

### CLI

```bash
# Fetch daily candles for NVDA
python -m src.moomoo_client.cli.main fetch-history \
  --symbol US.NVDA \
  --start 2025-01-01 \
  --end 2025-03-01 \
  --ktype K_DAY

# Fetch quote snapshots for multiple symbols
python -m src.moomoo_client.cli.main fetch-quote \
  --symbols US.NVDA US.AAPL US.MSFT

# List all trading accounts
python -m src.moomoo_client.cli.main fetch-accounts

# Fetch positions (uses SIMULATE env by default)
python -m src.moomoo_client.cli.main fetch-positions

# Fetch account funds / cash info
python -m src.moomoo_client.cli.main fetch-funds

# Save output to CSV
python -m src.moomoo_client.cli.main fetch-history \
  --symbol US.NVDA --start 2025-01-01 --end 2025-03-01 \
  --output csv --output-path data/nvda_daily.csv
```

### Python API

```python
from moomoo_client.config import Settings
from moomoo_client.connection.quote_context import QuoteContextManager
from moomoo_client.services.market_data_service import MarketDataService

settings = Settings.from_env()

with QuoteContextManager(settings) as ctx:
    svc = MarketDataService(ctx, settings)
    df = svc.get_history_kline(
        symbol="US.NVDA",
        start="2025-01-01",
        end="2025-03-01",
    )
    df_enriched = svc.enrich_with_indicators(df)
    print(df_enriched.tail())
```

---

## Example scripts

```bash
python scripts/example_fetch_history.py
python scripts/example_fetch_account.py
```

---

## Running tests

```bash
pytest tests/ -v
```

---

## Project structure

```
moomoo/
├── .env.example
├── README.md
├── requirements.txt
├── pyproject.toml
├── data/                        # output directory (gitignored)
├── scripts/
│   ├── example_fetch_history.py
│   └── example_fetch_account.py
├── src/
│   └── moomoo_client/
│       ├── __init__.py
│       ├── config.py            # typed settings from env
│       ├── logging_config.py    # structured logging setup
│       ├── exceptions.py        # custom exception hierarchy
│       ├── connection/
│       │   ├── opend.py         # OpenD connection manager
│       │   ├── quote_context.py # quote context lifecycle
│       │   └── trade_context.py # trade context lifecycle
│       ├── services/
│       │   ├── market_data_service.py
│       │   └── account_service.py
│       ├── models/
│       │   ├── enums.py         # typed enums
│       │   └── schemas.py       # TypedDicts / dataclasses
│       ├── utils/
│       │   ├── dataframe_utils.py
│       │   ├── time_utils.py
│       │   └── io_utils.py
│       └── cli/
│           └── main.py
└── tests/
    ├── test_config.py
    ├── test_market_data_service.py
    └── test_account_service.py
```

---

## Extending into trading execution

When you're ready to add order placement:

1. `services/order_service.py` — place/modify/cancel orders via `OpenSecTradeContext`
2. `connection/trade_context.py` already provides the trade context factory
3. `models/schemas.py` already has stubs for `OrderSchema`
4. Add `cli/main.py` commands: `place-order`, `cancel-order`, `fetch-orders`
5. Implement `unlock_trade` via `MOOMOO_PASSWORD_UNLOCK` from config (already in `.env.example`)

---

## Notes on quote subscriptions

The moomoo API enforces **subscription quotas** per account tier.
`get_market_snapshot` and real-time quote methods require active subscriptions.
The client handles `RET_ERROR` from these calls explicitly and surfaces a
`MoomooSubscriptionError` with a clear message pointing to your subscription limits.
