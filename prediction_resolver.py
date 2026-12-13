# v0.4.0
# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }

import json

import genlayer as gl
from genlayer.types import *


@gl.storage.allow
class Market:
    creator: str
    question: str
    criteria: str
    source_url: str
    status: str
    outcome: str
    reason: str
    yes_total: u256
    no_total: u256


class PredictionResolver(gl.contract.Contract):
    """
    Prediction market resolution as an Intelligent Contract.

    A normal smart contract cannot read the news and decide whether a
    natural-language question came true. A centralized resolver can, but
    every participant must trust that one operator. GenLayer removes that
    trust: validators fetch the agreed public source, apply the written
    resolution criteria with their LLMs, and commit one outcome on-chain
    under the equivalence principle.

    Flow:
    1. create_market(question, criteria, source_url) fixes the question, the
       resolution rule, and the evidence source before anyone takes a side.
    2. place_position(market_id, side, amount) records a YES or NO position
       in points, tied to the caller's address. Points are accounting units
       for the payout calculation, not transferred GEN.
    3. resolve(market_id) fetches the source, has validators judge it
       against the criteria, and stores YES, NO, or UNRESOLVED plus a reason.
       Resolution runs once; a resolved market cannot be resolved again.
    4. get_market(market_id) exposes the shared outcome, and
       payout_for(market_id, address) returns the pro-rata point payout for
       a winning position, or the full refund if the market is UNRESOLVED.
    """

    markets: gl.storage.TreeMap[u256, Market]
    positions: gl.storage.TreeMap[str, u256]
    count: u256

    def __init__(self):
        self.count = u256(0)

    def _position_key(self, market_id: u256, address: str, side: str) -> str:
        return str(int(market_id)) + ":" + address.lower() + ":" + side

    @gl.public.write
    def create_market(self, question: str, criteria: str, source_url: str) -> u256:
        if not source_url.startswith("https://"):
            raise Exception("source_url must start with https://")
        market_id = self.count
        self.markets[market_id] = Market(
            creator=str(gl.message.sender_address),
            question=question[:300],
            criteria=criteria[:1000],
            source_url=source_url,
            status="OPEN",
            outcome="",
            reason="",
            yes_total=u256(0),
            no_total=u256(0),
        )
        self.count = market_id + u256(1)
        return market_id

    @gl.public.write
    def place_position(self, market_id: u256, side: str, amount: u256) -> None:
        side = side.strip().upper()
        if side not in ("YES", "NO"):
            raise Exception("side must be YES or NO")
        if amount == u256(0):
            raise Exception("amount must be greater than zero")
        market = self.markets[market_id]
        if market.status != "OPEN":
            raise Exception("market is not open")
        key = self._position_key(market_id, str(gl.message.sender_address), side)
        current = self.positions.get(key, u256(0))
        self.positions[key] = current + amount
        if side == "YES":
            market.yes_total = market.yes_total + amount
        else:
            market.no_total = market.no_total + amount
        self.markets[market_id] = market

    @gl.public.write
    def resolve(self, market_id: u256) -> str:
        market = self.markets[market_id]
        if market.status != "OPEN":
            raise Exception("market is not open")
        question = market.question
        criteria = market.criteria
        source_url = market.source_url

        def evaluate() -> str:
            page = gl.nondet.web.render(source_url, mode="text")[:4000]
            prompt = f"""You are an impartial prediction market resolver.

QUESTION:
{question}

RESOLUTION CRITERIA:
{criteria}

SOURCE PAGE CONTENT:
{page}

Decide exactly one outcome using only the source content and the criteria:
- YES: the source shows the criteria for YES are met.
- NO: the source shows the criteria for YES are not met.
- UNRESOLVED: the source is missing, unreachable, or does not settle it.

Reply ONLY with valid JSON, no markdown, in this exact shape:
{{"outcome": "YES", "reason": "one sentence grounded in the source, max 200 characters"}}
"""
            return gl.nondet.exec_prompt(prompt)

        raw = gl.eq_principle.prompt_comparative(
            evaluate,
            "Both outputs must give the same outcome category "
            "(YES, NO, or UNRESOLVED) and their reasons must agree on the "
            "decisive source evidence. Wording may differ.",
        )

        outcome = "UNRESOLVED"
        reason = "Validator output could not be parsed as an outcome."
        start = raw.find("{")
        end = raw.rfind("}")
        if start >= 0 and end >= start:
            try:
                parsed = json.loads(raw[start : end + 1])
                candidate = str(parsed.get("outcome", "")).strip().upper()
                if candidate in ("YES", "NO", "UNRESOLVED"):
                    outcome = candidate
                    reason = str(parsed.get("reason", "")).strip()[:200]
            except Exception:
                pass

        market.outcome = outcome
        market.reason = reason
        market.status = "RESOLVED"
        self.markets[market_id] = market
        return outcome

    @gl.public.view
    def get_market(self, market_id: u256) -> str:
        market = self.markets[market_id]
        return json.dumps(
            {
                "creator": market.creator,
                "question": market.question,
                "criteria": market.criteria,
                "source_url": market.source_url,
                "status": market.status,
                "outcome": market.outcome,
                "reason": market.reason,
                "yes_total": int(market.yes_total),
                "no_total": int(market.no_total),
            }
        )

    @gl.public.view
    def payout_for(self, market_id: u256, address: str) -> u256:
        market = self.markets[market_id]
        if market.status != "RESOLVED":
            return u256(0)
        yes_pos = self.positions.get(
            self._position_key(market_id, address, "YES"), u256(0)
        )
        no_pos = self.positions.get(
            self._position_key(market_id, address, "NO"), u256(0)
        )
        if market.outcome == "UNRESOLVED":
            return yes_pos + no_pos
        pool = market.yes_total + market.no_total
        if market.outcome == "YES":
            if market.yes_total == u256(0):
                return u256(0)
            return yes_pos * pool // market.yes_total
        if market.no_total == u256(0):
            return u256(0)
        return no_pos * pool // market.no_total

    @gl.public.view
    def total_markets(self) -> u256:
        return self.count
