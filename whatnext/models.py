from collections import namedtuple
from datetime import date, timedelta
from enum import Enum
import os
import re
import textwrap

from termcolor import colored


class Priority(Enum):
    def __new__(cls, config):
        obj = object.__new__(cls)
        obj._value_ = config["value"]
        obj.abbrev = config["abbrev"]
        obj.label = config["label"]
        return obj

    OVERDUE = {"value": 0, "abbrev": "!", "label": "Overdue"}
    HIGH = {"value": 1, "abbrev": "H", "label": "High"}
    MEDIUM = {"value": 2, "abbrev": "M", "label": "Medium"}
    IMMINENT = {"value": 3, "abbrev": "I", "label": "Imminent"}
    NORMAL = {"value": 4, "abbrev": "N", "label": "Normal"}


class State(Enum):
    def __new__(cls, config):
        obj = object.__new__(cls)
        obj._value_ = config["value"]
        obj.markers = config["markers"]
        obj.sort_order = config["sort_order"]
        obj.abbrev = config["abbrev"]
        obj.label = config["label"]
        return obj

    IN_PROGRESS = {
        "value": "in_progress",
        "markers": ["/"],
        "sort_order": 0,
        "abbrev": "P",
        "label": "Partial",
    }
    OPEN = {
        "value": "open",
        "markers": [" "],
        "sort_order": 1,
        "abbrev": "O",
        "label": "Open",
    }
    BLOCKED = {
        "value": "blocked",
        "markers": ["<"],
        "sort_order": 2,
        "abbrev": "B",
        "label": "Blocked",
    }
    COMPLETE = {
        "value": "complete",
        "markers": ["X", "x"],
        "sort_order": 3,
        "abbrev": "D",
        "label": "Done",
    }
    CANCELLED = {
        "value": "cancelled",
        "markers": ["#"],
        "sort_order": 4,
        "abbrev": "C",
        "label": "Cancelled",
    }

    @classmethod
    def from_marker(cls, marker):
        for state in cls:
            if marker in state.markers:
                return state
        return None


class Task:
    def __init__(
        self,
        file,
        heading,
        text,
        state,
        priority=Priority.NORMAL,
        due=None,
        imminent=None,
        annotation=None,
        line=None,
        after=None,
        phase=None,
        from_=None,
    ):
        self.file = file
        self.heading = heading
        self.text = text
        self.state = state
        self.priority = priority
        self.due = due
        self.imminent = imminent
        self.annotation = annotation
        self.line = line
        self.after = after
        self.phase = phase
        self.from_ = from_

    def as_dict(self):
        # provided for easier testing
        return {
            "heading": self.heading,
            "state": self.state,
            "text": self.text,
            "priority": self.priority,
            "due": self.due,
            "imminent": self.imminent,
            "annotation": self.annotation,
            "line": self.line,
            "after": self.after,
            "phase": self.phase,
            "from_": self.from_,
        }

    def wrapped_task(self, width=80, indent="    ", text_colour=None):
        task_text = " ".join(self.text.split())
        if text_colour:
            task_text = colored(task_text, text_colour, force_color=True)
        text = f"- [{self.state.markers[0]}] " + task_text
        if width is None or len(indent + text) <= width:
            return [indent + text]
        return textwrap.wrap(
            text,
            width=width,
            initial_indent=indent,
            subsequent_indent=indent + "      ",
        )

    def format_duration(self, days):
        if days >= 365:
            years = days // 365
            months = (days % 365) // 30
            if months:
                return f"{years}y {months}m"
            return f"{years}y"
        if days >= 30:
            months = days // 30
            weeks = (days % 30) // 7
            if weeks:
                return f"{months}m {weeks}w"
            return f"{months}m"
        if days >= 14:
            weeks = days // 7
            remainder = days % 7
            if remainder:
                return f"{weeks}w {remainder}d"
            return f"{weeks}w"
        return f"{days}d"

    def format_overdue_duration(self):
        return self.format_duration((self.file.today - self.due).days)

    def format_imminent_countdown(self):
        days = (self.due - self.file.today).days
        if days == 0:
            return "TODAY"
        return self.format_duration(days)

    def wrapped_annotation(self, width=80, indent="    "):
        if not self.annotation:
            return []
        text = " ".join(self.annotation.split())
        if width is None or len(indent + text) <= width:
            return [indent + text]
        return textwrap.wrap(
            text,
            width=width,
            initial_indent=indent,
            subsequent_indent=indent,
        )

    def wrapped_heading(self, width=80, indent="    "):
        if self.priority == Priority.OVERDUE:
            suffix = f"OVERDUE {self.format_overdue_duration()}"
        elif self.priority == Priority.IMMINENT:
            suffix = f"IMMINENT {self.format_imminent_countdown()}"
        elif self.priority is None:
            suffix = "FINISHED"
        elif self.priority != Priority.NORMAL:
            suffix = self.priority.label.upper()
        else:
            suffix = None

        if self.phase is not None:
            phase_indicator = f"[phase {self.phase}/{self.file.total_phases}]"
        else:
            phase_indicator = None

        if self.heading:
            heading = self.heading
            if phase_indicator:
                heading = f"{heading} {phase_indicator}"
            if suffix:
                heading = f"{heading} / {suffix}"
        elif suffix:
            heading = f"# {suffix}"
        else:
            return []

        if width is None or len(indent + heading) <= width:
            return [indent + heading]
        return textwrap.wrap(
            heading,
            width=width,
            initial_indent=indent,
            subsequent_indent=indent + "  ",
        )


class DirectiveError(Exception):
    pass


Heading = namedtuple(
    "Heading", "level text priority after phase from_ due imminent"
)


def directive_pattern(directive):
    # also matches a bare directive, which applies to the whole file
    return re.compile(rf"""
        ^
            (.*?) \s*
            (?<!\S)         # starts a word, so a backtick or backslash escapes it
            {directive}
            \s*
        $
    """, re.VERBOSE)


class MarkdownFile:
    HEADING_PATTERN = re.compile(r"""
        ^
            (\#+) \s+ (.*)
        $
    """, re.VERBOSE)
    TASK_PATTERN = re.compile(r"""
        ^
            (\s*) -[ ] \[ (.) \]
    """, re.VERBOSE)
    DUE_PATTERN = directive_pattern(r"""
            @due \s+ (\d{4}-\d{2}-\d{2})
            (?:
                /(\d+)([wd])
            )?
    """)
    ANNOTATION_INFO = "whatnext"
    FENCE_PATTERN = re.compile(r"^(`{3,}|~{3,})")
    AFTER_PATTERN = directive_pattern(r"""
            @after          # literal @after
            (?:             # optional files group
                \s+         # whitespace before files
                (.+)        # file names (space-separated)
            )?
    """)
    FROM_PATTERN = directive_pattern(r"@from\s+(\d{4}-\d{2}-\d{2})")
    INCLUDE_PATTERN = re.compile(r"^@include\s+(.+?)\s*$")
    NOTNEXT_PATTERN = re.compile(r"^@notnext(?:\s|$)")
    QUEUE_PATTERN = re.compile(r"^@queue(?:\s|$)")
    STOP_PATTERN = re.compile(r"^@stop(?:\s|$)")
    PHASE_PATTERN = re.compile(r"^(.+?)\s+@phase\s*$")
    MISPLACED_PHASE_PATTERN = re.compile(r"(?<!`)(?<!\\)@phase(?!`)")
    DEFAULT_URGENCY = timedelta(weeks=2)

    def __init__(
        self,
        *,
        source=None,
        source_string=None,
        path=None,
        base_dir=".",
        today,
    ):
        if source is not None and source_string is not None:
            raise ValueError("Cannot specify both source and source_string")
        if source is None and source_string is None:
            raise ValueError("Must specify either source or source_string")

        if source is not None:
            self.path = source
            self._lines = None
        else:
            self.path = path or "string"
            self._lines = source_string.splitlines()

        self.base_dir = base_dir
        self.today = today
        self.warnings = []
        self.includes = []
        self.notnext = False
        self.queue = False
        self.total_phases = 0
        self.max_task_line_width = 0
        self.tasks = self.extract_tasks()

    @staticmethod
    def parse_date(date_str):
        try:
            return date.fromisoformat(date_str)
        except ValueError:
            return None

    @staticmethod
    def parse_due(text):
        match = MarkdownFile.DUE_PATTERN.match(text)
        if not match:
            return (None, None, text)
        due = MarkdownFile.parse_date(match.group(2))
        if due is None:
            # preserve invalid date in output so user can see and fix it
            return (None, None, text)
        urgency = MarkdownFile.DEFAULT_URGENCY
        if match.group(4) == "d":
            urgency = timedelta(days=int(match.group(3)))
        elif match.group(4) == "w":
            urgency = timedelta(weeks=int(match.group(3)))
        return (due, due - urgency, match.group(1))

    def resolve_relative_path(self, dep, base=None):
        if base is None:
            base = self.path
        dep = os.path.expanduser(dep)
        if os.path.isabs(dep):
            return dep
        return os.path.normpath(os.path.join(os.path.dirname(base), dep))

    def parse_after(self, text):
        match = MarkdownFile.AFTER_PATTERN.match(text)
        if not match:
            return (None, text)
        cleaned = match.group(1).strip()
        files_str = match.group(2)
        if files_str:
            resolved = [self.resolve_relative_path(dep) for dep in files_str.split()]
            return (resolved, cleaned)
        return ([], cleaned)

    @staticmethod
    def parse_from(text):
        match = MarkdownFile.FROM_PATTERN.match(text)
        if not match:
            return (None, text)
        from_ = MarkdownFile.parse_date(match.group(2))
        if from_ is None:
            # preserve invalid date in output so user can see and fix it
            return (None, text)
        return (from_, match.group(1).strip())

    def parse_directives(self, text):
        # @after takes everything following it, so is parsed first
        after, text = self.parse_after(text)
        # @from and @due can end the text in either order
        from_ = due = imminent = None
        parsed = True
        while parsed:
            parsed = False
            if from_ is None:
                from_, text = self.parse_from(text)
                if from_ is not None:
                    parsed = True
            if due is None:
                due, imminent, text = self.parse_due(text)
                if due is not None:
                    parsed = True
        return (after, from_, due, imminent, text.strip())

    def is_file_directive(self, line):
        # a line holding only directives applies them to the whole file
        *settings, text = self.parse_directives(line)
        return not text and any(setting is not None for setting in settings)

    def keep_first(self, directive, first, repeat):
        # a repeated file-level directive is ignored, with a warning
        if first is None:
            return repeat
        if repeat is not None:
            self.warnings.append(
                f"WARNING: {self.display_path}: "
                f"multiple {directive}, using {first}"
            )
        return first

    @staticmethod
    def most_specific(*settings):
        # settings run from least to most specific, None means not set
        result = None
        for setting in settings:
            if setting is not None:
                result = setting
        return result

    @staticmethod
    def parse_phase(text):
        match = MarkdownFile.PHASE_PATTERN.match(text)
        if not match:
            return (False, text)
        cleaned = match.group(1).strip()
        return (True, cleaned)

    @staticmethod
    def parse_priority(text):
        if text.startswith("**") and text.endswith("**") and len(text) > 4:
            return Priority.HIGH
        if (
            text.startswith("_")
            and not text.startswith("__")
            and text.endswith("_")
            and not text.endswith("__")
            and len(text) > 2
        ):
            return Priority.MEDIUM
        return Priority.NORMAL

    @staticmethod
    def strip_emphasis(text):
        if text.startswith("**") and text.endswith("**") and len(text) > 4:
            return text[2:-2]
        if text.startswith("_") and text.endswith("_") and len(text) > 2:
            return text[1:-1]
        return text

    def extract_tasks(self):
        tasks = []
        for section in self.sections():
            tasks.extend(self.tasks_in_section(*section))
        return tasks

    @staticmethod
    def is_fence_close(line, delimiter):
        return (
            line.startswith(delimiter)
            and not line.strip()[len(delimiter):]
        )

    def fenced(self, numbered_lines):
        # adds to each (number, line) the info string of the fenced block
        # it is part of (None outside one), and whether it is a fence line
        delimiter = None
        info = None
        for number, line in numbered_lines:
            if delimiter is not None:
                is_fence = self.is_fence_close(line, delimiter)
                yield number, line, info, is_fence
                if is_fence:
                    delimiter = None
            elif match := self.FENCE_PATTERN.match(line):
                delimiter = match.group(1)
                info = line[len(delimiter):].strip()
                yield number, line, info, True
            else:
                yield number, line, None, False

    def read_lines(self, path=None, keep_directives=True):
        root = path is None
        if root:
            path = self.path
        if root and self._lines is not None:
            raw = self._lines
        else:
            with open(path) as handle:
                raw = [line.rstrip("\n") for line in handle]
        lines = self.expand_includes(raw, path)
        if keep_directives:
            return lines

        # @include does not copy over file-level directives to the output,
        # but does first apply the result of @stop within the file
        kept = []
        opening = None
        for _, line, fence, is_fence in self.fenced(enumerate(lines)):
            if fence is None:
                if self.STOP_PATTERN.match(line):
                    break
                if self.QUEUE_PATTERN.match(line):
                    continue
                if self.NOTNEXT_PATTERN.match(line):
                    continue
                if self.is_file_directive(line):
                    continue
            elif is_fence:
                if opening is None:
                    opening = line
                else:
                    opening = None
            kept.append(line)
        # an unclosed fence in an included file ends with that file
        if opening is not None:
            kept.append(self.FENCE_PATTERN.match(opening).group(1))
        return kept

    def expand_includes(self, lines, base):
        expanded = []
        root_abs = os.path.abspath(self.path)
        for _, line, fence, _ in self.fenced(enumerate(lines)):
            match = self.INCLUDE_PATTERN.match(line)
            if fence is not None or match is None:
                expanded.append(line)
                continue
            target = match.group(1)
            included_path = self.resolve_relative_path(target, base)
            if not os.path.isfile(included_path):
                self.warnings.append(
                    f"WARNING: {self.display_path}: '{target}' does not exist"
                )
                continue
            included_abs = os.path.abspath(included_path)
            # a file already in the chain (or the root itself) would loop
            if included_abs in self.includes:
                continue
            if included_abs == root_abs:
                continue
            self.includes.append(included_abs)
            expanded.extend(self.read_lines(included_path, keep_directives=False))
        return expanded

    def relevant_content(self):
        lines = []
        in_task = False

        numbered = enumerate(self.read_lines(), 1)
        for line_index, line, fence, _ in self.fenced(numbered):
            if fence is not None:
                if fence == self.ANNOTATION_INFO:
                    lines.append((line_index, line))
                continue
            # Task continuation lines
            if in_task and line and line[0] == ' ':
                lines.append((line_index, line))
                continue
            in_task = False
            if line.startswith('    ') or line.startswith('\t'):
                continue
            if self.HEADING_PATTERN.match(line):
                lines.append((line_index, line))
            elif self.TASK_PATTERN.match(line):
                lines.append((line_index, line))
                in_task = True
                if self.MISPLACED_PHASE_PATTERN.search(line):
                    self.warnings.append(
                        "WARNING: @phase has no meaning except in a header"
                    )
            elif self.is_file_directive(line):
                lines.append((line_index, line))
            elif self.NOTNEXT_PATTERN.match(line):
                lines.append((line_index, line))
            elif self.QUEUE_PATTERN.match(line):
                lines.append((line_index, line))
            elif self.STOP_PATTERN.match(line):
                break
            elif self.MISPLACED_PHASE_PATTERN.search(line):
                self.warnings.append(
                    "WARNING: @phase has no meaning except in a header"
                )

        return lines

    def sections(self):
        lines = self.relevant_content()

        # scan for file-level directives
        file_after = None
        file_from = None
        file_due = None
        file_imminent = None
        for _, line, fence, _ in self.fenced(lines):
            if fence is not None:
                continue
            if self.is_file_directive(line):
                line_after, line_from, line_due, line_imminent, _ = (
                    self.parse_directives(line)
                )
                if line_after is not None:
                    if file_after is None:
                        file_after = line_after
                    elif (line_after == []) != (file_after == []):
                        raise DirectiveError(
                            f"{self.display_path}: @after with and without files"
                        )
                    else:
                        file_after = file_after + line_after
                file_from = self.keep_first("@from", file_from, line_from)
                # the imminent date belongs to whichever @due is kept
                if file_due is None:
                    file_imminent = line_imminent
                file_due = self.keep_first("@due", file_due, line_due)
            if self.NOTNEXT_PATTERN.match(line):
                self.notnext = True
            if self.QUEUE_PATTERN.match(line):
                self.queue = True

        heading = None
        priority = Priority.NORMAL
        annotation_parts = []
        section_lines = []
        results = []

        # explicit level needed for skipped headings
        # (# -> ### -> ##, where position != depth)
        stack = []
        after = file_after
        phase = None
        from_ = file_from
        due = file_due
        imminent = file_imminent
        phase_counter = 0

        for line_index, line, fence, is_fence in self.fenced(lines):
            if fence is not None:
                if not is_fence:
                    annotation_parts.append(line)
                continue
            if self.is_file_directive(line):
                continue
            if self.NOTNEXT_PATTERN.match(line):
                continue
            if match := self.HEADING_PATTERN.match(line):
                if section_lines:
                    annotation = " ".join(" ".join(annotation_parts).split()) or None
                    results.append((
                        heading, section_lines, priority,
                        annotation, after, phase, from_, due, imminent,
                    ))
                    section_lines = []
                    annotation_parts = []
                level = len(match.group(1))
                while stack and stack[-1].level >= level:
                    stack.pop()
                (
                    heading_after, heading_from, heading_due, heading_imminent,
                    heading_text,
                ) = self.parse_directives(match.group(2))
                is_phase, cleaned_heading = self.parse_phase(heading_text)
                if is_phase:
                    phase_counter += 1
                    heading_phase = phase_counter
                else:
                    heading_phase = None
                heading_priority = self.parse_priority(cleaned_heading)
                stack.append(Heading(
                    level, cleaned_heading, heading_priority, heading_after,
                    heading_phase, heading_from, heading_due, heading_imminent,
                ))
                heading = "# " + " / ".join(
                    self.strip_emphasis(entry.text) for entry in stack
                )
                priority = min(
                    (entry.priority for entry in stack), key=lambda p: p.value
                )
                after = self.most_specific(
                    file_after, *(entry.after for entry in stack)
                )
                phase = self.most_specific(*(entry.phase for entry in stack))
                from_ = self.most_specific(
                    file_from, *(entry.from_ for entry in stack)
                )
                due = self.most_specific(file_due, *(entry.due for entry in stack))
                imminent = self.most_specific(
                    file_imminent, *(entry.imminent for entry in stack)
                )
            else:
                section_lines.append((line_index, line))

        if section_lines:
            annotation = " ".join(" ".join(annotation_parts).split()) or None
            results.append((
                heading,
                section_lines,
                priority,
                annotation,
                after,
                phase,
                from_,
                due,
                imminent,
            ))

        self.total_phases = phase_counter
        return results

    def parse_task(
        self,
        heading,
        heading_priority,
        marker,
        task_content,
        line_index,
        annotation,
        section_after,
        section_phase,
        section_from,
        section_due,
        section_imminent,
    ):
        state = State.from_marker(marker)
        if state is None:
            self.warnings.append(
                f"WARNING: ignoring invalid state '{marker}' "
                f"in '{task_content}', {self.display_path} line {line_index}"
            )
            return None

        task_after, task_from, task_due, task_imminent, cleaned_text = (
            self.parse_directives(task_content)
        )
        if not cleaned_text:
            # a task must have text, so directives alone are its text
            task_after = task_from = task_due = task_imminent = None
            cleaned_text = task_content
        display_text = self.strip_emphasis(cleaned_text)
        display_text = " ".join(display_text.split())

        after = self.most_specific(section_after, task_after)
        from_ = self.most_specific(section_from, task_from)
        due = self.most_specific(section_due, task_due)
        imminent = self.most_specific(section_imminent, task_imminent)

        if state in {State.COMPLETE, State.CANCELLED}:
            priority = None
        elif due is None:
            task_priority = self.parse_priority(cleaned_text)
            priority = min(heading_priority, task_priority, key=lambda p: p.value)
        elif self.today > due:
            priority = Priority.OVERDUE
        elif self.today >= imminent:
            task_priority = self.parse_priority(cleaned_text)
            emphasis = min(heading_priority, task_priority, key=lambda p: p.value)
            if emphasis == Priority.NORMAL:
                priority = Priority.IMMINENT
            else:
                priority = emphasis
        else:
            priority = Priority.NORMAL

        return Task(
            self,
            heading,
            display_text,
            state,
            priority,
            due,
            imminent,
            annotation,
            line_index,
            after,
            section_phase,
            from_,
        )

    def tasks_in_section(
        self,
        heading,
        lines,
        heading_priority,
        annotation,
        section_after,
        section_phase,
        section_from,
        section_due,
        section_imminent,
    ):
        prefix_width = len("- [.] ")
        tasks = []
        index = -1
        while (index := index + 1) < len(lines):
            line_number, line_content = lines[index]
            if match := self.TASK_PATTERN.match(line_content):
                leading = match.group(1)
                if len(leading) >= 4 or '\t' in leading:
                    continue
                self.max_task_line_width = max(
                    self.max_task_line_width, len(line_content)
                )
                task_line = line_number
                marker = match.group(2)
                text = line_content.lstrip()
                indent = len(leading) + prefix_width
                while (
                    index + 1 < len(lines)
                    and self.is_continuation(lines[index + 1][1], indent)
                ):
                    index += 1
                    continuation_line = lines[index][1]
                    self.max_task_line_width = max(
                        self.max_task_line_width, len(continuation_line)
                    )
                    text += " " + continuation_line.strip()
                task_content = text[prefix_width - 1:].lstrip()
                task = self.parse_task(
                    heading,
                    heading_priority,
                    marker,
                    task_content,
                    task_line,
                    annotation,
                    section_after,
                    section_phase,
                    section_from,
                    section_due,
                    section_imminent,
                )
                if task is not None:
                    tasks.append(task)

        return tasks

    def is_continuation(self, line, indent):
        if not line.strip():
            return False
        leading = len(line) - len(line.lstrip())
        return leading == indent

    @property
    def display_path(self):
        if os.path.isabs(self.path):
            return self.path
        return os.path.relpath(self.path, self.base_dir)

    def sort_by_state(self, tasks):
        by_heading = {}
        for task in tasks:
            by_heading.setdefault(task.heading, []).append(task)
        result = []
        for heading in by_heading:
            result.extend(
                sorted(
                    by_heading[heading],
                    key=lambda task: task.state.sort_order
                )
            )
        return result

    def filtered_tasks(self, states=None, search_terms=None, priorities=None):
        tasks = self.tasks
        if states:
            tasks = [
                task for task in tasks
                    if task.state in states
            ]
        if priorities:
            tasks = [
                task for task in tasks
                    if task.priority in priorities
            ]
        if search_terms:
            filtered = []
            for task in tasks:
                heading_matches = task.heading and any(
                    term in task.heading.lower() for term in search_terms
                )
                task_matches = any(
                    term in task.text.lower() for term in search_terms
                )
                if heading_matches or task_matches:
                    filtered.append(task)
            tasks = filtered
        return tasks
