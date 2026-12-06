import argparse
from datetime import date, datetime, timedelta
import fnmatch
import importlib.metadata
import importlib.resources
import os
import random
import re
import shutil
import subprocess
import sys
import toml

from termcolor import colored

from whatnext.models import DirectiveError, MarkdownFile, Priority, State
from whatnext.summary import format_summary

STATE_COLOURS = {
    State.BLOCKED: "cyan",
    State.IN_PROGRESS: "yellow",
}

PRIORITY_COLOURS = {
    Priority.OVERDUE: ("magenta", ["bold"]),
    Priority.IMMINENT: ("green", None),
}

ACTIVE_STATES = {State.OPEN, State.IN_PROGRESS, State.BLOCKED}
COMPLETE_STATES = {State.COMPLETE, State.CANCELLED}

PERIOD_PATTERN = re.compile(r'(\d+)([dwm])')


def parse_period(period_str):
    matches = PERIOD_PATTERN.findall(period_str)
    if not matches:
        raise ValueError(f"invalid period '{period_str}'")
    # verify the entire string was consumed
    reconstructed = ''.join(f"{n}{u}" for n, u in matches)
    if reconstructed != period_str:
        raise ValueError(f"invalid period '{period_str}'")
    total_days = 0
    for amount, unit in matches:
        amount = int(amount)
        if unit == 'd':
            total_days += amount
        elif unit == 'w':
            total_days += amount * 7
        elif unit == 'm':
            total_days += amount * 30
    return timedelta(days=total_days)


class CircularDependencyError(Exception):
    pass


def files_by_path(files):
    return {
        os.path.normpath(file.path): file
            for file in files
    }


def check_dependencies(files, ignore_patterns, quiet):
    file_by_path = files_by_path(files)

    dependencies = {}
    for file in files:
        deps = set()
        for task in file.tasks:
            if task.after:
                deps.update(task.after)
        dependencies[os.path.normpath(file.path)] = deps

    warned = set()
    for file in files:
        for task in file.tasks:
            if not task.after:
                continue
            for dep in task.after:
                if dep in file_by_path or quiet:
                    continue
                if os.path.exists(dep):
                    continue
                dep_basename = os.path.basename(dep)
                if is_dependency_ignored(dep_basename, ignore_patterns):
                    continue
                key = (file.display_path, dep)
                if key in warned:
                    continue
                warned.add(key)
                display_dep = dep
                if not os.path.isabs(dep):
                    display_dep = dep_basename
                print(
                    f"WARNING: {file.display_path}: '{display_dep}' does not exist",
                    file=sys.stderr,
                )

    path = []

    def has_cycle(node):
        if node in path:
            cycle_start = path.index(node)
            cycle = path[cycle_start:] + [node]
            return cycle
        if node not in dependencies:
            return None
        path.append(node)
        for dep in dependencies[node]:
            cycle = has_cycle(dep)
            if cycle:
                return cycle
        path.pop()
        return None

    for file_path in dependencies:
        cycle = has_cycle(file_path)
        if cycle:
            cycle_basenames = [os.path.basename(p) for p in cycle]
            raise CircularDependencyError(
                f"Circular dependency: {' -> '.join(cycle_basenames)}"
            )


def filter_deferred(data, ignore_patterns):
    all_files = [file for file, tasks in data]
    file_by_path = files_by_path(all_files)

    # check if all tasks (except bare @after) across all files are complete
    # bare @after means "do this last", so it waits for everything else
    all_other_complete = True
    for file, tasks in data:
        for task in file.tasks:
            # skip bare @after tasks - they're also waiting for "last"
            if task.after is not None and len(task.after) == 0:
                continue
            if task.state not in COMPLETE_STATES:
                all_other_complete = False
                break
        if not all_other_complete:
            break

    def is_file_complete(path):
        basename = os.path.basename(path)
        if is_dependency_ignored(basename, ignore_patterns):
            return True
        if os.path.isdir(path):
            for root, dirs, files in os.walk(path):
                for filename in files:
                    if filename.endswith(".md"):
                        filepath = os.path.join(root, filename)
                        if not is_file_complete(filepath):
                            return False
            return True
        if path in file_by_path:
            file = file_by_path[path]
        elif os.path.isfile(path):
            file = MarkdownFile(source=path, today=all_files[0].today)
        else:
            return False
        return all(task.state in COMPLETE_STATES for task in file.tasks)

    def should_show_task(task):
        if task.after is None:
            return True
        if len(task.after) == 0:
            return all_other_complete
        return all(is_file_complete(dep) for dep in task.after)

    result = []
    for file, tasks in data:
        filtered_tasks = [task for task in tasks if should_show_task(task)]
        result.append((file, filtered_tasks))

    return result


def filter_from(data):
    result = []
    for file, tasks in data:
        filtered = [
            t for t in tasks
                if t.from_ is None
                or t.from_ <= file.today
                or t.state in COMPLETE_STATES
        ]
        result.append((file, filtered))
    return result


def filter_queue(data):
    result = []
    for file, tasks in data:
        if not file.queue:
            result.append((file, tasks))
            continue

        in_progress = [
            t for t in tasks
                if t.state == State.IN_PROGRESS
        ]
        if in_progress:
            result.append((file, in_progress))
            continue

        open_tasks = [
            t for t in tasks
                if t.state == State.OPEN
        ]
        if open_tasks:
            best = min(open_tasks, key=lambda t: t.priority.value)
            result.append((file, [best]))
            continue

        blocked = [
            t for t in tasks
                if t.state == State.BLOCKED
        ]
        if blocked:
            best = min(blocked, key=lambda t: t.priority.value)
            result.append((file, [best]))
            continue

        result.append((file, []))

    return result


def filter_phases(data):
    result = []
    for file, tasks in data:
        # find the highest incomplete phase using original file.tasks (not the
        # filtered tasks parameter) so state/search filters don't prematurely
        # reveal later phases
        max_visible_phase = None
        for phase_num in range(1, file.total_phases + 1):
            phase_tasks = [t for t in file.tasks if t.phase == phase_num]
            if not phase_tasks:
                continue
            all_complete = all(t.state in COMPLETE_STATES for t in phase_tasks)
            if all_complete:
                max_visible_phase = phase_num + 1
            else:
                max_visible_phase = phase_num
                break

        if max_visible_phase is None:
            result.append((file, tasks))
            continue

        # filter tasks: show non-phase tasks and tasks up to max_visible_phase
        filtered = [
            t for t in tasks
                if t.phase is None or t.phase <= max_visible_phase
        ]
        result.append((file, filtered))

    return result


def filter_muted(data, mute_patterns, root):
    if not mute_patterns:
        return data, 0

    muted_count = 0
    result = []
    for file, tasks in data:
        file_lower = os.path.relpath(file.path, root).lower()
        filtered_tasks = []
        for task in tasks:
            heading_lower = ""
            if task.heading:
                heading_lower = task.heading.lower()
            text_lower = task.text.lower()
            is_muted = any(
                pattern in file_lower
                or pattern in heading_lower
                or pattern in text_lower
                for pattern in mute_patterns
            )
            if is_muted:
                muted_count += 1
            else:
                filtered_tasks.append(task)
        result.append((file, filtered_tasks))

    return result, muted_count


def get_terminal_width():
    columns_env = os.environ.get("COLUMNS")
    if columns_env:
        width = int(columns_env)
    else:
        width = shutil.get_terminal_size().columns
    if width < 40:
        width = 80
    return width


def get_editor():
    for var in ("WHATNEXT_EDITOR", "VISUAL", "EDITOR"):
        if value := os.environ.get(var):
            return value
    return "vi"


def resolve_config_path(config_path, directory):
    if config_path is None:
        return os.path.join(directory, ".whatnext")
    if config_path.startswith("./") or os.path.isabs(config_path):
        return config_path
    return os.path.join(directory, config_path)


def write_mute_config(config_path, mutes):
    mute_path = config_path + ".mute"
    with open(mute_path, "w") as handle:
        toml.dump({"mute": mutes}, handle)


def load_config(config_path, extensions=None):
    if os.path.exists(config_path):
        with open(config_path) as handle:
            config = toml.load(handle)
    else:
        config = {}

    if extensions:
        for ext in extensions:
            ext_path = config_path + "." + ext
            if os.path.exists(ext_path):
                with open(ext_path) as handle:
                    config[ext] = toml.load(handle).get(ext, [])

    if "mute" in config:
        now = datetime.now()
        original = config["mute"]
        config["mute"] = [
            entry for entry in original
            if entry["until"] > now
        ]
        if len(config["mute"]) != len(original):
            write_mute_config(config_path, config["mute"])

    return config


def is_ignored(filepath, ignore_patterns):
    for pattern in ignore_patterns:
        if pattern.endswith('/'):
            dir_name = pattern.rstrip('/')
            if filepath.startswith(dir_name + '/'):
                return True
        elif not any(c in pattern for c in ['*', '?', '[']):
            if filepath == pattern:
                return True
            if filepath.startswith(pattern + '/'):
                return True
        else:
            if fnmatch.fnmatch(filepath, pattern):
                return True
    return False


def is_dependency_ignored(basename, ignore_patterns):
    for pattern in ignore_patterns:
        if fnmatch.fnmatch(basename, pattern):
            return True
        if pattern.endswith("/" + basename) or pattern.endswith(os.sep + basename):
            return True
    return False


def find_markdown_files(paths, today, ignore_patterns, quiet):
    if isinstance(paths, str):
        paths = [paths]

    seen = set()
    unique_paths = []
    for path in paths:
        abs_path = os.path.abspath(path)
        if abs_path not in seen:
            seen.add(abs_path)
            unique_paths.append(path)
    paths = unique_paths

    multiple = len(paths) > 1
    task_files = {}

    for path in paths:
        if multiple:
            base_dir = "."
        else:
            base_dir = path

        if os.path.isfile(path):
            if path.endswith(".md"):
                abs_path = os.path.abspath(path)
                if abs_path not in task_files:
                    file = MarkdownFile(source=path, today=today)
                    if not quiet:
                        for warning in file.warnings:
                            print(warning, file=sys.stderr)
                    if file.tasks:
                        task_files[abs_path] = file
            continue

        for root, dirs, files in os.walk(path):
            for filename in files:
                if filename.endswith(".md"):
                    filepath = os.path.join(root, filename)
                    abs_path = os.path.abspath(filepath)
                    if abs_path in task_files:
                        continue
                    relative_path = os.path.relpath(filepath, path)
                    if is_ignored(relative_path, ignore_patterns):
                        continue
                    file = MarkdownFile(source=filepath, base_dir=base_dir, today=today)
                    if not quiet:
                        for warning in file.warnings:
                            print(warning, file=sys.stderr)
                    if file.notnext:
                        continue
                    if file.tasks:
                        task_files[abs_path] = file

    # a file pulled in via @include is part of its includer, not a source
    included = set()
    for file in task_files.values():
        included.update(file.includes)
    for abs_path in included:
        task_files.pop(abs_path, None)

    # files are examined depth-last as a lightweight prioritisation
    return sorted(
        task_files.values(),
        key=lambda file: (
            file.display_path.count(os.sep),
            file.display_path,
        )
    )


def flatten_by_priority(filtered_data):
    groups = [[] for _ in range(len(Priority) + 1)]
    for file, tasks in filtered_data:
        # Sort by state within each heading, preserving heading order
        sorted_tasks = file.sort_by_state(tasks)
        for task in sorted_tasks:
            if task.priority is None:
                groups[-1].append(task)
            else:
                groups[task.priority.value].append(task)

    result = []
    for group in groups:
        result.extend(group)
    return result


_NOT_YET_SHOWN = object()


def format_tasks(tasks, width, use_colour=False):
    output = []
    current_priority = None
    current_file = None
    current_heading = _NOT_YET_SHOWN

    for task in tasks:
        if task.priority != current_priority:
            if output:
                output.append("")
            current_priority = task.priority
            current_file = None
            current_heading = _NOT_YET_SHOWN

        text_colour = None
        block_colour = None
        block_attrs = None
        if use_colour:
            if task.priority in PRIORITY_COLOURS:
                block_colour, block_attrs = PRIORITY_COLOURS[task.priority]
            else:
                text_colour = STATE_COLOURS.get(task.state)

        # collect this task's output for block_colour
        lines = []
        if task.file != current_file:
            lines.append(f"{task.file.display_path}:")
            current_file = task.file
            current_heading = _NOT_YET_SHOWN

        if task.heading != current_heading:
            lines.extend(task.wrapped_heading(width))
            current_heading = task.heading
            if task.annotation:
                lines.extend(task.wrapped_annotation(width))

        lines.extend(task.wrapped_task(width, text_colour=text_colour))

        if block_colour:
            lines = [
                colored(line, block_colour, attrs=block_attrs, force_color=True)
                for line in lines
            ]

        # now it becomes part of the output
        output.extend(lines)

    return "\n".join(output)


class CapitalisedHelpFormatter(argparse.RawDescriptionHelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        if prefix is None:
            prefix = "Usage: "
        super().add_usage(usage, actions, groups, prefix)

    def start_section(self, heading):
        super().start_section(heading.capitalize() if heading else heading)

    def _split_lines(self, text, width):
        if '\n' in text:
            return text.splitlines()
        return super()._split_lines(text, width)


class ShortHelpAction(argparse.Action):
    def __init__(self, option_strings, dest, **kwargs):
        super().__init__(option_strings, dest, nargs=0, **kwargs)

    def __call__(self, parser, namespace, values, option_string=None):
        print(parser.format_usage().rstrip())
        parser.exit()


class GuideAction(argparse.Action):
    def __init__(self, option_strings, dest, **kwargs):
        super().__init__(option_strings, dest, nargs=0, **kwargs)

    def __call__(self, parser, namespace, values, option_string=None):
        import whatnext
        guide = importlib.resources.files(whatnext).joinpath("guide.txt")
        print(guide.read_text(), end="")
        parser.exit()


def main():
    try:
        run()
    except (CircularDependencyError, DirectiveError) as error:
        print(f"ERROR: {error}", file=sys.stderr, flush=True)
        sys.exit(1)


def run():
    parser = argparse.ArgumentParser(
        description="List tasks found in Markdown files",
        epilog="Use --guide for Markdown formatting help.",
        add_help=False,
        formatter_class=CapitalisedHelpFormatter,
    )
    parser.add_argument(
        "-h",
        action=ShortHelpAction,
        help="Show the usage reminder and exit",
    )
    parser.add_argument(
        "--help",
        action="help",
        help="Show this help message and exit",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"whatnext version v{importlib.metadata.version('whatnext')}",
    )
    parser.add_argument(
        "--guide",
        action=GuideAction,
        help="Show the Markdown formatting guide and exit",
    )
    parser.add_argument(
        "--dir",
        default=os.environ.get("WHATNEXT_DIR", "."),
        help="Directory to search (default: WHATNEXT_DIR, or '.')",
    )
    parser.add_argument(
        "-s", "--summary",
        action="store_true",
        help="Show summary of task counts per file",
    )
    parser.add_argument(
        "-e", "--edit",
        action="store_true",
        help="Open matching files in your editor "
             "(WHATNEXT_EDITOR, VISUAL, EDITOR, or vi)",
    )
    parser.add_argument(
        "--relative",
        action="store_true",
        help="Show selected states relative to all others (use with --summary)",
    )
    parser.add_argument(
        "-a", "--all",
        action="store_true",
        help="Include all tasks and files, not just incomplete",
    )
    parser.add_argument(
        "--ignore-after",
        action="store_true",
        help="Ignore @after constraints",
    )
    parser.add_argument(
        "--ignore-queue",
        action="store_true",
        help="Ignore @queue constraints",
    )
    parser.add_argument(
        "--ignore-phase",
        action="store_true",
        help="Ignore @phase constraints",
    )
    parser.add_argument(
        "--ignore-from",
        action="store_true",
        help="Ignore @from constraints",
    )
    parser.add_argument(
        "--ignore-all",
        action="store_true",
        help="Ignore all deferral constraints (@after, @from, @phase, @queue)",
    )
    parser.add_argument(
        "--ignore-mute",
        action="store_true",
        help="Ignore mute settings",
    )
    parser.add_argument(
        "--mute",
        metavar="TIME",
        help="Mute matching tasks for period (e.g. --mute 1d foo bar)",
    )
    parser.add_argument(
        "--config",
        default=os.environ.get("WHATNEXT_CONFIG"),
        help="Path to config file (default: WHATNEXT_CONFIG, or '.whatnext' in --dir)",
    )
    parser.add_argument(
        "--ignore",
        action="append",
        default=[],
        metavar="PATTERN",
        help="Ignore files matching pattern (can be specified multiple times)",
    )
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        default=os.environ.get("WHATNEXT_QUIET") == "1",
        help="Suppress warnings (or set WHATNEXT_QUIET)",
    )
    parser.add_argument(
        "-o", "--open",
        action="store_true",
        help="Show only open tasks",
    )
    parser.add_argument(
        "-p", "--partial",
        action="store_true",
        help="Show only in progress tasks",
    )
    parser.add_argument(
        "-b", "--blocked",
        action="store_true",
        help="Show only blocked tasks",
    )
    parser.add_argument(
        "-d", "--done",
        action="store_true",
        help="Show only completed tasks",
    )
    parser.add_argument(
        "-c", "--cancelled",
        action="store_true",
        help="Show only cancelled tasks",
    )
    parser.add_argument(
        "--priority",
        action="append",
        default=[],
        choices=[
            priority.name.lower()
                for priority in Priority
        ],
        metavar="LEVEL",
        help="Show only tasks of this priority (can be specified multiple times)",
    )
    parser.add_argument(
        "--color",
        action=argparse.BooleanOptionalAction,
        default={"1": True, "0": False}.get(os.environ.get("WHATNEXT_COLOR")),
        help="Force colour output (or WHATNEXT_COLOR=1/0)",
    )
    parser.add_argument(
        "match",
        nargs="*",
        help="filter results:\n"
             "    [file/dir] - only include results from files within\n"
             "    [string]   - only include tasks with this string in the\n"
             "                 task text, or header grouping\n"
             "    [n]        - limit to n results, in priority order\n"
             "    [n]r       - limit to n results, selected at random",
    )
    args = parser.parse_args()
    config_path = resolve_config_path(args.config, args.dir)

    if args.mute:
        patterns = [p for p in args.match if p and not re.match(r'^\d+r?$', p)]
        if not patterns:
            print("ERROR: pattern cannot be empty", file=sys.stderr)
            sys.exit(1)
        try:
            period = parse_period(args.mute)
        except ValueError as e:
            print(f"ERROR: {e}", file=sys.stderr)
            sys.exit(1)
        until = datetime.now() + period
        config = load_config(config_path, extensions=["mute"])
        mutes = config.get("mute", [])
        for pattern in patterns:
            mutes.append({"until": until, "pattern": pattern})
        write_mute_config(config_path, mutes)
        return

    # build the search space
    paths = []
    search_terms = []
    limit = None
    randomise = False
    for target in args.match:
        if match := re.match(r'^(\d+)(r?)$', target):
            limit = int(match.group(1))
            randomise = bool(match.group(2))
            continue
        target_path = os.path.join(args.dir, target)
        if os.path.isdir(target_path) or os.path.isfile(target_path):
            paths.append(target_path)
        else:
            search_terms.append(target.lower())

    if not paths:
        paths = [args.dir]

    config = load_config(config_path, extensions=["mute"])
    ignore_patterns = config.get("ignore", []) + args.ignore
    mute_patterns = [
        entry["pattern"].lower()
        for entry in config.get("mute", [])
    ]
    quiet = args.quiet

    if "WHATNEXT_TODAY" in os.environ:
        today = date.fromisoformat(os.environ["WHATNEXT_TODAY"])
    else:
        today = date.today()
    task_files = find_markdown_files(paths, today, ignore_patterns, quiet)
    if not task_files:
        return
    check_dependencies(task_files, ignore_patterns, quiet)

    states = set()
    if args.open:
        states.add(State.OPEN)
    if args.partial:
        states.add(State.IN_PROGRESS)
    if args.blocked:
        states.add(State.BLOCKED)
    if args.done:
        states.add(State.COMPLETE)
    if args.cancelled:
        states.add(State.CANCELLED)
    if args.all:
        states = {
            State.OPEN, State.IN_PROGRESS, State.BLOCKED,
            State.COMPLETE, State.CANCELLED,
        }
    elif not states:
        # default view is incomplete tasks
        states = ACTIVE_STATES

    priorities = {
        Priority[priority.upper()]
            for priority in args.priority
    }

    if args.color is None:
        args.color = sys.stdout.isatty()

    if args.summary and args.relative:
        # relative summary mode includes all tasks,
        # filters used only for visualisation
        filtered_data = [
            (file, file.filtered_tasks(None, search_terms, None))
                for file in task_files
        ]
    else:
        filtered_data = [
            (file, file.filtered_tasks(states, search_terms, priorities))
                for file in task_files
        ]

    if not args.all and not args.ignore_after and not args.ignore_all:
        filtered_data = filter_deferred(filtered_data, ignore_patterns)

    if not args.all and not args.ignore_from and not args.ignore_all:
        filtered_data = filter_from(filtered_data)

    if not args.all and not args.ignore_phase and not args.ignore_all:
        filtered_data = filter_phases(filtered_data)

    if (
        not args.all
        and not args.ignore_queue
        and not args.ignore_all
        and not args.summary
    ):
        filtered_data = filter_queue(filtered_data)

    muted_count = 0
    pre_mute_data = None
    if not args.all and not args.ignore_all and not args.ignore_mute:
        pre_mute_data = filtered_data
        filtered_data, muted_count = filter_muted(
            filtered_data, mute_patterns, os.path.dirname(config_path)
        )

    if args.summary:
        output = format_summary(
            filtered_data,
            get_terminal_width(),
            states,
            priorities,
            args.color,
            sum(
                len(file.tasks)
                    for file in task_files
            ),
        )
    else:
        tasks = flatten_by_priority(filtered_data)
        all_muted = False
        if not tasks and muted_count > 0:
            tasks = flatten_by_priority(pre_mute_data)
            all_muted = True
        if randomise:
            random.shuffle(tasks)
        if limit:
            tasks = tasks[:limit]
        if args.edit:
            seen_files = set()
            files_to_edit = []
            for task in tasks:
                if task.file.path not in seen_files:
                    seen_files.add(task.file.path)
                    files_to_edit.append((task.line, task.file.path))
            editor = get_editor()
            for line, filepath in files_to_edit:
                subprocess.run([editor, f"+{line}", filepath])

        if all_muted:
            print("Only muted tasks remain:\n")
            muted_count = 0

        output = format_tasks(
            tasks,
            get_terminal_width(),
            args.color,
        )

    print(output)

    if muted_count > 0:
        noun = "tasks"
        if muted_count == 1:
            noun = "task"
        print(f"\n({muted_count} {noun} muted)")
