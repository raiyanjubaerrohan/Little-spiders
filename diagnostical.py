from utils import isGreaterThanOrEqualsToStart, isSmallerThanEnd


class Span:
    def __init__(
        self,
        start: tuple[int, int] = (0, 0),
        end: tuple[int, int] = (0, 1)
    ):
        self.start = start
        self.end = end

    def __add__(self, other):
        if isinstance(other, Span):
            return Span(self.start, other.end)

        return None

    def __eq__(self, other) -> bool:
        if isinstance(other, Span):
            return self.start == other.start and self.end == other.end

        return False

    def __ne__(self, other) -> bool:
        if isinstance(other, Span):
            return self.start != other.start or self.end != other.end

        return True


class Diagnostics:

    def __init__(
        self,
        msg: str,
        rule: str,
        span: Span | None,
        *,
        smsg: str | None = None,  # secodary msg
        _help: str | None = None,  # optional help
        level: str = "error"
    ):
        self.msg = msg
        self.rule = rule
        self.span = span if span is not None else Span((0, 0), (0, 1))
        self.smsg = smsg
        self.help = _help
        if level in ("error", "warning", "note"):
            self.level = level
        else:
            raise ValueError(f"the level {level} does not exists")

    def __eq__(self, other):

        if (isinstance(other, Diagnostics)
            and self.msg == other.msg
            and self.rule == other.rule
                and self.span == other.span):
            return True

        return False

    def __ne__(self, other):

        if (not isinstance(other, Diagnostics)
            or self.msg != other.msg
            or self.rule != other.rule
                or self.span != other.span):
            return True

        return False

    def is_error(self):
        return self.level == "error"


class DiagContext:

    def __init__(self, src):
        self.seen = []
        self.src = src.split('\n')[:-1]

    def emit(self, diag: Diagnostics):

        for s in self.seen:
            if s == diag:
                return

        self.seen.append(diag)

    def render(self):

        for s in self.seen:
            end_len = len(str(s.span.end[0]+1))
            print(f"compile time {s.level}[{s.rule}]: {s.msg}")
            print(' '*end_len + '|')
            render_text(self.src, s, end_len)
            print(' '*end_len + '|')
            if s.help:
                print(' '*end_len + f"= help: {s.help}")

            print('\n')

    def has_error(self):
        # this means we are filtering the errors and counting them
        return len([n for n in self.seen if n.is_error()]) > 0


def render_text(src, diag, end_len):

    for row in range(diag.span.start[0], diag.span.end[0]+1):
        # the snippet of source code
        if end_len > len(str(row)):
            print(' '*(end_len - len(str(row))) + str(row+1) + '|' + src[row])
        else:
            print(str(row+1) + '|' + src[row])

        # the indicator
        print(' '*(end_len) + '|', end='')

        for col in range(len(src[row])):

            if src[row][col] == '\t':
                print(' '*(6 - end_len), end='')
                print('—', end='')
                continue

            if (isGreaterThanOrEqualsToStart((row, col), diag.span.start)
                    and isSmallerThanEnd((row, col), diag.span.end)):
                print('^', end='')
            else:
                print('—', end='')

        if diag.smsg and row == diag.span.end[0]:  # only at the last line
            print(" ", diag.smsg, end='')

        print()
    # return
