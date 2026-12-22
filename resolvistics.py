from nodes import (
    Node,
    NegNode,
    NotNode,
    StringNode,
    BitNode,
    ConstantNode,
    BinOpNode,
    BitOpNode,
    CompareNode,
    _Cast,
    VarAssignNode,
    VarDeclareNode,
    VarFetchNode,
    CallNode,
    BreakNode,
    ContinueNode,
    DefaultBlock,
    IfElseBlock,
    ElseBlock,
    WhileBlock,
)

from utils import Symbol, T_POISON
from diagnostical import Diagnostics

class Resolver:
    def __init__(self, diagctx):
        self.cur_node = None
        self.scope = 0
        self.variables_ptr: list[dict] = [{}]
        self.ctx = None
        self.diagctx = diagctx
        self.in_loop = False

    def load(self, ast, ctx):
        self.cur_node = ast
        self.ctx = ctx

    def resolve(self) -> Node | DefaultBlock | str:
        tree = self.cur_node

        if tree == T_POISON:
            return T_POISON

        if isinstance(tree, (BreakNode, ContinueNode)):
            if not self.in_loop:
                self.diagctx.emit(Diagnostics(
                    f"{tree} statement out of a loop",
                    "R0506",
                    tree.span,
                    _help="remove it or put it in a loop"
                ))
                return T_POISON

            return tree

        if isinstance(tree, (StringNode, ConstantNode, BitNode)):
            return tree

        if isinstance(tree, (NegNode, NotNode)):
            self.cur_node = tree.value
            res = self.resolve()
            if res == T_POISON:
                return T_POISON

            return type(tree)(res, tree.span)  # a python hack

        if isinstance(tree, CallNode):
            return self.resolve_call_node()

        if isinstance(tree, (BinOpNode, BitOpNode, CompareNode)):

            # lhs
            self.cur_node = tree.lhs
            res_lhs = self.resolve()
            if res_lhs == T_POISON:
                return T_POISON

            # rhs
            self.cur_node = tree.rhs
            res_rhs = self.resolve()
            if res_rhs == T_POISON:
                return T_POISON

            return type(tree)(tree.value, res_lhs, res_rhs, tree.span)

        if isinstance(tree, _Cast):
            self.cur_node = tree.value
            res = self.resolve()
            if res == T_POISON:
                return T_POISON

            return type(tree)(res, tree.span)

        if isinstance(self.cur_node, (
            VarFetchNode,
            VarAssignNode,
            VarDeclareNode
                )):
            return self.resolve_var()

        if isinstance(tree, (IfElseBlock, WhileBlock)):
            return self.resolve_ifwhile_else_block()

        if isinstance(tree, ElseBlock):

            # increse the scope
            self.scope += 1
            self.variables_ptr.append({})

            # body
            nodes = []
            for self.cur_node in tree.body:
                nodes.append(self.resolve())

            # returing from else block, we should decrease scope
            self.scope -= 1
            self.variables_ptr.pop()

            return ElseBlock(nodes, tree.span)

        if isinstance(tree, DefaultBlock):
            return tree

        return T_POISON

    def resolve_call_node(self):

        tree = self.cur_node

        params = []
        for self.cur_node in tree.params:
            expr = self.resolve()
            if expr == T_POISON:
                return T_POISON
            params.append(expr)

        if tree.value not in self.ctx.function_ptr:
            self.diagctx.emit(Diagnostics(
                f"there is no such function as {tree.value}",
                "R0492",
                tree.span
            ))
            return T_POISON

        call_node = CallNode(
            self.ctx.function_ptr[tree.value]["value"],
            params,
            tree.span
        )
        call_node.sp_type = self.ctx.function_ptr[tree.value]["type"]
        call_node.name = tree.value

        return call_node

    def resolve_ifwhile_else_block(self):
        tree = self.cur_node

        # condition
        self.cur_node = tree.cond
        cond_expr = self.resolve()
        if cond_expr == T_POISON:
            return T_POISON

        # increse the scope
        self.scope += 1
        self.variables_ptr.append({})

        # config
        pre_inlp = self.in_loop
        self.in_loop = True

        # body
        nodes = []
        for self.cur_node in tree.body:
            nodes.append(self.resolve())

        # decrease the scope
        self.scope -= 1
        self.variables_ptr.pop()

        # release
        self.in_loop = pre_inlp

        # else block
        self.cur_node = tree.else_block
        else_block = self.resolve()

        return type(tree)(cond_expr, nodes, else_block, tree.span)

    def resolve_var(self):
        tree: VarAssignNode | VarFetchNode | VarDeclareNode = self.cur_node

        if isinstance(tree, VarAssignNode):
            self.cur_node = tree.expr
            temp_expr = self.resolve()
            if temp_expr == T_POISON:
                return T_POISON

            for sp in reversed(range(self.scope+1)):
                dict_of_scope = self.variables_ptr[sp]

                if tree.value in dict_of_scope:
                    return VarAssignNode(
                        dict_of_scope[tree.value],
                        temp_expr,
                        tree.span
                    )

            self.diagctx.emit(Diagnostics(
                f"the variable {tree.value} is not declared "
                "or not valid in this scope",
                "R0478",
                tree.span
            ))
            return T_POISON

        if isinstance(tree, VarFetchNode):

            for sp in reversed(range(self.scope+1)):
                dict_of_scope = self.variables_ptr[sp]

                if tree.value in dict_of_scope:
                    return VarFetchNode(dict_of_scope[tree.value], tree.span)

            self.diagctx.emit(Diagnostics(
                f"the variable {tree.value} is not declared " +
                "or valid in this scope",
                "R0478",
                tree.span
            ))
            return T_POISON

        if isinstance(tree, VarDeclareNode):
            self.cur_node = tree.expr
            temp_expr = self.resolve() if self.cur_node else 0
            if temp_expr == T_POISON:
                return T_POISON

            # linking
            tree.value = Symbol(tree.value, tree.sp_type)

            # the latest scope entey if it does not exists
            # in this scope
            if tree.value.name in self.variables_ptr[-1]:
                self.diagctx.emit(Diagnostics(
                    f"the variable {tree.value.name} is already " +
                    "declared in this scope",
                    "R0478",
                    tree.span
                ))
                return T_POISON

            # else
            self.variables_ptr[-1][tree.value.name] = tree.value

            return VarDeclareNode(
                tree.value,
                tree.span,
                tree.sp_type,
                temp_expr
            )

        else:
            return T_POISON
