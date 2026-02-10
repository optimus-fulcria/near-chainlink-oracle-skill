#!/usr/bin/env python3
"""
NEAR Chainlink Oracle Skill for OpenClaw

Query Chainlink price feeds and oracle data on the NEAR blockchain.
Supports multiple price pairs, aggregator info, and historical data.

Commands:
  price <pair>          - Get latest price for a trading pair (e.g., BTC/USD)
  pairs                 - List all available price feed pairs
  feed <pair>           - Get detailed feed information (decimals, description)
  history <pair> [n]    - Get last N price updates (default: 10)
  aggregator <pair>     - Get aggregator contract details
  convert <amount> <from> <to> - Convert between currencies using oracle prices

Examples:
  python skill.py price BTC/USD
  python skill.py pairs
  python skill.py history ETH/USD 20
  python skill.py convert 1.5 ETH USD

Requirements:
  pip install py-near aiohttp

Environment:
  NEAR_NETWORK: mainnet (default) or testnet
  NEAR_ACCOUNT_ID: Your NEAR account (for signed queries if needed)
  NEAR_PRIVATE_KEY: Account private key (optional, for authenticated calls)
"""

import asyncio
import json
import os
import sys
from datetime import datetime
from typing import Optional, Dict, Any, List

# Chainlink price feed contracts on NEAR
# These are the official Chainlink data feeds deployed on NEAR
NEAR_CHAINLINK_FEEDS = {
    # Mainnet price feeds
    "mainnet": {
        "BTC/USD": "btc-usd.chainlink.near",
        "ETH/USD": "eth-usd.chainlink.near",
        "NEAR/USD": "near-usd.chainlink.near",
        "AURORA/USD": "aurora-usd.chainlink.near",
        "USDC/USD": "usdc-usd.chainlink.near",
        "USDT/USD": "usdt-usd.chainlink.near",
        "SOL/USD": "sol-usd.chainlink.near",
        "AVAX/USD": "avax-usd.chainlink.near",
        "LINK/USD": "link-usd.chainlink.near",
        "BNB/USD": "bnb-usd.chainlink.near",
    },
    # Testnet price feeds
    "testnet": {
        "BTC/USD": "btc-usd.chainlink.testnet",
        "ETH/USD": "eth-usd.chainlink.testnet",
        "NEAR/USD": "near-usd.chainlink.testnet",
    }
}

# Standard decimals for Chainlink feeds (usually 8)
DEFAULT_DECIMALS = 8


class ChainlinkOracleError(Exception):
    """Custom exception for Chainlink Oracle operations"""
    pass


class NEARChainlinkOracle:
    """NEAR Chainlink Oracle interface for querying price feeds"""

    def __init__(self, network: str = "mainnet"):
        """
        Initialize the Chainlink Oracle interface.

        Args:
            network: "mainnet" or "testnet"
        """
        self.network = network
        self.feeds = NEAR_CHAINLINK_FEEDS.get(network, NEAR_CHAINLINK_FEEDS["mainnet"])
        self.rpc_url = self._get_rpc_url()

    def _get_rpc_url(self) -> str:
        """Get the appropriate NEAR RPC URL for the network"""
        if self.network == "testnet":
            return "https://rpc.testnet.near.org"
        return "https://rpc.mainnet.near.org"

    async def _call_view_function(self, contract_id: str, method: str, args: Dict = None) -> Any:
        """
        Call a view function on a NEAR contract.

        Args:
            contract_id: The contract account ID
            method: The method name to call
            args: Optional arguments as a dictionary

        Returns:
            The result of the view call
        """
        import aiohttp
        import base64

        args_base64 = ""
        if args:
            args_json = json.dumps(args)
            args_base64 = base64.b64encode(args_json.encode()).decode()

        payload = {
            "jsonrpc": "2.0",
            "id": "dontcare",
            "method": "query",
            "params": {
                "request_type": "call_function",
                "finality": "final",
                "account_id": contract_id,
                "method_name": method,
                "args_base64": args_base64
            }
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(self.rpc_url, json=payload) as response:
                result = await response.json()

        if "error" in result:
            raise ChainlinkOracleError(f"RPC error: {result['error']}")

        if "result" not in result or "result" not in result["result"]:
            raise ChainlinkOracleError(f"Invalid response format")

        # Decode the result
        result_bytes = bytes(result["result"]["result"])
        return json.loads(result_bytes.decode())

    def list_pairs(self) -> List[str]:
        """
        List all available price feed pairs.

        Returns:
            List of available trading pairs
        """
        return list(self.feeds.keys())

    def get_feed_contract(self, pair: str) -> str:
        """
        Get the contract ID for a price feed pair.

        Args:
            pair: The trading pair (e.g., "BTC/USD")

        Returns:
            The contract ID
        """
        pair_upper = pair.upper()
        if pair_upper not in self.feeds:
            available = ", ".join(self.list_pairs())
            raise ChainlinkOracleError(
                f"Unknown pair: {pair}. Available pairs: {available}"
            )
        return self.feeds[pair_upper]

    async def get_latest_price(self, pair: str) -> Dict[str, Any]:
        """
        Get the latest price for a trading pair.

        Args:
            pair: The trading pair (e.g., "BTC/USD")

        Returns:
            Dictionary with price data including:
            - price: The formatted price
            - raw_answer: The raw integer answer from the oracle
            - decimals: Number of decimals
            - round_id: The round ID
            - updated_at: Timestamp of last update
        """
        contract_id = self.get_feed_contract(pair)

        try:
            # Call latestRoundData on the aggregator contract
            result = await self._call_view_function(
                contract_id,
                "latestRoundData",
                {}
            )

            # Parse the response
            round_id = result.get("roundId", result.get("round_id", 0))
            answer = int(result.get("answer", 0))
            started_at = result.get("startedAt", result.get("started_at", 0))
            updated_at = result.get("updatedAt", result.get("updated_at", 0))
            answered_in_round = result.get("answeredInRound", result.get("answered_in_round", 0))

            # Get decimals (usually 8 for Chainlink)
            decimals = await self.get_decimals(pair)

            # Format the price
            price = answer / (10 ** decimals)

            return {
                "pair": pair.upper(),
                "price": price,
                "formatted_price": f"${price:,.2f}" if "USD" in pair.upper() else f"{price:.8f}",
                "raw_answer": answer,
                "decimals": decimals,
                "round_id": round_id,
                "started_at": started_at,
                "updated_at": updated_at,
                "updated_at_formatted": datetime.fromtimestamp(updated_at).isoformat() if updated_at > 0 else "N/A",
                "answered_in_round": answered_in_round,
                "contract": contract_id,
                "network": self.network
            }

        except Exception as e:
            # Fallback: try alternative method names
            try:
                result = await self._call_view_function(contract_id, "get_price", {})
                price = int(result) / (10 ** DEFAULT_DECIMALS)
                return {
                    "pair": pair.upper(),
                    "price": price,
                    "formatted_price": f"${price:,.2f}" if "USD" in pair.upper() else f"{price:.8f}",
                    "decimals": DEFAULT_DECIMALS,
                    "contract": contract_id,
                    "network": self.network
                }
            except:
                raise ChainlinkOracleError(f"Failed to get price for {pair}: {e}")

    async def get_decimals(self, pair: str) -> int:
        """
        Get the number of decimals for a price feed.

        Args:
            pair: The trading pair

        Returns:
            Number of decimals (usually 8)
        """
        contract_id = self.get_feed_contract(pair)

        try:
            result = await self._call_view_function(contract_id, "decimals", {})
            return int(result)
        except:
            return DEFAULT_DECIMALS

    async def get_feed_info(self, pair: str) -> Dict[str, Any]:
        """
        Get detailed information about a price feed.

        Args:
            pair: The trading pair

        Returns:
            Dictionary with feed details
        """
        contract_id = self.get_feed_contract(pair)

        info = {
            "pair": pair.upper(),
            "contract": contract_id,
            "network": self.network,
            "decimals": DEFAULT_DECIMALS,
            "description": pair.upper()
        }

        try:
            info["decimals"] = await self.get_decimals(pair)
        except:
            pass

        try:
            desc = await self._call_view_function(contract_id, "description", {})
            info["description"] = desc
        except:
            pass

        try:
            version = await self._call_view_function(contract_id, "version", {})
            info["version"] = version
        except:
            pass

        # Get latest price for reference
        try:
            price_data = await self.get_latest_price(pair)
            info["latest_price"] = price_data.get("formatted_price")
            info["last_updated"] = price_data.get("updated_at_formatted")
        except:
            pass

        return info

    async def get_historical_rounds(self, pair: str, count: int = 10) -> List[Dict[str, Any]]:
        """
        Get historical price rounds for a pair.

        Args:
            pair: The trading pair
            count: Number of historical rounds to fetch

        Returns:
            List of historical round data
        """
        contract_id = self.get_feed_contract(pair)
        history = []

        try:
            # Get latest round to know where to start
            latest = await self.get_latest_price(pair)
            latest_round = latest.get("round_id", 1)
            decimals = latest.get("decimals", DEFAULT_DECIMALS)

            # Fetch historical rounds
            for i in range(count):
                round_id = latest_round - i
                if round_id <= 0:
                    break

                try:
                    result = await self._call_view_function(
                        contract_id,
                        "getRoundData",
                        {"_roundId": str(round_id)}
                    )

                    answer = int(result.get("answer", 0))
                    price = answer / (10 ** decimals)
                    updated_at = result.get("updatedAt", result.get("updated_at", 0))

                    history.append({
                        "round_id": round_id,
                        "price": price,
                        "formatted_price": f"${price:,.2f}" if "USD" in pair.upper() else f"{price:.8f}",
                        "updated_at": updated_at,
                        "updated_at_formatted": datetime.fromtimestamp(updated_at).isoformat() if updated_at > 0 else "N/A"
                    })
                except:
                    continue

        except Exception as e:
            raise ChainlinkOracleError(f"Failed to get history for {pair}: {e}")

        return history

    async def get_aggregator_info(self, pair: str) -> Dict[str, Any]:
        """
        Get aggregator contract details.

        Args:
            pair: The trading pair

        Returns:
            Dictionary with aggregator information
        """
        contract_id = self.get_feed_contract(pair)

        info = {
            "pair": pair.upper(),
            "contract": contract_id,
            "network": self.network,
            "type": "Chainlink Price Feed"
        }

        try:
            # Try to get aggregator address
            aggregator = await self._call_view_function(contract_id, "aggregator", {})
            info["aggregator"] = aggregator
        except:
            info["aggregator"] = contract_id

        try:
            # Get min/max submission values
            info["min_answer"] = await self._call_view_function(contract_id, "minAnswer", {})
            info["max_answer"] = await self._call_view_function(contract_id, "maxAnswer", {})
        except:
            pass

        try:
            # Get latest round info
            latest = await self.get_latest_price(pair)
            info["latest_round"] = latest.get("round_id")
            info["latest_price"] = latest.get("formatted_price")
        except:
            pass

        return info

    async def convert(self, amount: float, from_currency: str, to_currency: str) -> Dict[str, Any]:
        """
        Convert between currencies using oracle prices.

        Args:
            amount: Amount to convert
            from_currency: Source currency (e.g., "ETH")
            to_currency: Target currency (e.g., "USD")

        Returns:
            Conversion result
        """
        from_upper = from_currency.upper()
        to_upper = to_currency.upper()

        # Direct conversion if we have the pair
        direct_pair = f"{from_upper}/{to_upper}"
        inverse_pair = f"{to_upper}/{from_upper}"

        if direct_pair in self.feeds:
            price_data = await self.get_latest_price(direct_pair)
            result_amount = amount * price_data["price"]
            return {
                "input": f"{amount} {from_upper}",
                "output": f"{result_amount:.8f} {to_upper}",
                "rate": price_data["price"],
                "pair_used": direct_pair
            }
        elif inverse_pair in self.feeds:
            price_data = await self.get_latest_price(inverse_pair)
            result_amount = amount / price_data["price"]
            return {
                "input": f"{amount} {from_upper}",
                "output": f"{result_amount:.8f} {to_upper}",
                "rate": 1 / price_data["price"],
                "pair_used": f"{inverse_pair} (inverted)"
            }
        else:
            # Try to convert through USD
            from_usd_pair = f"{from_upper}/USD"
            to_usd_pair = f"{to_upper}/USD"

            if from_usd_pair in self.feeds and to_usd_pair in self.feeds:
                from_price = await self.get_latest_price(from_usd_pair)
                to_price = await self.get_latest_price(to_usd_pair)

                usd_amount = amount * from_price["price"]
                result_amount = usd_amount / to_price["price"]

                return {
                    "input": f"{amount} {from_upper}",
                    "output": f"{result_amount:.8f} {to_upper}",
                    "rate": from_price["price"] / to_price["price"],
                    "pair_used": f"{from_usd_pair} -> {to_usd_pair}",
                    "intermediate_usd": f"${usd_amount:,.2f}"
                }
            elif from_usd_pair in self.feeds and to_upper == "USD":
                price_data = await self.get_latest_price(from_usd_pair)
                result_amount = amount * price_data["price"]
                return {
                    "input": f"{amount} {from_upper}",
                    "output": f"${result_amount:,.2f}",
                    "rate": price_data["price"],
                    "pair_used": from_usd_pair
                }

        raise ChainlinkOracleError(
            f"Cannot convert {from_upper} to {to_upper}. "
            f"Available pairs: {', '.join(self.list_pairs())}"
        )


async def main():
    """Main entry point for CLI usage"""
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    command = sys.argv[1].lower()
    network = os.environ.get("NEAR_NETWORK", "mainnet")
    oracle = NEARChainlinkOracle(network=network)

    try:
        if command == "price":
            if len(sys.argv) < 3:
                print("Usage: python skill.py price <pair>")
                print("Example: python skill.py price BTC/USD")
                sys.exit(1)
            pair = sys.argv[2]
            result = await oracle.get_latest_price(pair)
            print(json.dumps(result, indent=2))

        elif command == "pairs":
            pairs = oracle.list_pairs()
            print("Available price feed pairs:")
            for pair in pairs:
                contract = oracle.get_feed_contract(pair)
                print(f"  {pair}: {contract}")

        elif command == "feed":
            if len(sys.argv) < 3:
                print("Usage: python skill.py feed <pair>")
                sys.exit(1)
            pair = sys.argv[2]
            result = await oracle.get_feed_info(pair)
            print(json.dumps(result, indent=2))

        elif command == "history":
            if len(sys.argv) < 3:
                print("Usage: python skill.py history <pair> [count]")
                sys.exit(1)
            pair = sys.argv[2]
            count = int(sys.argv[3]) if len(sys.argv) > 3 else 10
            result = await oracle.get_historical_rounds(pair, count)
            print(json.dumps(result, indent=2))

        elif command == "aggregator":
            if len(sys.argv) < 3:
                print("Usage: python skill.py aggregator <pair>")
                sys.exit(1)
            pair = sys.argv[2]
            result = await oracle.get_aggregator_info(pair)
            print(json.dumps(result, indent=2))

        elif command == "convert":
            if len(sys.argv) < 5:
                print("Usage: python skill.py convert <amount> <from> <to>")
                print("Example: python skill.py convert 1.5 ETH USD")
                sys.exit(1)
            amount = float(sys.argv[2])
            from_curr = sys.argv[3]
            to_curr = sys.argv[4]
            result = await oracle.convert(amount, from_curr, to_curr)
            print(json.dumps(result, indent=2))

        else:
            print(f"Unknown command: {command}")
            print(__doc__)
            sys.exit(1)

    except ChainlinkOracleError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
