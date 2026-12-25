from nodes import (
    Node,
    VarAssignNode,
    VarDeclareNode,
    VarFetchNode,
    BinOpNode,
    BitOpNode,
    CompareNode,
    ConstantNode,
    BitNode,
    NegNode,
    NotNode,
    StringNode,
    BreakNode,
    ContinueNode,
    IfElseBlock,
    WhileBlock,
    ElseBlock,
    CallNode,
    DefaultBlock,
    CastIntToFlo,
    CastFloToInt,
    CastIntHigh,
    CastIntLow,
    CastFloHigh,
    CastFloLow,
    # BaseType,
    IntType,
    FloatType,
    PointerType,
    # ArrayType,
)

from diagnostical import Diagnostics
from utils import T_POISON, Container

type_casting = {
    "float64": {
        "float32": CastFloHigh,
        "int64": CastIntToFlo,
        "int32": CastIntToFlo,
        "int16": CastIntToFlo,
        "int8": CastIntToFlo,
        "int1": CastIntToFlo
    },

    "float32": {
        "float64": CastFloLow,
        "int64": CastIntToFlo,
        "int32": CastIntToFlo,
        "int16": CastIntToFlo,
        "int8": CastIntToFlo,
        "int1": CastIntToFlo
    },

    "int64": {
        "float64": CastFloToInt,
        "float32": CastFloToInt,
        "int32": CastIntHigh,
        "int16": CastIntHigh,
        "int8": CastIntHigh,
        "int1": CastIntHigh
    },

    "int32": {
        "float64": CastFloToInt,
        "float32": CastFloToInt,
        "int64": CastIntLow,
        "int16": CastIntHigh,
        "int8": CastIntHigh,
        "int1": CastIntHigh
    },

    "int16": {
        "float64": CastFloToInt,
        "float32": CastFloToInt,
        "int64": CastIntLow,
        "int32": CastIntLow,
        "int8": CastIntHigh,
        "int1": CastIntHigh
    },

    "int8": {
        "float64": CastFloToInt,
        "float32": CastFloToInt,
        "int64": CastIntLow,
        "int32": CastIntLow,
        "int16": CastIntLow,
        "int1": CastIntHigh
    }
}


class Symanticizer:

    def __init__(self, diagctx):
        self.cur_node = None
        self.exp_type = None
        self.diagctx = diagctx

    def load(self, ast) -> None:
        self.cur_node = ast

    def simanticize_varDecNode(self) -> VarDeclareNode | str:
        varDec = self.cur_node

        if varDec.expr is not None:
            expr = self.simanticize()
            if expr == T_POISON:
                return T_POISON

            self.cur_node = varDec
            comp_res = self.make_compatible(expr)
            if comp_res == T_POISON:
                return T_POISON

            # return a fresh one
            newVarDec = VarDeclareNode(
                varDec.value,
                varDec.span,
                comp_res.sp_type,
                comp_res
            )

            newVarDec.value.sp_type = comp_res.sp_type

        else:
            newVarDec = VarDeclareNode(
                varDec.value,
                varDec.span,
                varDec.sp_type,
                varDec.expr
            )

        return newVarDec

    def simanticize_varAssNode(self) -> VarAssignNode | str:

        node = self.cur_node

        # first of all we should assign it's sp type
        node.sp_type = node.value.sp_type

        self.cur_node = node.expr
        expr = self.simanticize()
        if expr == T_POISON:
            return T_POISON

        self.cur_node = node
        comp_res = self.make_compatible(expr)
        if comp_res == T_POISON:
            return T_POISON

        # I do not need the right type,
        # because I have one in
        # node.value.sp_type

        varAss = VarAssignNode(node.value, comp_res, node.span)
        varAss.sp_type = comp_res.sp_type

        return varAss

    def simanticize_opNode(self) -> BinOpNode | BitOpNode | str:

        tree = self.cur_node
        optype = type(tree)  # I am using some python hacks

        # lhs
        self.cur_node = tree.lhs
        res_lhs = self.simanticize()
        if res_lhs == T_POISON:
            return T_POISON

        if res_lhs.sp_type == "int8 ptr":
            self.diagctx.emit(Diagnostics(
                "we can not do any operation with strings, but you have "
                "somehow put a operation after it.",
                "S0389",
                tree.span,
                smsg="remove this string with another data type"
            ))
            return T_POISON

        # rhs
        self.cur_node = tree.rhs
        res_rhs = self.simanticize()
        if res_rhs == T_POISON:
            return T_POISON

        if res_rhs.sp_type == "int8 ptr":
            self.diagctx.emit(Diagnostics(
                "we can not do any operation with strings, but you have "
                "somehow put a operation before it.",
                "S0389",
                tree.span,
                smsg="remove this string with another data type"
            ))
            return T_POISON

        ty_lhs, ty_rhs = self.align_type(res_lhs, res_rhs)

        opNode = optype(tree.value, ty_lhs, ty_rhs, tree.span)
        opNode.sp_type = ty_lhs.sp_type  # or ty_rhs

        return opNode

    def simanticize_compareNode(self):
        tree = self.cur_node

        # lhs
        self.cur_node = tree.lhs
        res_lhs = self.simanticize()
        if res_lhs == T_POISON:
            return T_POISON

        # rhs
        self.cur_node = tree.rhs
        res_rhs = self.simanticize()
        if res_rhs == T_POISON:
            return T_POISON

        ty_lhs, ty_rhs = self.align_type(res_lhs, res_rhs)

        cmpNode = CompareNode(tree.value, ty_lhs, ty_rhs, tree.span)

        cmpNode.sp_type = IntType(1, tree.span)
        cmpNode.mean_type = ty_lhs.sp_type

        return cmpNode

    def simanticize(self) -> Node | str:

        if self.cur_node == T_POISON:
            return T_POISON

        if isinstance(self.cur_node, VarDeclareNode):
            return self.simanticize_varDecNode()

        if isinstance(self.cur_node, VarAssignNode):
            return self.simanticize_varAssNode()

        if isinstance(self.cur_node, (BinOpNode, BitOpNode)):
            return self.simanticize_opNode()

        if isinstance(self.cur_node, CompareNode):
            return self.simanticize_compareNode()

        if isinstance(self.cur_node, (ConstantNode, BitNode, StringNode)):
            res_type = self.get_currect_type()
            if res_type == T_POISON:
                return T_POISON

            self.cur_node.sp_type = res_type
            return self.cur_node

        if isinstance(self.cur_node, VarFetchNode):
            self.cur_node.sp_type = self.cur_node.value.sp_type

            # we are assinging the previously calculted
            # type in the current type
            # and we are also setting the self.exp_type

            return self.cur_node

        if isinstance(self.cur_node, (NegNode, NotNode)):
            node = self.cur_node

            self.cur_node = node.value
            res_node = self.simanticize()
            if res_node == T_POISON:
                return T_POISON

            # new node, fresh one
            newNode = type(node)(res_node, node.span)
            newNode.sp_type = res_node.sp_type

            return newNode

        if isinstance(self.cur_node, CallNode):
            return self.simanticize_callNode()

        if isinstance(self.cur_node, (BreakNode, ContinueNode)):
            return self.cur_node

        if isinstance(self.cur_node, IfElseBlock):
            return self.simanticize_if_elseBlock()

        if isinstance(self.cur_node, ElseBlock):
            return self.simanticize_elseBlock()

        if isinstance(self.cur_node, WhileBlock):
            return self.simanticize_whileBlock()

        if isinstance(self.cur_node, DefaultBlock):
            return self.cur_node

        else:
            self.diagctx.emit(Diagnostics(
                "internal error: {type(self.cur_node)} did not "
                "match any type of the list",
                "E0003",
                self.cur_node.span,
                _help="if you are developer, please check it yourself."
            ))

        return T_POISON

    def get_currect_type(self):

        match self.cur_node.sp_type:
            case "int":
                if self.cur_node.value <= 2**32:
                    return IntType(32, self.cur_node.span)
                return IntType(64, self.cur_node.span)
            case "char":
                return IntType(8, self.cur_node.span)
            case "bool":
                return IntType(1, self.cur_node.span)
            case "float":
                if self.cur_node.value <= 65536.0000152:
                    return FloatType(32, self.cur_node.span)
                return FloatType(64, self.cur_node.span)
            case "string":
                return PointerType(
                    IntType(8, self.cur_node.span),
                    self.cur_node.span
                )

        # the interpreter only comes here if nothing matched
        self.diagctx.emit(Diagnostics(
            f": internal error: no type matched {self.cur_node.sp_type}",
            "S0209",
            self.cur_node.span
        ))
        return T_POISON

    def simanticize_call_nvar_args(self) -> CallNode | str:
        node = self.cur_node

        actual_params = len(node.params)
        expected_params = len(node.sp_type["params_type"])

        if actual_params != expected_params:
            self.diagctx.emit(Diagnostics(
                f"the function {node.name} takes {expected_params} arg(s)"
                f"but you have passed {actual_params} arg(s)",
                "S0579",
                node.span
            ))
            return T_POISON

        # else actual_params == expected_params
        typed_params = []
        for n in range(actual_params):  # or e_params

            self.cur_node = node.params[n]
            res = self.simanticize()
            if res == T_POISON:
                return T_POISON

            self.cur_node = node.params[n]
            comp_res = self.make_compatible(res)

            typed_params.append(comp_res)

        callNode = CallNode(node.value, typed_params, node.span)
        callNode.sp_type = node.sp_type["ret_type"]

        return callNode

    def simanticize_call_var_args(self):
        node = self.cur_node
        actual_params = len(node.params)
        expected_params = len(node.sp_type["params_type"])

        if actual_params < expected_params:  # the opposite case
            self.diagctx.emit(Diagnostics(
                f"the function {node.name} takes {expected_params} arg(s)"
                f"but you have passed {actual_params} arg(s)",
                "S0579",
                node.span
            ))
            return T_POISON

        typed_params = []
        n = 0

        while n < expected_params:
            self.cur_node = node.params[n]
            # simanticize
            res = self.simanticize()
            if res == T_POISON:
                return T_POISON

            # make compatible
            self.cur_node = node.params[n]
            comp_res = self.make_compatible(res)

            typed_params.append(comp_res)
            n += 1

        while n < actual_params:
            self.cur_node = node.params[n]

            # simanticize
            res = self.simanticize()
            if res == T_POISON:
                return T_POISON
            # we don't need the current type
            # because we have it
            typed_params.append(res)
            n += 1

        callNode = CallNode(node.value, typed_params, node.span)
        callNode.sp_type = node.sp_type["ret_type"]

        return callNode

    def simanticize_callNode(self) -> CallNode | str:
        # for the params
        # if there is no virtual args
        if not self.cur_node.sp_type["var_arg"]:
            return self.simanticize_call_nvar_args()

        # else
        return self.simanticize_call_var_args()

    def simanticize_if_elseBlock(self) -> IfElseBlock | str:

        if_block = self.cur_node

        # the condition
        self.cur_node = if_block.cond
        res_cond = self.simanticize()
        if res_cond == T_POISON:
            return T_POISON

        # the body
        stmts = []

        for stmt in if_block.body:
            self.cur_node = stmt
            res = self.simanticize()
            if res == T_POISON:
                return T_POISON

            stmts.append(res)

        # the else block
        self.cur_node = if_block.else_block
        res_else_block = None

        if isinstance(self.cur_node, IfElseBlock):
            res_else_block = self.simanticize_if_elseBlock()

        elif isinstance(self.cur_node, ElseBlock):
            res_else_block = self.simanticize_elseBlock()

        elif isinstance(self.cur_node, DefaultBlock):
            return IfElseBlock(res_cond, stmts, self.cur_node, if_block.span)

        else:
            self.diagctx.emit(Diagnostics(
                f": internal error : somehow we got the type {type(self.cur_node)}"
                " where we are expecting IfElseBlock or ElseBlock",
                "E0305",
                if_block.span,
                _help="report the error"
            ))

        if res_else_block == T_POISON:
            return T_POISON

        return IfElseBlock(res_cond, stmts, res_else_block, if_block.span)

    def simanticize_whileBlock(self) -> WhileBlock | str:

        while_block = self.cur_node

        # the condition
        self.cur_node = while_block.cond
        res_cond = self.simanticize()
        if res_cond == T_POISON:
            return T_POISON

        # the body
        stmts = []
        for stmt in while_block.body:
            self.cur_node = stmt
            res = self.simanticize()
            stmts.append(res)

        # the else block
        self.cur_node = while_block.else_block
        if isinstance(self.cur_node, IfElseBlock):
            res_else_block = self.simanticize_if_elseBlock()

        elif isinstance(self.cur_node, ElseBlock):
            res_else_block = self.simanticize_elseBlock()

        elif isinstance(self.cur_node, DefaultBlock):
            return WhileBlock(res_cond, stmts, self.cur_node, while_block.span)

        else:
            self.diagctx.emit(Diagnostics(
                f": internal error : somehow we got the type {type(self.cur_node)}"
                " where we are expecting IfElseBlock or ElseBlock",
                "E0305",
                while_block.span,
                _help="report the error"
            ))
            return T_POISON

        if res_else_block == T_POISON:
            return T_POISON

        return WhileBlock(res_cond, stmts, res_else_block, while_block.span)

    def simanticize_elseBlock(self) -> ElseBlock:

        else_block = self.cur_node

        stmts = []

        for stm in else_block.body:
            self.cur_node = stm
            res = self.simanticize()
            stmts.append(res)

        return ElseBlock(stmts, else_block.span)

    def align_type(self, lhs, rhs) -> tuple[Node, Node]:

        if "float64" in Container(lhs.sp_type, rhs.sp_type):
            # means lhs or rhs is "double"

            temp = self.cur_node
            # temporary var to store the current node

            self.cur_node = lhs  # for passing in select_type
            lhs = self.select_type(
                FloatType(64, lhs.span),
                "float64",
                **type_casting["float64"]
            )
            if lhs == T_POISON:
                return T_POISON

            self.cur_node = rhs
            rhs = self.select_type(
                FloatType(64, rhs.span),
                "float64",
                **type_casting["float64"]
            )
            if rhs == T_POISON:
                return T_POISON

            # at very end reassign the current node to be currect
            self.cur_node = temp
            return lhs, rhs

        if "float32" in Container(lhs.sp_type, rhs.sp_type):

            # same as upper check
            temp = self.cur_node

            self.cur_node = lhs
            lhs = self.select_type(
                FloatType(32, lhs.span),
                "float32",
                **type_casting["float32"]
            )
            if lhs == T_POISON:
                return T_POISON

            self.cur_node = rhs
            rhs = self.select_type(
                FloatType(32, rhs.span),
                "float32",
                **type_casting["float32"]
            )
            if rhs == T_POISON:
                return T_POISON

            self.cur_node = temp
            return lhs, rhs

        if "int64" in Container(lhs.sp_type, rhs.sp_type):
            temp = self.cur_node

            self.cur_node = lhs
            lhs = self.select_type(
                IntType(64, lhs.span),
                "int64",
                **type_casting["int64"]
            )
            if lhs == T_POISON:
                return T_POISON

            self.cur_node = rhs
            rhs = self.select_type(
                IntType(64, rhs.span),
                "int64",
                **type_casting["int64"]
            )
            if rhs == T_POISON:
                return T_POISON

            self.cur_node = temp
            return lhs, rhs

        if "int32" in Container(lhs.sp_type, rhs.sp_type):

            temp = self.cur_node

            self.cur_node = lhs
            lhs = self.select_type(
                IntType(32, lhs.span),
                "int32",
                **type_casting["int32"]
            )
            if lhs == T_POISON:
                return T_POISON

            self.cur_node = rhs
            rhs = self.select_type(
                IntType(32, rhs.span),
                "int32",
                **type_casting["int32"]
            )
            if rhs == T_POISON:
                return T_POISON

            self.cur_node = temp
            return lhs, rhs

        if "int16" in Container(lhs.sp_type, rhs.sp_type):

            temp = self.cur_node

            self.cur_node = lhs
            lhs = self.select_type(
                IntType(16, lhs.span),
                "int16",
                **type_casting["int16"]
            )
            if lhs == T_POISON:
                return T_POISON

            self.cur_node = rhs
            rhs = self.select_type(
                IntType(16, rhs.span),
                "int16",
                **type_casting["int16"]
            )
            if rhs == T_POISON:
                return T_POISON

            self.cur_node = temp
            return lhs, rhs

        if "int8" in Container(lhs.sp_type, rhs.sp_type):
            # this is different because of optimization
            if lhs == "int1":
                lhs.sp_type = IntType(1, lhs.span)
                lhs = CastIntHigh(
                    lhs,
                    IntType(8, lhs.span),
                    lhs.span
                )

            if rhs == "int1":
                rhs.sp_type = IntType(1, rhs.span)
                rhs = CastIntHigh(
                    rhs,
                    IntType(8, rhs.span),
                    rhs.span
                )

            return lhs, rhs

        # the default
        # every operand is boolean
        return lhs, rhs

    def make_compatible(self, target: Node) -> Node:

        # we assume that target is the expr node
        # and self.cur_node is the previous node
        typer = self.cur_node.sp_type


        if typer in Container(0, "", "base", None, target.sp_type):
            return target

        # else
        if typer.is_pointer():
            self.diagctx.emit(Diagnostics(
                "sorry but you have to explicitly cast to pointer type",
                "S0549",
                target.span,
                _help="cast type by `(base ptr)operand`"
            ))
            return T_POISON

        # else
        tmp = self.cur_node.sp_type
        self.cur_node = target

        result = self.select_type(
            tmp,
            repr(tmp),
            **type_casting[repr(tmp)]
        )

        return result  # we do not care about the result
        # because it will be handled in the caller

    def select_type(
        self,
        base_type,  # sp type instance
        base_str,
        **cast_types  # the reference of casting type
    ) -> str | Node:

        current_type = repr(self.cur_node.sp_type)

        # cast_types contains every possible cast types
        # so if it is not in cast_types, it is an error
        if current_type in cast_types:

            if current_type == "int8 ptr":
                self.diagctx.emit(Diagnostics(
                    "we can not convert string to something else",
                    "S0389",
                    self.cur_node.span
                ))
                return T_POISON

            # else
            return cast_types[current_type](
                self.cur_node,
                base_type,
                self.cur_node.span
            )

        # else
        # there is nothing but itself and a non valid type
        if self.cur_node != base_str:
            self.diagctx.emit(Diagnostics(
                "unable to cast",
                "S0297",
                self.cur_node.span
            ))
            return T_POISON

        return self.cur_node
