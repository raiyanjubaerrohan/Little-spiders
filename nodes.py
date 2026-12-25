from utils import (
    T_ADD,
    T_SUB,
    T_DIV,
    T_MUL,
    T_MOD,
    T_EQS,
    T_NEQ,
    T_LT,
    T_LTE,
    T_GT,
    T_GTE,
    name_generator,

    Context,
    CodegenError,
    Symbol,
    Container,
)

from llvmlite import ir

from diagnostical import Span
from lexical import Token


# base class
class Node:
    def __init__(self, value, span):
        self.value = value  # just a place holder
        self.sp_type = ""
        self.span = span

    def codegen(self, ctx) -> Context:
        return ctx

    def __eq__(self, other):
        if isinstance(other, str):
            return self.sp_type == other

        return False

    def __ne__(self, other):
        return not self.__eq__(other)


class NegNode(Node):
    def __init__(self, value, span):
        super().__init__(value, span)
        self.sp_type = value.sp_type

    def codegen(self, ctx) -> Context:

        llvm_res = self.value.codegen(ctx).suc_value

        if self.sp_type not in (
            "double", "float",
            "long", "int", "short", "char", "bool"
                ):

            raise CodegenError(
                f"unknown type {llvm_res} for negation operation"
            )

        if self.sp_type in ("double", "float"):
            ctx.suc_value = ctx.builder.fneg(llvm_res)

        else:
            ctx.suc_value = ctx.builder.neg(llvm_res)

        return ctx

    def __repr__(self):
        return f"(-{self.value})"


class NotNode(Node):
    def __init__(self, value, span):
        super().__init__(value, span)
        self.sp_type = value.sp_type

    def __repr__(self):
        return f"!{self.value}"

    def codegen(self, ctx) -> Context:
        ctx.suc_value = ctx.builder.not_(
            self.value.codegen(ctx).suc_value
        )

        return ctx


class ConstantNode(Node):
    def __init__(self, value: int | float, span: Span,  _type="int"):
        super().__init__(value, span)  # value : the constant number
        self.sp_type = _type  # the IR type, a base type instance

    def __repr__(self):
        return f"Const({self.value}=>{self.sp_type})"

    def codegen(self, ctx) -> Context:
        ctx.suc_value = ir.Constant(self.sp_type.get_type(), self.value)

        return ctx


class BitNode(Node):
    def __init__(self, value: bool, span: Span):
        super().__init__(value, span)
        self.sp_type: str | BaseType = "bool"

    def __repr__(self):
        return f"{self.value}"

    def codegen(self, ctx) -> Context:
        ctx.suc_value = ir.Constant(self.sp_type.get_type(), self.value)

        return ctx


class StringNode(Node):
    def __init__(self, value: str, span: Span):
        super().__init__(value, span)
        self.sp_type = "string"

    def __repr__(self):
        return f"\"{self.value}\""

    def codegen(self, ctx: Context) -> Context:
        str_value = self.value + '\0'
        # ensuring the null terminator

        zero = ir.Constant(ir.IntType(32), 0)

        str_name = name_generator()
        str_type = ir.ArrayType(ir.IntType(8), len(str_value))
        global_str = ir.GlobalVariable(ctx.module, str_type, str_name)

        global_str.global_constant = True
        global_str.initializer = ir.Constant(
            str_type, bytearray(str_value, "utf-8")
        )

        global_str.linkage = 'private'
        ctx.suc_value = ctx.builder.gep(global_str, [zero, zero])

        return ctx


class BinOpNode(Node):
    def __init__(self, value: Token, lhs: Node, rhs: Node, span: Span):
        super().__init__(value, span)
        self.lhs = lhs  # left hand side, node instance
        self.rhs = rhs  # right hand side, node instance
        self.sp_type = ""  # the type, auto assign by symanticizer

    def __repr__(self):
        return f"({self.lhs} {self.value} {self.rhs})"

    def codegen(self, ctx) -> Context:
        ls = self.lhs.codegen(ctx).suc_value
        rs = self.rhs.codegen(ctx).suc_value

        if isinstance(self.sp_type, IntType):

            if self.value == T_ADD:
                ctx.suc_value = ctx.builder.add(ls, rs)

            elif self.value == T_SUB:
                ctx.suc_value = ctx.builder.sub(ls, rs)

            elif self.value == T_MUL:
                ctx.suc_value = ctx.builder.mul(ls, rs)

            elif self.value == T_DIV:
                ctx.suc_value = ctx.builder.sdiv(ls, rs)

            elif self.value == T_MOD:
                ctx.suc_value = ctx.builder.srem(ls, rs)

            else:
                raise CodegenError("not a valid operation")

            return ctx

        # these all returns from the function
        # if self.sp_type is not IntType
        # then it will come here

        if self.value == T_ADD:
            ctx.suc_value = ctx.builder.fadd(ls, rs)

        elif self.value == T_SUB:
            ctx.suc_value = ctx.builder.fsub(ls, rs)

        elif self.value == T_MUL:
            ctx.suc_value = ctx.builder.fmul(ls, rs)

        elif self.value == T_DIV:
            ctx.suc_value = ctx.builder.fdiv(ls, rs)

        elif self.value == T_MOD:
            ctx.suc_value = ctx.builder.frem(ls, rs)

        else:
            raise CodegenError("not a valid operation")

        return ctx


# this is same as BinOpNode
class CompareNode(Node):
    def __init__(self, value: Token, lhs: Node, rhs: Node, span: Span):
        super().__init__(value, span)
        self.lhs = lhs
        self.rhs = rhs
        self.sp_type = ""
        self.mean_type = ""

    def __repr__(self):
        return f"({self.lhs} {self.value} {self.rhs})"

    def codegen(self, ctx) -> Context:
        ls = self.lhs.codegen(ctx).suc_value
        rs = self.rhs.codegen(ctx).suc_value

        if self.mean_type not in Container("float64", "float32"):

            if self.value == T_EQS:
                ctx.suc_value = ctx.builder.icmp_signed('==', ls, rs)

            elif self.value == T_NEQ:
                ctx.suc_value = ctx.builder.icmp_signed('!=', ls, rs)

            elif self.value == T_LT:
                ctx.suc_value = ctx.builder.icmp_signed('<', ls, rs)

            elif self.value == T_LTE:
                ctx.suc_value = ctx.builder.icmp_signed('<=', ls, rs)

            elif self.value == T_GT:
                ctx.suc_value = ctx.builder.icmp_signed('>', ls, rs)

            elif self.value == T_GTE:
                ctx.suc_value = ctx.builder.icmp_signed('>=', ls, rs)

            else:
                raise CodegenError(f"not a valid operation {self.value}")

            return ctx

        if self.value == T_EQS:
            ctx.suc_value = ctx.builder.fcmp_ordered('==', ls, rs)

        elif self.value == T_NEQ:
            ctx.suc_value = ctx.builder.fcmp_ordered('!=', ls, rs)

        elif self.value == T_LT:
            ctx.suc_value = ctx.builder.fcmp_ordered('<', ls, rs)

        elif self.value == T_LTE:
            ctx.suc_value = ctx.builder.fcmp_ordered('<=', ls, rs)

        elif self.value == T_GT:
            ctx.suc_value = ctx.builder.fcmp_ordered('>', ls, rs)

        elif self.value == T_GTE:
            ctx.suc_value = ctx.builder.fcmp_ordered('>=', ls, rs)

        else:
            raise CodegenError(f"not a valid operation {self.value}")

        return ctx


class BitOpNode(Node):
    def __init__(self, value: str, lhs: Node, rhs: Node, span: Span):
        super().__init__(value, span)
        self.lhs = lhs
        self.rhs = rhs
        self.sp_type = ""

    def __repr__(self):
        return f"({self.lhs} {self.value} {self.rhs})"

    def codegen(self, ctx) -> Context:

        ls = self.lhs.codegen(ctx).suc_value
        rs = self.rhs.codegen(ctx).suc_value

        if self.value == "and":
            ctx.suc_value = ctx.builder.and_(ls, rs)

        elif self.value == "or":
            ctx.suc_value = ctx.builder.or_(ls, rs)

        else:
            raise CodegenError(f"not a valid operation {self.value}")

        return ctx


# the casters
class _Cast(Node):
    def __init__(self, value, casting_type, span):
        super().__init__(value, span)
        self.sp_type = casting_type

    def codegen(self, ctx):
        return ctx


class CastFloToInt(_Cast):

    def codegen(self, ctx) -> Context:
        ctx.suc_value = ctx.builder.fptosi(
            self.value.codegen(ctx).suc_value,
            self.sp_type.get_type()
        )

        return ctx

    def __repr__(self):
        return f"int({self.value})"


class CastIntToFlo(_Cast):

    def codegen(self, ctx) -> Context:
        ctx.suc_value = ctx.builder.sitofp(
            self.value.codegen(ctx).suc_value,
            self.sp_type.get_type()
        )

        return ctx

    def __repr__(self):
        return f"float({self.value})"


class CastIntLow(_Cast):

    def codegen(self, ctx) -> Context:
        ctx.suc_value = ctx.builder.trunc(
            self.value.codegen(ctx).suc_value,
            self.sp_type.get_type()
        )

        return ctx

    def __repr__(self):
        return f"intLow({self.value} to {self.sp_type})"


class CastIntHigh(_Cast):

    def codegen(self, ctx) -> Context:
        if self.sp_type == "int1":
            ctx.suc_value = ctx.builder.zext(
                self.value.codegen(ctx).suc_value,
                self.sp_type.get_type()
            )

        else:
            ctx.suc_value = ctx.builder.sext(
                self.value.codegen(ctx).suc_value,
                self.sp_type.get_type()
            )

        return ctx

    def __repr__(self):
        return f"intHigh({self.value} to {self.sp_type})"


class CastFloLow(_Cast):

    def codegen(self, ctx) -> Context:
        ctx.suc_value = ctx.builder.fptrunc(
            self.value.codegen(ctx).suc_value,
            self.sp_type.get_type()
        )

        return ctx

    def __repr__(self):
        return f"floatLow({self.value} to {self.sp_type})"


class CastFloHigh(_Cast):

    def codegen(self, ctx) -> Context:
        ctx.suc_value = ctx.builder.fpext(
            self.value.codegen(ctx).suc_value,
            self.sp_type.get_type()
        )

        return ctx

    def __repr__(self):
        return f"floatHigh({self.value} to {self.sp_type})"


class VarAssignNode(Node):
    def __init__(self, value: Symbol, expr: Node, span: Span):
        super().__init__(value, span)
        self.expr = expr  # the expression to be loaded
        self.sp_type = ""

    def __repr__(self):
        return f"{self.value}:{self.sp_type} = {self.expr}"

    def codegen(self, ctx) -> Context:

        ctx.suc_value = self.expr.codegen(ctx).suc_value

        ctx.builder.store(
            ctx.suc_value,
            self.value.ptr,
            align=self.value.ptr.align
        )

        return ctx


class VarDeclareNode(Node):
    def __init__(self, value: Symbol, span: Span, type_=0, var_expr=0):
        super().__init__(value, span)
        self.expr = var_expr  # the expression
        self.sp_type = type_  # the type, temporary

    def codegen(self, ctx) -> Context:
        self.value.ptr = ctx.builder.alloca(
            self.value.sp_type.get_type(),
            name=self.value.name
        )

        if self.expr is not None:
            ctx = VarAssignNode(
                self.value,
                self.expr,
                self.expr.span
            ).codegen(ctx)

        ctx.suc_value = self.value.ptr

        return ctx

    def __repr__(self):
        return f"let {self.value}:{self.sp_type} = {self.expr}"


class VarFetchNode(Node):
    def __init__(self, value: Symbol, span: Span):
        super().__init__(value, span)
        self.sp_type = ""  # the type, temporary

    def __repr__(self):
        return f"{self.value}:{self.sp_type}"

    def codegen(self, ctx) -> Context:
        ctx.suc_value = ctx.builder.load(
            self.value.ptr,
            align=self.value.ptr.align
        )

        return ctx


class CallNode(Node):
    def __init__(self, value, params: list[Node], span: Span):
        # value: the name, later the ptr
        super().__init__(value, span)
        self.params = params  # the paramiters
        self.sp_type = ""  # the return type

    def __repr__(self):
        return f"Call:{self.value}({self.params})->{self.sp_type}"

    def codegen(self, ctx):
        # eval params
        params = []

        for p in self.params:
            params.append(p.codegen(ctx).suc_value)

        ctx.suc_value = ctx.builder.call(self.value, params)

        return ctx


class BreakNode(Node):

    def __init__(self, span):
        super().__init__(None, span)

    def __repr__(self):
        return "break"

    def __eq__(self, other):
        return other == "break"

    def __ne__(self, other):
        return other != "break"

    def codegen(self, ctx):

        ctx.should_stop = True
        ctx.builder.branch(ctx.loop_merge_block)  # dead

        return ctx


class ContinueNode(Node):

    def __init__(self, span):
        super().__init__(None, span)

    def __repr__(self):
        return "continue"

    def __eq__(self, other):
        return "continue" == other

    def __ne__(self, other):
        return "continue" != other

    def codegen(self, ctx):

        ctx.should_stop = True
        ctx.builder.branch(ctx.cond_block)  # dead

        return ctx


# this starts a new origin
class DefaultBlock:
    def __init__(self, body=None, span=None):
        self.body = body if body is not None else []
        if span is not None:
            self.span = span
        else:
            self.span = Span((0, 0), (1, 1))

    def __repr__(self):
        body = (
            repr(self.body)
            .replace('[', '')
            .replace(']', '')
            .replace(',', ';'))

        return '{'+body+'}'  # we can not use formatting here

    def codegen(self, ctx) -> Context:

        if ctx.merge_block is not None:
            ctx.builder.branch(ctx.merge_block)

        else:
            raise CodegenError("we do not have any merge block to jump")

        return ctx


class IfElseBlock(DefaultBlock):
    def __init__(
        self,
        cond: Node,
        body: list[Node | DefaultBlock],
        else_block: DefaultBlock,
        span: Span
            ) -> None:

        super().__init__(body)
        self.cond = cond  # a node instance
        self.else_block = else_block  # the else block
        self.span = span  # the span

    def __repr__(self):
        cond = repr(self.cond)
        pre_pepr = super().__repr__()
        else_repr = repr(self.else_block)

        return f"if {cond} {pre_pepr} else {else_repr}"

    def codegen(self, ctx) -> Context:

        # adding nessesary blocks
        then_block = ctx.builder.append_basic_block()
        else_block = ctx.builder.append_basic_block()

        if ctx.merge_block is None:
            ctx.merge_block = ctx.builder.append_basic_block()
            is_first = True
        else:
            is_first = False

        # evaluate condition
        ans = self.cond.codegen(ctx).suc_value
        ctx.builder.cbranch(ans, then_block, else_block)

        # replacing builder
        # building then body
        ctx.builder = ir.IRBuilder(then_block)

        # reserving
        merg = ctx.merge_block
        shd_stop = ctx.should_stop

        # deactivating
        ctx.merge_block = None
        ctx.should_stop = False

        for stmt in self.body:
            ctx = stmt.codegen(ctx)
            if ctx.should_stop:
                break

        # restoring
        ctx.merge_block = merg

        # jumping to the merge block if there is not break or continue
        if not ctx.should_stop:
            ctx.builder.branch(ctx.merge_block)

        ctx.should_stop = shd_stop

        # replace the builder for else
        ctx.builder = ir.IRBuilder(else_block)
        ctx = self.else_block.codegen(ctx)

        # replace the builder for merge block
        ctx.builder = ir.IRBuilder(ctx.merge_block)

        # if we are the first then erase the merge block
        if is_first:
            ctx.merge_block = None

        return ctx

    # end
# end


class ElseBlock(DefaultBlock):
    def __init__(self, body: list[Node | DefaultBlock], span: Span):
        super().__init__(body)
        self.span = span

    def codegen(self, ctx) -> Context:

        # preserve
        shd_stop = ctx.should_stop

        for stmt in self.body:
            ctx = stmt.codegen(ctx)
            if ctx.should_stop:
                break

        # we have already branched, so return
        if ctx.should_stop:
            ctx.should_stop = False
            return ctx

        # we haven't branched yet
        if ctx.merge_block is not None:
            ctx.builder.branch(ctx.merge_block)

        else:
            raise CodegenError("we do not have any merge block to jump")

        # restoring
        ctx.should_stop = shd_stop

        return ctx

    def __repr__(self):
        return f"{super().__repr__()}"


class WhileBlock(DefaultBlock):
    def __init__(self, cond, body, else_block, span):
        super().__init__(body)
        self.cond = cond
        self.else_block = else_block
        self.span = span

    def __repr__(self):
        cond = repr(self.cond)
        pre_repr = super().__repr__()
        else_repr = repr(self.else_block)
        return f"while {cond} {pre_repr} else {else_repr}"

    def codegen(self, ctx):

        cond_block = ctx.builder.append_basic_block()
        body_block = ctx.builder.append_basic_block()
        else_block = ctx.builder.append_basic_block()

        # publicly available
        loop_merge_block = ctx.loop_merge_block
        ctx.loop_merge_block = ctx.builder.append_basic_block()

        # eval condition
        ctx.builder.branch(cond_block)  # this builder is dead
        ctx.builder = ir.IRBuilder(cond_block)
        ans = self.cond.codegen(ctx).suc_value

        # now branching according to result
        ctx.builder.cbranch(ans, body_block, else_block)  # dead
        ctx.builder = ir.IRBuilder(body_block)

        # some preseving before body eval
        cond = ctx.cond_block
        shd_stop = ctx.should_stop

        # loading this loop's config
        ctx.cond_block = cond_block

        # deactivating
        ctx.should_stop = False

        # eval body
        for stmt in self.body:
            ctx = stmt.codegen(ctx)
            if ctx.should_stop:
                break

        # restoring
        ctx.cond_block = cond

        # because we haven't aleady branched yet
        if not ctx.should_stop:
            ctx.builder.branch(cond_block)

        # setting up
        ctx.should_stop = shd_stop

        # some stuffs
        ctx.merge_block = ctx.loop_merge_block
        ctx.loop_merge_block = loop_merge_block

        # else_block
        ctx.builder = ir.IRBuilder(else_block)
        ctx = self.else_block.codegen(ctx)

        # creating a builder for the next
        ctx.builder = ir.IRBuilder(ctx.merge_block)

        # final
        ctx.merge_block = None

        return ctx


# a new type of nodes
class BaseType:
    def __init__(self, value, span: Span):
        self.value = value
        self.span = span

    def __repr__(self):
        return "base"

    def __eq__(self, other):
        return repr(self) == other

    def __ne__(self, other):
        return repr(self) != other

    def get_type(self) -> ir.Type:
        return ir.Type()

    def is_pointer(self):
        return False


class IntType(BaseType):
    def __init__(self, value: int, span: Span):
        super().__init__(value, span)

    def __repr__(self):
        return "int"+str(self.value)

    def get_type(self) -> ir.IntType:
        return ir.IntType(self.value)

    def is_pointer(self):
        return False


class FloatType(BaseType):
    def __init__(self, value: int, span: Span):
        super().__init__(value, span)

    def __repr__(self):
        return "float"+str(self.value)

    def get_type(self) -> ir.FloatType | ir.DoubleType:
        if self.value == 32:
            return ir.FloatType()

        if self.value == 64:
            return ir.DoubleType()

        raise CodegenError("there is nothing called float"+str(self.value))

    def is_pointer(self):
        return False


class PointerType(BaseType):
    def __init__(self, value: BaseType, span):
        super().__init__(value, span)

    def __repr__(self):
        return f"{self.value} ptr"

    def get_type(self) -> ir.PointerType:
        return self.value.get_type().as_pointer()

    def is_pointer(self):
        return True


class ArrayType(BaseType):
    def __init__(self, value: BaseType, count: int, span):
        super().__init__(value, span)
        self.count = count

    def __repr__(self):
        return f"{self.value} [{self.count}]"

    def get_type(self):
        return ir.ArrayType(self.value.get_type(), self.count)
