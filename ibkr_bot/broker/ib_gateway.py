from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List


@dataclass
class IBGateway:
    host: str = "127.0.0.1"
    port: int = 7497
    client_id: int = 1

    def __post_init__(self) -> None:
        try:
            from ib_insync import IB
        except ImportError as exc:
            raise RuntimeError("ib_insync is required for live IBKR connectivity") from exc
        self.ib = IB()

    def connect(self) -> None:
        self.ib.connect(self.host, self.port, clientId=self.client_id)

    def account_summary(self) -> List[Any]:
        return self.ib.accountSummary()

    def positions(self) -> List[Any]:
        return self.ib.positions()

    def open_orders(self) -> List[Any]:
        return self.ib.openOrders()
