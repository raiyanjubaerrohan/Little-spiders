from nodes import (
    Node,
    ConstantNode,
    BitNode,
    BitOpNode,
    CompareNode,
    BinOpNode,
    NegNode,
    NotNode,
    StringNode,
    VarFetchNode,
    VarAssignNode,
    VarDeclareNode,
    CallNode,
    BreakNode,
    ContinueNode,
    IfElseBlock,
    DefaultBlock,
    ElseBlock,
    WhileBlock,
    BaseType,
    IntType,
    FloatType,
    PointerType,
    ArrayType,
)

from utils import (
    T_EOS,
    T_IDEN,
    T_KEY,
    T_EQ,
    T_EQS,
    T_NEQ,
    T_LT,
    T_LTE,
    T_GT,
    T_GTE,
    T_EOF,
    T_RPAN1,
    T_LPAN1,
    T_RPAN2,
    T_LPAN2,
    T_RPAN3,
    T_LPAN3,
    T_COLON,
    T_COMMA,
    T_ADD,
    T_SUB,
    T_MUL,
    T_DIV,
    T_MOD,
    T_POISON,
    T_LITERAL,
)

from lexical import Token
from diagnostical import Diagnostics, Span


class Parser:

    def __init__(self, diagctx):
        self.tokens: list[Token] = []
        self.cur_tok = None
        self.cur_pos = 0
        self.EOE = [T_EOS]
        self.indent = 0
        self.diagctx = diagctx
        self.start_pos = None

    def load(self, tokens):
        self.tokens = tokens
        self.cur_pos = -1
        self.cur_tok = None

        return self.next_tok()

    def next_tok(self) -> bool:
        self.cur_pos += 1
        self.cur_tok = (
            self.tokens[self.cur_pos]
            if len(self.tokens) > self.cur_pos
            else T_EOF
        )

        return self.cur_tok == T_EOF

    def expr(self, min_bp=0) -> Node | None:

        if self.cur_tok == T_EOF:
            self.diagctx.emit(Diagnostics(
                "we expect more tokens to complete parsing",
                "P0337",
                self.start_pos
            ))
            return "theend"

        left = self.factor()
        if left is None or left == T_POISON:
            return
        if left == "theend":
            return left

        while self.cur_tok not in self.EOE:

            operand = self.cur_tok
            if operand == T_RPAN1:
                return left
            if operand == T_EOF:
                self.diagctx.emit(Diagnostics(
                    "who the hell does not put an operand or "
                    "end of expression after a factor?",
                    "P0604",
                    left.span
                ))
                return "theend"

            lbp, rbp = self.get_binding_power(operand)
            if lbp == rbp:
                return None
            if lbp < min_bp:
                break

            if self.next_tok():
                self.diagctx.emit(Diagnostics(
                    "the parser is expecting more tokens to build a tree",
                    "P0337",
                    left.span + operand.pos
                ))
                return "theend"

            right = self.expr(rbp)
            if right is None or right == T_POISON:
                return
            if right == "theend":
                return right

            if lbp in (7, 9):
                left = BinOpNode(operand, left, right, left.span+right.span)
            elif lbp == 5:
                left = CompareNode(operand, left, right, left.span+right.span)
            elif lbp == 3:
                left = BitOpNode(
                    operand.value,
                    left, right,
                    left.span + right.span
                )
            elif lbp == 2:
                if isinstance(left, VarFetchNode):
                    left = VarAssignNode(
                        left.value,
                        right,
                        left.span + right.span
                    )
                else:
                    self.diagctx.emit(Diagnostics(
                        "we expect an identifier at the left of " +
                        "an assignment operator but we got this",
                        "P0689",
                        left.span
                    ))
            else:
                self.diagctx.emit(Diagnostics(
                    ": internal error: no operand type matched the list",
                    "E0489",
                    operand.pos
                ))
                return

            # I have covered all the cases
            # there should not be another case left
        return left

    def parse_prefix(self):
        layers = []
        pre_start_pos = self.start_pos


    def factor(self) -> Node | str:

        layers: list[tuple[Node, int | Span]] = []
        pre_start_pos = self.start_pos

        while True:
            self.start_pos = self.cur_tok.pos

            if self.cur_tok.type in (T_ADD, T_SUB):

                if self.cur_tok == T_SUB:
                    layers.append((NegNode, self.start_pos))
                # there is not need for PosNode,
                # it is not required

                if self.next_tok():
                    self.diagctx.emit(Diagnostics(
                        "the parser is expecting more tokens to build a tree",
                        "P0337",
                        self.start_pos
                    ))
                    return "theend"

            elif self.cur_tok.value == "not" and self.cur_tok == T_KEY:

                layers.append((NotNode, self.start_pos))

                if self.next_tok():
                    self.diagctx.emit(Diagnostics(
                        "the parser is expecting more tokens to build a tree",
                        "P0337",
                        self.start_pos
                    ))
                    return "theend"

            elif self.cur_tok.typer in (
                "int",
                "float",
                "char",
                "string",
                    "bool"):

                res = self.parse_literals()
                if res == "theend":
                    return res

                layers.append((res, 0))
                break

            elif self.cur_tok == T_IDEN:
                iden = self.cur_tok

                if self.next_tok():
                    self.diagctx.emit(Diagnostics(
                        "the parser is expecting more tokens to build a tree",
                        "P0337",
                        iden.pos
                    ))
                    return "theend"

                if self.cur_tok == T_LPAN1:
                    layers.append((self.parse_call(iden.value), 0))
                else:
                    layers.append((VarFetchNode(iden.value, iden.pos), 0))

                # a leaf node, so breaking the loop
                break

            elif self.cur_tok == T_LPAN1:

                res = self.parse_since_lpan1()
                if res is None or res in (T_POISON, "theend"):
                    return res

                layers.append((res, 0))

                # a leaf node, so breaking the loop
                break

            else:
                self.diagctx.emit(Diagnostics(
                    f"unknown prefix or operand {self.cur_tok}!",
                    "P0503",
                    self.cur_tok.pos
                ))
                self.start_pos = pre_start_pos
                return None

        # now, rebuilding the tree

        idx = len(layers) - 1  # the last index
        result = layers[idx][0]  # the last one, the result
        idx -= 1

        while idx >= 0:
            result = layers[idx][0](result, layers[idx][1] + result.span)
            # wrap itself
            idx -= 1

        # restoring
        self.start_pos = pre_start_pos

        return result

    def parse_since_lpan1(self):

        last_pos = self.cur_tok.pos
        if self.next_tok():
            self.diagctx.emit(Diagnostics(
                "the parser is expecting more tokens to build a tree",
                "P0337",
                self.start_pos + last_pos
            ))
            return "theend"

        res = self.expr()
        if res == "theend":
            return res

        if self.cur_tok == T_RPAN1:
            end_pos = self.cur_tok.pos

            if self.next_tok():
                self.diagctx.emit(Diagnostics(
                    f"we expected at least one of {self.EOE} "
                    "to end this expression",
                    "P0334",
                    self.start_pos + end_pos
                ))
                return "theend"

            return res

        self.diagctx.emit(Diagnostics(
            "found not closing parenthisis!",
            "P0459",
            self.start_pos + self.cur_tok.pos
        ))

    def parse_literals(self) -> Node | str | None:
        # this function is forbidden to call self.factor or self.expr

        result = None

        if self.cur_tok.typer in ("int", "float"):
            result = ConstantNode(
                self.cur_tok.value,
                self.cur_tok.pos,
                self.cur_tok.typer
            )

        elif self.cur_tok.typer == "char":
            result = ConstantNode(
                ord(self.cur_tok.value),
                self.cur_tok.pos,
                self.cur_tok.typer
            )

        elif self.cur_tok.typer == "string":
            result = StringNode(self.cur_tok.value, self.cur_tok.pos)

        elif self.cur_tok.typer == "bool":
            result = BitNode(self.cur_tok.value, self.cur_tok.pos)

        # there is no else because the call path is already fitered

        if self.next_tok():
            self.diagctx.emit(Diagnostics(
                "the parser is expecting more tokens to build a tree",
                "P0337",
                self.start_pos + result.span
            ))
            return "theend"

        return result

    def get_binding_power(self, op) -> tuple[int, int]:

        if op.type in (T_ADD, T_SUB):
            return 7, 8

        if op.type in (T_MUL, T_DIV, T_MOD):
            return 9, 10

        if op.value in ("and", "or") and op == T_KEY:
            return 3, 4

        if op.type in (
            T_NEQ, T_EQS,
            T_LT, T_LTE,
            T_GT, T_GTE
                ):
            return 5, 6

        if op == T_EQ:
            return 2, 1

        self.diagctx.emit(Diagnostics(
            f"invalid operand {op}",
            "P0568",
            op.pos,
            smsg="repleca this with a better one"
        ))

        return 0, 0

    def parse_types(self) -> BaseType | str:
        result = None
        statement_start = self.start_pos
        self.start_pos = self.cur_tok.pos

        if self.cur_tok == T_EOF:
            self.diagctx.emit(Diagnostics(
                "we exect some types after a colon",
                "P0179",
                statement_start,
                _help="give it a type like 'int'"
            ))
            return "theend"

        while self.cur_tok not in self.EOE:

            if self.cur_tok.value == "int":

                result = self.base_type_helper(
                    IntType(32, self.cur_tok.pos),
                    result is None,
                    statement_start
                )
                if result == T_POISON:
                    self.start_pos = statement_start
                    return T_POISON

            elif self.cur_tok.value == "char":

                result = self.base_type_helper(
                    IntType(8, self.cur_tok.pos),
                    result is None,
                    statement_start
                )
                if result == T_POISON:
                    self.start_pos = statement_start
                    return T_POISON

            elif self.cur_tok.value == "short":

                result = self.base_type_helper(
                    IntType(16, self.cur_tok.pos),
                    result is None,
                    statement_start
                )
                if result == T_POISON:
                    self.start_pos = statement_start
                    return T_POISON

            elif self.cur_tok.value == "bool":

                result = self.base_type_helper(
                    IntType(1, self.cur_tok.pos),
                    result is None,
                    statement_start
                )
                if result == T_POISON:
                    self.start_pos = statement_start
                    return T_POISON

            elif self.cur_tok.value == "long":
                result = self.base_type_helper(
                    IntType(64, self.cur_tok.pos),
                    result is None,
                    statement_start
                )
                if result == T_POISON:
                    self.start_pos = statement_start
                    return T_POISON

            elif self.cur_tok.value == "float":

                result = self.base_type_helper(
                    FloatType(32, self.cur_tok.pos),
                    result is None,
                    statement_start
                )
                if result == T_POISON:
                    self.start_pos = statement_start
                    return T_POISON

            elif self.cur_tok.value == "double":

                result = self.base_type_helper(
                    FloatType(64, self.cur_tok.pos),
                    result is None,
                    statement_start
                )
                if result == T_POISON:
                    self.start_pos = statement_start
                    return T_POISON

            elif self.cur_tok.value == "ptr":

                if result is not None:
                    result = PointerType(
                        result,
                        result.span + self.cur_tok.pos
                    )
                else:
                    self.diagctx.emit(Diagnostics(
                        "we can not put a modifier at the start",
                        "P0807",
                        self.cur_tok.pos,
                        _help="try putting int or other base type before it"
                    ))
                    self.start_pos = statement_start
                    return T_POISON

                last_pos = self.cur_tok.pos
                if self.next_tok():
                    self.diagctx.emit(Diagnostics(
                        "we expected at least a semicolon "
                        "to end this expression",
                        "P0334",
                        statement_start + last_pos
                    ))
                    self.start_pos = statement_start
                    return "theend"

            # other derived types or structure or enums
            # will be checked here

            elif self.cur_tok == T_LPAN3:
                result = self.parse_array_type(result, statement_start)
                if result == T_POISON:
                    self.start_pos = statement_start
                    return T_POISON

            # return error if there is nothing left
            else:
                self.diagctx.emit(Diagnostics(
                    "we can not parse undeclared types or symbols here",
                    "P0106",
                    self.start_pos,
                    _help="check your speeling"
                ))
                self.start_pos = statement_start
                return T_POISON

        if result is None:
            self.diagctx.emit(Diagnostics(
                "we have to types to parse, you may forget " +
                "to mention the type",
                "P0509",
                statement_start,
                smsg="here",
                _help="add some types after colon"
            ))
            return T_POISON

        return result

    def parse_array_type(self, result, statement_start):

        last_pos = self.cur_tok.pos
        if self.next_tok():
            self.diagctx.emit(Diagnostics(
                "we expected at least a ] to close the array length "
                "expression and then a semicolon to end this whole expression",
                "P0337",
                statement_start + last_pos
            ))
            return "theend"

        if self.cur_tok == T_RPAN3:
            last_pos2 = self.cur_tok.pos
            if self.next_tok():
                self.diagctx.emit(Diagnostics(
                    "we expected at least a semicolon to end this expression",
                    "P0334",
                    statement_start + last_pos2
                ))
                return "theend"

            return (
                ArrayType(result, 0, last_pos+last_pos2)
                if result is not None else T_POISON
            )

        if err := self.expect(T_LITERAL, isType=True):
            self.diagctx.emit(err)
            return T_POISON

        if self.cur_tok.typer == "int" and self.cur_tok.value > 0:
            count = self.cur_tok.value
            self.next_tok()

        elif self.cur_tok.typer == "char":
            count = ord(self.cur_tok.value)
            self.next_tok()

        else:
            self.diagctx.emit(Diagnostics(
                "we expect a non zero constant as length",
                "P0499",
                self.start_pos+self.cur_tok.pos
            ))
            return T_POISON

        if self.cur_tok != T_RPAN3:
            self.diagctx.emit(Diagnostics(
                "we expectd to have a ] after a number, but we got this",
                "P0555",
                self.cur_tok.pos
            ))
            return T_POISON

        last_pos = self.cur_tok.pos
        if self.next_tok():
            self.diagctx.emit(Diagnostics(
                "we expected more tokens to parse a tree",
                "P0337",
                statement_start + last_pos
            ))
            return "theend"

        if result is not None:
            result = ArrayType(result, count, result.span+last_pos)
        else:
            self.diagctx.emit(Diagnostics(
                "we can not put a modifier at the start",
                "P0807",
                self.cur_tok.pos,
                _help="try putting int or other base type before it"
            ))
            return T_POISON

        return result

    def base_type_helper(self, base, is_res: bool, stmt_start):

        # base is a instance of FloatType or IntType
        # first the negative thing
        if not is_res:
            self.diagctx.emit(Diagnostics(
                "what are you planing for? we can not put "
                f"'{self.cur_tok.value}' after a modifier",
                "P0803",
                self.start_pos + self.cur_tok.pos,
                smsg=f"put '{self.cur_tok.pos}' at the beginning"
            ))
            return T_POISON

        last_pos = self.cur_tok.pos
        if self.next_tok():
            self.diagctx.emit(Diagnostics(
                "we expected at least a semicolon to end this expression",
                "P0334",
                stmt_start + last_pos
            ))
            return "theend"

        return base

    def expect(self, *v, isType=True) -> Diagnostics | None:

        if self.cur_tok == T_EOF:
            return Diagnostics(
                f"expected one of this {list(v)} but got at the end",
                "P0278",
                self.start_pos
            )

        if isType:
            if self.cur_tok.type not in v:
                return Diagnostics(
                    f"expected the type of {self.cur_tok} as one of this:"
                    f"{list(v)}, but got {self.cur_tok.type}",
                    "P0207",
                    self.cur_tok.pos,
                    smsg="replace it"
                )
        else:
            if self.cur_tok.value not in v:
                return Diagnostics(
                    f"expected the value of {self.cur_tok} as one of this:"
                    f"{list(v)}, but got {self.cur_tok.value}",
                    "P0208",
                    self.cur_tok.pos,
                    smsg="replace it"
                )

        return None

    def parse_var(self) -> VarDeclareNode | str:

        if self.next_tok():
            self.diagctx.emit(Diagnostics(
                "the parser is expecting more tokens to build a tree",
                "P0337",
                self.start_pos
            ))
            return "theend"

        if err := self.expect(T_IDEN):
            self.diagctx.emit(err)
            return T_POISON

        var_name = self.cur_tok
        var_type = 0
        var_expr = 0

        if self.next_tok():
            self.diagctx.emit(Diagnostics(
                "the parser is excepting more tokens to build a tree",
                "P0337",
                self.start_pos + var_name.pos
            ))
            return "theend"

        if self.cur_tok == T_COLON:
            last_pos = self.cur_tok.pos

            if self.next_tok():
                self.diagctx.emit(Diagnostics(
                    "the parser is excepting more tokens to build a tree",
                    "P0337",
                    self.start_pos + last_pos
                ))
                return "theend"

            pre_eoe = self.EOE
            self.EOE = [T_EOS, T_EQ]

            var_type = self.parse_types()
            if var_type == T_POISON:
                return T_POISON

            self.EOE = pre_eoe

        if self.cur_tok == T_EQ:
            last_pos = self.cur_tok.pos
            if self.next_tok():
                self.diagctx.emit(Diagnostics(
                    "the parser is excepting more tokens to build a tree",
                    "P0337",
                    self.start_pos + last_pos
                ))
                return "theend"

            var_expr = self.expr()
            if var_expr is None:
                return T_POISON
            if var_expr == 'theend':
                return var_expr

        if err := self.expect(T_EOS):
            self.diagctx.emit(err)
            return T_POISON

        last_pos = self.cur_tok.pos

        _ = self.next_tok()  # consume EOS

        if (not var_expr) and (not var_type):
            self.diagctx.emit(Diagnostics(
                "expected a expression or a type hint to guess the type, "
                "but none are given",
                "P0910",
                var_name.pos,
                _help="add a colon then a type or a equal"
                "sign then a expression"
            ))
            return T_POISON

        # adjust expr
        # if there is no type and variable type is a primitive one
        if var_expr == 0 and isinstance(var_type, (IntType, FloatType)):
            var_expr = ConstantNode(0, self.start_pos + last_pos)

        return VarDeclareNode(
            var_name.value,
            self.start_pos + last_pos,
            var_type if var_type else None,
            var_expr if var_expr else None
        )

    def parse_if(self) -> IfElseBlock | str:

        if self.next_tok():
            self.diagctx.emit(Diagnostics(
                "the parser is expecting a condition after if keyword",
                "P0482",
                self.start_pos
            ))
            return "theend"

        # adjusting the end point of expr
        pre_eoe = self.EOE
        self.EOE = [T_LPAN2]

        cond_expr = self.expr()
        if cond_expr is None:
            self.EOE = pre_eoe
            cond_expr = T_POISON
        elif cond_expr == 'theend':
            return cond_expr

        # adjusting the cond_expr
        if isinstance(cond_expr, (BinOpNode, ConstantNode, VarFetchNode)):
            cond_expr = CompareNode(
                T_EQS,
                cond_expr,
                ConstantNode(0, cond_expr.span),
                cond_expr.span
            )

        self.EOE = pre_eoe  # back to previous

        pre_start_pos = self.start_pos
        self.start_pos = self.cur_tok.pos

        block = self.parse_block()
        if block in ("theend", T_POISON):
            self.start_pos = pre_start_pos
            return block

        current_block = IfElseBlock(
            cond_expr,
            block.body,
            DefaultBlock(),
            pre_start_pos + block.span
        )

        if self.cur_tok == T_EOF:
            return current_block

        # branch checking
        if self.cur_tok.value == "elif":
            res = self.parse_if()

        elif self.cur_tok.value == "else":
            res = self.parse_else()

        else:
            return current_block

        if res == "theend":
            return res

        # returning with res
        current_block.else_block = res
        current_block.span += res.span

        return current_block

    def parse_else(self) -> ElseBlock | str:

        if self.next_tok():  # consume else key
            self.diagctx.emit(Diagnostics(
                "the parser is excepting more tokens to build a tree",
                "P0337",
                self.start_pos
            ))
            return "theend"

        pre_start_pos = self.start_pos
        self.start_pos = self.cur_tok.pos

        block = self.parse_block()
        if block in ("theend", T_POISON):
            self.start_pos = pre_start_pos
            return block

        self.start_pos = pre_start_pos

        return ElseBlock(
            block.body,
            self.start_pos + block.span
        )

    def parse_while(self) -> WhileBlock | str:

        # consume the while
        if self.next_tok():
            self.diagctx.emit(Diagnostics(
                "the parser is expecting a condition after while keyword",
                "P0482",
                self.start_pos
            ))
            return "theend"

        # parse the condition
        pre_eoe = self.EOE
        self.EOE = [T_LPAN2]

        cond_expr = self.expr()
        if cond_expr is None:
            self.EOE = pre_eoe
            cond_expr = T_POISON
        if cond_expr == "theend":
            return cond_expr

        # adjust the condition node
        if isinstance(cond_expr, (BinOpNode, ConstantNode, VarFetchNode)):
            cond_expr = CompareNode(
                T_GT,
                cond_expr,
                ConstantNode(0, cond_expr.span),
                cond_expr.span
            )

        self.EOE = pre_eoe  # restoring

        pre_start_pos = self.start_pos
        self.start_pos = self.cur_tok.pos

        block = self.parse_block()
        if block in ("theend", T_POISON):
            self.start_pos = pre_start_pos
            return block

        # restore
        self.start_pos = pre_start_pos

        wb = WhileBlock(
            cond_expr,
            block.body,
            DefaultBlock(),
            self.start_pos + block.span
        )

        # if it is not the end
        if self.cur_tok == T_EOF:
            return wb

        # brance checking
        if self.cur_tok.value == "elif":
            res = self.parse_if()

        elif self.cur_tok.value == "else":
            res = self.parse_else()

        else:
            return wb

        if res == "theend":
            return res

        wb.else_block = res
        wb.span += res.span

        return wb

    def parse_call(self, iden) -> CallNode | str:

        err_msg = (
            "the parser is expecting more tokens to "
            + "complete parsing the call expr"
        )

        if self.next_tok():
            self.diagctx.emit(Diagnostics(
                err_msg,
                "P0749",
                self.start_pos
            ))
            return "theend"

        # preserve the eoe and assign new one
        pre_eoe = self.EOE
        self.EOE = [T_RPAN1, T_COMMA]

        params = []
        if self.cur_tok == T_RPAN1:
            last_pos = self.cur_tok.pos
            if self.next_tok():
                self.diagctx.emit(Diagnostics(
                    "we expect at least a semicolon to end this expression",
                    "P0334",
                    self.start_pos + last_pos
                ))
                return "theend"

            return CallNode(iden, [], self.start_pos + last_pos)

        while True:
            # error check for looping
            if self.cur_tok == T_RPAN1:
                self.diagctx.emit(Diagnostics(
                    "we expect one more expression "
                    "after comma but you have forgotten "
                    "to put an expression after comma "
                    "inside a function call",
                    "P0726",
                    self.start_pos + self.cur_tok.pos
                ))
                return T_POISON

            res = self.expr()
            if res is None:
                res = T_POISON
            elif res == "theend":
                return res

            params.append(res)

            if self.cur_tok == T_RPAN1:
                break

            if self.cur_tok == T_COMMA:
                last_pos = self.cur_tok.pos

                if self.next_tok():
                    self.diagctx.emit(Diagnostics(
                        "we expected an expression after comma "
                        "then a closing parenthisis",
                        "P0159",
                        self.start_pos + last_pos
                    ))
                    return "theend"
            # else
        # end while

        if err := self.expect(T_RPAN1, isType=True):
            self.diagctx.emit(err)
            self.EOE = pre_eoe
            return T_POISON

        last_pos = self.cur_tok.pos
        # restoring eoe
        self.EOE = pre_eoe

        if self.next_tok():
            self.diagctx.emit(Diagnostics(
                "we expected at least a closing "
                "parentthisis to end this expression",
                "P0356",
                self.start_pos + last_pos
            ))
            return "theend"

        return CallNode(iden, params, self.start_pos + self.cur_tok.pos)

    def parse_block(self) -> DefaultBlock | str:

        if self.expect(T_LPAN2, isType=True):
            self.diagctx.emit(Diagnostics(
                "we expect a { at the beginning of a block",
                "P0935",
                self.cur_tok.pos
            ))
            return T_POISON

        last_pos = self.cur_tok.pos

        if self.next_tok():
            self.diagctx.emit(Diagnostics(
                "we expect a } at the end of a block but none were given",
                "P0935",
                self.start_pos + last_pos
            ))
            return "theend"

        nodes = []
        pre_start_pos = self.start_pos

        while self.cur_tok != T_RPAN2:

            res = self.parse()
            if res == "theend":
                self.diagctx.emit(Diagnostics(
                    "you must have foeget to put a } at the end of a block",
                    "P0935",
                    pre_start_pos + self.tokens[self.cur_pos-1].pos
                ))
                return "theend"

            nodes.append(res)

        self.start_pos = pre_start_pos
        last_pos = self.cur_tok.pos
        _ = self.next_tok()

        return DefaultBlock(
            body=nodes,
            span=self.start_pos+last_pos
        )

    def expect_eos(self, node):

        if self.next_tok():
            self.diagctx.emit(Diagnostics(
                "we expected at least one semicolon to continue",
                "P0395",
                self.start_pos
            ))
            return "theend"

        if err := self.expect(T_EOS, isType=True):
            self.diagctx.emit(err)
            return T_POISON

        if self.next_tok():
            self.diagctx.emit(Diagnostics(
                "we expect more tokens to continue parsing",
                "P0337",
                self.start_pos
            ))
            return "theend"

        return node

    def parse(self) -> DefaultBlock | Node | None:

        if self.cur_tok == T_EOF:
            return "theend"

        self.start_pos = self.cur_tok.pos

        # the variable declaration part
        if self.cur_tok.value == "let":
            return self.parse_var()

        # if block entry point
        if self.cur_tok.value == "if":
            return self.parse_if()

        if self.cur_tok.value == "while":
            return self.parse_while()

        if self.cur_tok.value == "continue":
            return self.expect_eos(ContinueNode(self.cur_tok.pos))

        if self.cur_tok.value == "break":
            return self.expect_eos(BreakNode(self.cur_tok.pos))

        # calling entry
        if self.cur_tok == T_IDEN:

            iden_name = self.cur_tok
            next_tok = (
                self.tokens[self.cur_pos+1]
                if len(self.tokens) > self.cur_pos+1
                else None)

            if next_tok is None:
                self.diagctx.emit(Diagnostics(
                    "we expect a semicolon at the end"
                    "of an expression",
                    "P0537",
                    iden_name.pos
                ))
                return "theend"

            # we are advancing only when there is a '(' after a iden
            if next_tok == T_LPAN1:
                _ = self.next_tok()
                res = self.parse_call(iden_name.value)

                if err := self.expect(T_EOS, isType=True):
                    self.diagctx.emit(err)
                    return T_POISON

                _ = self.next_tok()
                return res

        # return unknown things as expression
        res = self.expr()
        if res in ("theend", T_POISON):
            return res

        if err := self.expect(T_EOS, isType=True):
            self.diagctx.emit(err)
            return T_POISON

        _ = self.next_tok()

        return res

    # end function
# end class
