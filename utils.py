T_ADD = "ADD"
T_SUB = "SUB"
T_MUL = "MUL"
T_DIV = "DIV"
T_MOD = "MOD"
T_EQ = "EQ"
T_EQS = "EQS"
T_NEQ = "NEQ"
T_LT = "LT"
T_LTE = "LTE"
T_GT = "GT"
T_GTE = "GTE"
T_ARROW = "ARROW"
T_IDEN = "IDEN"
T_LITERAL = "LITERAL"
T_KEY = "KEY"
T_QUS = "QUS"
T_EOS = "EOS"
T_EOF = "EOF"
T_COLON = "COLON"
T_COMMA = "COMMA"
T_SQUTE = "SQUTE"

T_LPAN1 = "LPAN1"
T_RPAN1 = "RPAN1"
T_LPAN2 = "LPAN2"
T_RPAN2 = "RPAN2"
T_LPAN3 = "LPAN3"
T_RPAN3 = "RPAN3"

T_POISON = "POISON_NODE"

NUMBERS = "0123456789"
ALPHABETS_U = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
ALPHABETS_L = "abcdefghijklmnopqrstuvwxyz"
ALPHABETS = ALPHABETS_L + ALPHABETS_U


keywords = (
    "if",
    "elif",
    "else",
    "while",
    "let",
    "int",
    "float",
    "char",
    "short",
    "double",
    "bool",
    "func",
    "break",
    "continue",
    "and",
    "or",
    "not",
)


def isSmallerThanEnd(cur, end):
    # if the line number is greater then everything is greater
    if cur[0] > end[0]:
        return False

    # if the line number is smaller then everything is smaller
    if cur[0] < end[0]:
        return True

    # they are equal
    return cur[1] < end[1]


def isGreaterThanOrEqualsToStart(cur, start):
    # if line number is smaller then everything is smaller
    if cur[0] < start[0]:
        return False

    # if line number is greater then everything is greater
    if cur[0] > start[0]:
        return True

    return cur[1] >= start[1]


def get_generator():
    n = 0
    while n < 10_000_000:
        yield "stringno"+str(n)
        n += 1

    return StopIteration


names = get_generator()


def name_generator():
    return next(names)


class Context:
    def __init__(self, builder, module):

        self.builder = builder
        self.function_ptr = {}
        self.merge_block = None
        self.loop_merge_block = None
        self.cond_block = None
        self.module = module
        self.suc_value = None
        self.should_stop = False

        # will be added later on

    def add_func_entry(self, name, ptr, ret_type, params_type, var_arg):
        self.function_ptr[name] = {
            "value": ptr,
            "type": {
                "ret_type": ret_type,
                "params_type": params_type,
                "var_arg": var_arg
            }
        }

    def __repr__(self):
        return "this is a context, so no repr is impled."


class Symbol:
    def __init__(self, name, sp_type):
        self.name = name
        self.sp_type = sp_type
        self.ptr = None

    def __eq__(self, other):
        if isinstance(other, Symbol):
            return self.name == other.name and self.sp_type == other.sp_type
        return False

    def __ne__(self, other):
        return not self.__eq__(other)

    def __repr__(self):
        return f"{self.name}=>({self.sp_type} at {self.ptr})"


class CodegenError(Exception):
    def __init__(self, msg):
        super().__init__(msg)


class Container:
    def __init__(self, *vargs):
        self.args = vargs

    def __contains__(self, item):
        for i in self.args:
            if i == item:
                return True
        return False

    def __eq__(self, other):
        if isinstance(other, Container):
            return self.args == other.args
        return False

    def __ne__(self, other):
        return not self.__eq__(other)
