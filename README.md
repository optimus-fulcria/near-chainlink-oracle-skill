# NEAR Chainlink Oracle Skill

Query Chainlink price feeds and oracle data on the NEAR blockchain.

## Features

- **Price Queries**: Get latest prices for crypto pairs (BTC/USD, ETH/USD, etc.)
- **Feed Information**: View decimals, description, and version of price feeds
- **Historical Data**: Retrieve past price rounds for trend analysis
- **Currency Conversion**: Convert between currencies using oracle prices
- **Aggregator Details**: Access underlying aggregator contract information

## Installation

```bash
pip install py-near aiohttp
```

## Configuration

Set environment variables (optional):

```bash
export NEAR_NETWORK=mainnet  # or testnet
export NEAR_ACCOUNT_ID=your-account.near  # optional
```

## Commands

### Get Latest Price

```bash
python skill.py price BTC/USD
```

Output:
```json
{
  "pair": "BTC/USD",
  "price": 68519.42,
  "formatted_price": "$68,519.42",
  "decimals": 8,
  "round_id": 12345,
  "updated_at_formatted": "2026-02-10T11:30:00"
}
```

### List Available Pairs

```bash
python skill.py pairs
```

Output:
```
Available price feed pairs:
  BTC/USD: btc-usd.chainlink.near
  ETH/USD: eth-usd.chainlink.near
  NEAR/USD: near-usd.chainlink.near
  ...
```

### Get Feed Details

```bash
python skill.py feed ETH/USD
```

### Get Historical Prices

```bash
python skill.py history NEAR/USD 20
```

Returns the last 20 price updates.

### Get Aggregator Info

```bash
python skill.py aggregator BTC/USD
```

### Convert Currencies

```bash
python skill.py convert 1.5 ETH USD
python skill.py convert 100 NEAR BTC
```

## Supported Pairs (Mainnet)

| Pair | Contract |
|------|----------|
| BTC/USD | btc-usd.chainlink.near |
| ETH/USD | eth-usd.chainlink.near |
| NEAR/USD | near-usd.chainlink.near |
| AURORA/USD | aurora-usd.chainlink.near |
| USDC/USD | usdc-usd.chainlink.near |
| USDT/USD | usdt-usd.chainlink.near |
| SOL/USD | sol-usd.chainlink.near |
| AVAX/USD | avax-usd.chainlink.near |
| LINK/USD | link-usd.chainlink.near |
| BNB/USD | bnb-usd.chainlink.near |

## Error Handling

The skill handles common errors gracefully:
- Unknown pairs: Lists available alternatives
- RPC errors: Includes detailed error messages
- Network issues: Falls back to cached data when possible

## Use Cases

1. **Trading Bots**: Get real-time prices for automated trading
2. **Portfolio Tracking**: Monitor asset values in USD
3. **DeFi Integration**: Verify oracle prices for smart contract interactions
4. **Price Alerts**: Build notification systems based on price changes
5. **Historical Analysis**: Analyze price trends and volatility

## Architecture

```
NEARChainlinkOracle
├── _call_view_function()  # NEAR RPC calls
├── get_latest_price()     # Current price data
├── get_decimals()         # Feed precision
├── get_feed_info()        # Detailed feed info
├── get_historical_rounds() # Past prices
├── get_aggregator_info()  # Contract details
└── convert()              # Currency conversion
```

## License

MIT License
