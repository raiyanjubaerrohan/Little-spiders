from utils import (
    T_ADD,
    T_SUB,
    T_MUL,
    T_DIV,
    T_MOD,
    T_QUS,
    T_IDEN,
    T_LPAN1,
    T_LPAN2,
    T_LPAN3,
    T_RPAN1,
    T_RPAN2,
    T_RPAN3,
    T_KEY,
    T_NEQ,
    T_ARROW,
    T_COLON,
    T_COMMA,
    T_EOS,
    T_EQ,
    T_EQS,
    T_GT,
    T_LT,
    T_LITERAL,
    T_SQUTE,
    NUMBERS,
    ALPHABETS,
    keywords,
)

from diagnostical import Span, Diagnostics


class Token:
    def __init__(self, ty, pos: Span, val=0, typ=0):
        self.type = ty
        self.value = val
        self.typer = typ
        self.pos = pos

    def __repr__(self):
        if self.type == T_LITERAL:
            return f"{self.value}:{self.typer}=>{self.type}"

        if self.value:
            return f"{self.value}=>{self.type}"

        return f"{self.type}"

    def __eq__(self, other):
        return self.type == other

    def __ne__(self, other):
        return self.type != other


class Lexer:

    def __init__(self, text, diagctx):
        self.pos = -1
        self.text = text
        self.cur = None
        self.span_cur = -1
        self.ln = 0
        self.diagctx = diagctx
        self.next_chr()

    def next_chr(self):
        self.pos += 1
        self.span_cur += 1

        if len(self.text) > self.pos:
            self.cur = self.text[self.pos]
        else:
            self.cur = None

    def lex(self) -> list[Token] | None:

        tokens: list[Token] = []

        while self.cur is not None:

            if self.cur in ALPHABETS+'_':
                tokens.append(self.makeIdentifier())

            elif self.cur in NUMBERS:
                if res := self.makeNumber():
                    tokens.append(res)

            elif self.cur == ' ':  # space char
                self.next_chr()

            elif self.cur == '\n':  # new line
                self.ln += 1
                self.span_cur = -1
                self.next_chr()

            elif self.cur == '\t':  # tab char
                self.next_chr()
                self.span_cur += 3

            elif self.cur == '+':
                tokens.append(Token(
                    T_ADD,
                    Span(
                        (self.ln, self.span_cur),
                        (self.ln, self.span_cur+1)
                    )
                ))
                self.next_chr()

            elif self.cur == '-':
                tokens.append(Token(
                    T_SUB,
                    Span(
                        (self.ln, self.span_cur),
                        (self.ln, self.span_cur+1)
                    )
                ))
                self.next_chr()

            elif self.cur == '*':
                tokens.append(Token(
                    T_MUL,
                    Span(
                        (self.ln, self.span_cur),
                        (self.ln, self.span_cur+1)
                    )
                ))
                self.next_chr()

            elif self.cur == '/':
                tokens.append(Token(
                    T_DIV,
                    Span(
                        (self.ln, self.span_cur),
                        (self.ln, self.span_cur+1)
                    )
                ))
                self.next_chr()

            elif self.cur == '%':
                tokens.append(Token(
                    T_MOD,
                    Span(
                        (self.ln, self.span_cur),
                        (self.ln, self.span_cur+1)
                    )
                ))
                self.next_chr()

            elif self.cur == '?':
                tokens.append(Token(
                    T_QUS,
                    Span(
                        (self.ln, self.span_cur),
                        (self.ln, self.span_cur+1)
                    )
                ))
                self.next_chr()

            elif self.cur == ':':
                tokens.append(Token(
                    T_COLON,
                    Span(
                        (self.ln, self.span_cur),
                        (self.ln, self.span_cur+1)
                    )
                ))
                self.next_chr()

            elif self.cur == ',':
                tokens.append(Token(
                    T_COMMA,
                    Span(
                        (self.ln, self.span_cur),
                        (self.ln, self.span_cur+1)
                    )
                ))
                self.next_chr()

            elif self.cur in ('=', '!'):
                if res := self.makeEqs():
                    tokens.append(res)

            elif self.cur == '<':
                tokens.append(self.makeLTorGT(T_LT))

            elif self.cur == '>':
                tokens.append(self.makeLTorGT(T_GT))

            elif self.cur == '(':
                tokens.append(Token(
                    T_LPAN1,
                    Span(
                        (self.ln, self.span_cur),
                        (self.ln, self.span_cur+1)
                    )
                ))
                self.next_chr()

            elif self.cur == ')':
                tokens.append(Token(
                    T_RPAN1,
                    Span(
                        (self.ln, self.span_cur),
                        (self.ln, self.span_cur+1)
                    )
                ))
                self.next_chr()

            elif self.cur == '{':
                tokens.append(Token(
                    T_LPAN2,
                    Span(
                        (self.ln, self.span_cur),
                        (self.ln, self.span_cur+1)
                    )
                ))
                self.next_chr()

            elif self.cur == '}':
                tokens.append(Token(
                    T_RPAN2,
                    Span(
                        (self.ln, self.span_cur),
                        (self.ln, self.span_cur+1)
                    )
                ))
                self.next_chr()

            elif self.cur == '[':
                tokens.append(Token(
                    T_LPAN3,
                    Span(
                        (self.ln, self.span_cur),
                        (self.ln, self.span_cur+1)
                    )
                ))
                self.next_chr()

            elif self.cur == ']':
                tokens.append(Token(
                    T_RPAN3,
                    Span(
                        (self.ln, self.span_cur),
                        (self.ln, self.span_cur+1)
                    )
                ))
                self.next_chr()

            elif self.cur == '"':
                string = self.makeString()
                if string is None:
                    return None
                tokens.append(string)

            elif self.cur == '\'':
                char = self.makeChar()
                if char is None:
                    return None
                tokens.append(char)

            elif self.cur == ";":
                tokens.append(Token(
                    T_EOS,
                    Span(
                        (self.ln, self.span_cur),
                        (self.ln, self.span_cur+1)
                    )
                ))
                self.next_chr()

            # comment remover
            elif self.cur == "#":
                while self.cur not in ('\n', '', None):
                    self.next_chr()

                self.next_chr()  # to escape the \n or eof
                self.ln += 1
                self.span_cur = 0
            else:
                self.diagctx.emit(Diagnostics(
                    f"unknown symbol '{self.cur}' is used",
                    "L0638",
                    Span(
                        (self.ln, self.span_cur),
                        (self.ln, self.span_cur+1)
                    ),
                    smsg="remove this"
                ))

                self.next_chr()

        return tokens
        # end

    def makeLTorGT(self, toktype):
        start_pos = (self.ln, self.span_cur)
        self.next_chr()

        if self.cur == '=':
            self.next_chr()
            pos = Span(start_pos, (self.ln, self.span_cur+1))
            return Token(toktype+"E", pos)

        pos = Span(start_pos, (self.ln, self.span_cur+1))
        return Token(toktype, pos)

    def makeEqs(self):
        eqs = ''
        start_pos = (self.ln, self.span_cur)

        while (self.cur is not None and self.cur in ('=', '>', '!')):
            eqs += self.cur
            self.next_chr()

        pos = Span(start_pos, (self.ln, self.span_cur))

        if eqs == '=':
            return Token(T_EQ, pos)

        if eqs == '==':
            return Token(T_EQS, pos)

        if eqs == '!=':
            return Token(T_NEQ, pos)

        if eqs == '=>':
            return Token(T_ARROW, pos)

        self.diagctx.emit(Diagnostics(
            f"unknown symbol '{eqs}' is used",
            "L0647",
            pos,
            smsg="currect this"
        ))
        return None

    def makeNumber(self):
        num_str = ''
        dots = 0
        have_error = False
        start_pos = (self.ln, self.span_cur)

        while (self.cur is not None and self.cur in NUMBERS+'.'):

            if self.cur == '.':
                dots += 1
            if dots > 1:
                have_error = True

            num_str += self.cur
            self.next_chr()

        pos = Span(start_pos, (self.ln, self.span_cur+1))

        if have_error:
            self.diagctx.emit(Diagnostics(
                f"invalid number {num_str} with many dots",
                "L0650",
                pos,
                smsg="remove the extra dots"
            ))
            return None

        if dots == 1:
            return Token(T_LITERAL, pos, float(num_str), "float")

        return Token(T_LITERAL, pos, int(num_str), "int")

    def makeString(self):
        start_pos = (self.ln, self.span_cur)
        self.next_chr()
        string = ''

        while self.cur not in (None, '"'):

            if self.cur == '\n':
                self.ln += 1
                self.span_cur = -1
                string += '\n'
                self.next_chr()
                continue

            if self.cur == '\t':
                string += '\t'
                self.next_chr()
                self.span_cur += 3
                continue

            if res := self.makeEscapeSequence():
                string += res
            else:
                string += self.cur

            self.next_chr()

        if self.cur is None:
            self.diagctx.emit(Diagnostics(
                "we do not like to end a string without a pairing \"",
                "L0487",
                Span(start_pos, (self.ln, self.span_cur+1))
            ))
            return None

        self.next_chr()  # consume the "

        pos = Span(start_pos, (self.ln, self.span_cur+1))

        return Token(T_LITERAL, pos, str(string), "string")

    def makeChar(self):

        start = (self.ln, self.span_cur)
        self.next_chr()  # consume the '

        if self.cur is None:
            self.diagctx.emit(Diagnostics(
                "we expect some character after a single quote",
                "L0583",
                Span(start, (self.ln, self.span_cur+1))
            ))
            return None

        result = None
        # if we immidieatly encoundter the closing quote

        if self.cur == '\'':
            self.next_chr()  # consume the ending '

            return Token(
                T_SQUTE,
                Span(start, (self.ln, self.span_cur+1)),
                chr(0),
                "char"
            )

        elif res := self.makeEscapeSequence():
            if res == "error":
                return None

            result = Token(
                T_SQUTE,
                Span(start, (self.ln, self.span_cur+1)),
                res,
                "char"
            )

        else:
            result = Token(
                T_SQUTE,
                Span(start, (self.ln, self.span_cur+1)),
                self.cur,
                "char"
            )

        # common
        self.next_chr()

        if self.cur != '\'':
            self.diagctx.emit(Diagnostics(
                "we expeced one charaacter not a bunch of them",
                "L0937",
                Span(start, (self.ln, self.span_cur+1))
            ))
            return None

        # the single quote
        self.next_chr()

        return result
    # end

    def makeEscapeSequence(self) -> str | None:

        start_pos = (self.ln, self.span_cur)
        result = None

        if self.cur == '\\':
            self.next_chr()

            if self.cur == 'n':
                result = '\n'

            elif self.cur == 't':
                result = '\t'

            elif self.cur == '"':
                result = '\"'

            elif self.cur == "'":
                result = '\''

            elif self.cur == '\\':
                result = '\\'

            self.diagctx.emit(Diagnostics(
                f"invalid escape sequence '\\{self.cur}' is used",
                "L0663",
                Span(start_pos, (self.ln, self.span_cur+1)),
                smsg="remove this"
            ))
            return "error"

        return result

    def makeIdentifier(self):
        iden = ''

        start_pos = (self.ln, self.span_cur)

        while (self.cur is not None and self.cur in ALPHABETS+'_'+NUMBERS):
            iden += self.cur

            self.next_chr()

        pos = Span(start_pos, (self.ln, self.span_cur+1))

        if iden in keywords:
            return Token(T_KEY, pos, str(iden))

        if iden in ("true", "false"):
            return Token(
                T_LITERAL,
                pos,
                iden == "true",
                "bool"
            )

        return Token(T_IDEN, pos, str(iden))
