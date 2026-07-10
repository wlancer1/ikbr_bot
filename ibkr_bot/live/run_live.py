from __future__ import annotations

from ibkr_bot.broker.ib_gateway import IBGateway


def main() -> None:
    gateway = IBGateway()
    gateway.connect()
    print("Connected to IBKR")


if __name__ == "__main__":
    main()
