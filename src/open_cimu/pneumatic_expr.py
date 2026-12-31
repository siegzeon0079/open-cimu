"""Safe Boolean expression evaluator for pneumatic rung simulation."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class _Tok:
    kind: str  # IDENT, AND, OR, NOT, LPAREN, RPAREN, COMMA, EQ, EOF
    val: str


def _tokenize(expr: str) -> list[_Tok]:
    tokens: list[_Tok] = []
    i = 0
    n = len(expr)
    while i < n:
        ch = expr[i]
        if ch.isspace():
            i += 1
            continue
        if ch == "(":
            tokens.append(_Tok("LPAREN", "("))
            i += 1
        elif ch == ")":
            tokens.append(_Tok("RPAREN", ")"))
            i += 1
        elif ch == ",":
            tokens.append(_Tok("COMMA", ","))
            i += 1
        elif ch == "=":
            tokens.append(_Tok("EQ", "="))
            i += 1
        elif ch.isalnum() or ch in ("_", ".", "-", ":"):
            j = i
            while j < n and (expr[j].isalnum() or expr[j] in ("_", ".", "-", ":")):
                j += 1
            word = expr[i:j]
            upper = word.upper()
            if upper in ("AND", "OR", "NOT"):
                tokens.append(_Tok(upper, upper))
            else:
                tokens.append(_Tok("IDENT", word))
            i = j
        else:
            i += 1
    tokens.append(_Tok("EOF", ""))
    return tokens


class _BoolParser:
    def __init__(self, tokens: list[_Tok], env: dict[str, bool]) -> None:
        self.tokens = tokens
        self.pos = 0
        self.env = env

    def _peek(self) -> _Tok:
        return self.tokens[self.pos]

    def _eat(self, kind: str | None = None) -> _Tok:
        tok = self._peek()
        if kind is not None and tok.kind != kind:
            raise ValueError(f"Expected {kind}, got {tok.kind}")
        self.pos += 1
        return tok

    def parse(self) -> bool:
        if self._peek().kind == "EOF":
            return False
        val = self._parse_or()
        return val

    def _parse_or(self) -> bool:
        val = self._parse_and()
        while self._peek().kind == "OR":
            self._eat("OR")
            rhs = self._parse_and()
            val = val or rhs
        return val

    def _parse_and(self) -> bool:
        val = self._parse_not()
        while self._peek().kind == "AND":
            self._eat("AND")
            rhs = self._parse_not()
            val = val and rhs
        return val

    def _parse_not(self) -> bool:
        if self._peek().kind == "NOT":
            self._eat("NOT")
            return not self._parse_not()
        return self._parse_atom()

    def _parse_atom(self) -> bool:
        tok = self._peek()
        if tok.kind == "LPAREN":
            self._eat("LPAREN")
            val = self._parse_or()
            if self._peek().kind == "RPAREN":
                self._eat("RPAREN")
            return val
        if tok.kind == "IDENT":
            self._eat("IDENT")
            upper = tok.val.upper()
            if upper == "TRUE":
                return True
            if upper == "FALSE":
                return False
            if upper == "TON" and self._peek().kind == "LPAREN":
                return self._parse_ton()
            return bool(self.env.get(tok.val, False) or self.env.get(upper, False))
        return False

    def _parse_ton(self) -> bool:
        """Parse ``TON(<lbl>, IN=<expr>, PT=<preset>)`` and pass ``IN`` through."""
        self._eat("LPAREN")
        depth = 1
        in_val = False
        while depth > 0 and self._peek().kind != "EOF":
            tok = self._peek()
            if tok.kind == "LPAREN":
                depth += 1
                self._eat()
            elif tok.kind == "RPAREN":
                depth -= 1
                self._eat()
            elif depth == 1 and tok.kind == "IDENT" and tok.val.upper() == "IN":
                self._eat("IDENT")
                if self._peek().kind == "EQ":
                    self._eat("EQ")
                    in_val = self._parse_or()
            else:
                self._eat()
        return in_val


def eval_bool_expr(expr: str, env: dict[str, bool]) -> bool:
    """Safely evaluate a solved Boolean rung expression against ``env``."""
    if not expr or not expr.strip():
        return False
    try:
        tokens = _tokenize(expr)
        return _BoolParser(tokens, env).parse()
    except ValueError:
        return False


__all__ = ["eval_bool_expr"]
