"""Boolean expression AST and safe parser for logic SVG renderers."""

from __future__ import annotations

import re
from dataclasses import dataclass

_TOKEN_RE = re.compile(r"\s*(\(|\)|,|=|[A-Za-z0-9_.\-:#/]+)")


@dataclass(frozen=True)
class Var:
    """Identifier / operand reference."""

    name: str


@dataclass(frozen=True)
class Const:
    """Boolean literal (TRUE / FALSE)."""

    value: bool


@dataclass(frozen=True)
class Not:
    """Logical negation."""

    operand: Expr


@dataclass(frozen=True)
class And:
    """N-ary conjunction (series in LAD, '&' in FBD)."""

    items: tuple[Expr, ...]


@dataclass(frozen=True)
class Or:
    """N-ary disjunction (parallel in LAD, '>=1' in FBD)."""

    items: tuple[Expr, ...]


@dataclass(frozen=True)
class Ton:
    """On-delay timer function block call."""

    instance: str
    in_expr: Expr
    pt: str = ""


Expr = Var | Const | Not | And | Or | Ton


def _tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    pos = 0
    length = len(text)
    while pos < length:
        if text[pos].isspace():
            pos += 1
            continue
        match = _TOKEN_RE.match(text, pos)
        if not match:
            raise ValueError(f"Unexpected character at {pos}: {text[pos]!r}")
        tokens.append(match.group(1))
        pos = match.end()
    return tokens


class _Parser:
    def __init__(self, tokens: list[str]) -> None:
        self._tokens = tokens
        self._pos = 0

    def _peek(self) -> str | None:
        if self._pos < len(self._tokens):
            return self._tokens[self._pos]
        return None

    def _next(self) -> str:
        tok = self._tokens[self._pos]
        self._pos += 1
        return tok

    def _expect(self, expected: str) -> None:
        tok = self._peek()
        if tok != expected:
            raise ValueError(f"Expected {expected!r}, got {tok!r}")
        self._next()

    def parse(self) -> Expr:
        expr = self._parse_or()
        if self._peek() is not None:
            raise ValueError(f"Unexpected trailing token {self._peek()!r}")
        return expr

    def _parse_or(self) -> Expr:
        items = [self._parse_and()]
        while (tok := self._peek()) is not None and tok.upper() == "OR":
            self._next()
            items.append(self._parse_and())
        return items[0] if len(items) == 1 else Or(tuple(items))

    def _parse_and(self) -> Expr:
        items = [self._parse_not()]
        while (tok := self._peek()) is not None and tok.upper() == "AND":
            self._next()
            items.append(self._parse_not())
        return items[0] if len(items) == 1 else And(tuple(items))

    def _parse_not(self) -> Expr:
        tok = self._peek()
        if tok is not None and tok.upper() == "NOT":
            self._next()
            return Not(self._parse_not())
        return self._parse_primary()

    def _parse_primary(self) -> Expr:
        tok = self._peek()
        if tok is None:
            raise ValueError("Unexpected end of expression")
        if tok == "(":
            self._next()
            inner = self._parse_or()
            self._expect(")")
            return inner
        self._next()
        upper = tok.upper()
        if upper == "TON" and self._peek() == "(":
            return self._parse_ton()
        if upper == "TRUE":
            return Const(True)
        if upper == "FALSE":
            return Const(False)
        return Var(tok)

    def _parse_ton(self) -> Ton:
        self._expect("(")
        instance = "TON1"
        in_expr: Expr = Const(True)
        pt = ""
        arg_idx = 0
        while (tok := self._peek()) is not None and tok != ")":
            if tok == ",":
                self._next()
                continue
            if (
                tok.upper() == "IN"
                and self._pos + 1 < len(self._tokens)
                and self._tokens[self._pos + 1] == "="
            ):
                self._next()
                self._next()
                in_expr = self._parse_or()
            elif (
                tok.upper() == "PT"
                and self._pos + 1 < len(self._tokens)
                and self._tokens[self._pos + 1] == "="
            ):
                self._next()
                self._next()
                pt = self._next() if self._peek() not in (None, ",", ")") else ""
            elif arg_idx == 0:
                instance = self._next()
            elif arg_idx == 1:
                in_expr = self._parse_or()
            else:
                pt = self._next()
            arg_idx += 1
        self._expect(")")
        return Ton(instance=instance, in_expr=in_expr, pt=pt)


def parse_expression(expression: str) -> Expr:
    """Safely parse a Boolean/ST expression into an immutable AST.

    Falls back to a single ``Var`` node if the text is empty or unparseable.
    """
    text = (expression or "").strip()
    if not text:
        return Var("?")
    try:
        tokens = _tokenize(text)
        if not tokens:
            return Var("?")
        return _Parser(tokens).parse()
    except (ValueError, IndexError):
        return Var(text)


__all__ = ["And", "Const", "Expr", "Not", "Or", "Ton", "Var", "parse_expression"]
