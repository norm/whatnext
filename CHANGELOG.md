# Changelog


## [v4.0] - 2026-12-06

**Breaking change:** deadlines have gone from raw dates like `@2025-12-25` to
using the `due` directive: `@due 2025-12-25`.

**Added:**
- `@from 2025-12-25` hides tasks until that date, and `--ignore-from` ignores
  `@from` constraints.
- `@due` works on headers and whole files, not just tasks.

**Fixed:**
- Directives inside fences, blockquotes and indented code are ignored.
- An unclosed fence in an included file no longer swallows the rest.
- Directives must start a word, so `user@due 2025-12-15` is just text.
- Mute patterns containing paths work when the query is scoped to subdirs.


## [v3.6] - 2026-11-13

**Added:**
- `@stop` on a line by itself stops the parser going any further in that file


## [v3.5.1] - 2026-08-16

**Fixed:**
- `@include filename` should not elevate file-level directives, only
  task-level.


## [v3.5] - 2026-08-16

**Added:**
- `@include filename` inserts another file's content, as though it was
  written there.


## [v3.4.1] - 2026-04-29

**Fixed:**
- `--mute` accepts multiple match patterns, not silently discards them.


## [v3.4] - 2026-04-17

**Added:**
- Task muting: temporarily hide tasks matching patterns from output by
  using `whatnext --mute [time] [match]`.


## [v3.3.2] - 2026-04-17

**Fixes:** `@after` with a directory waits on all tasks under that dir.


## [v3.3.1] - 2026-04-17

**Fixes:** Empty tasks (`- [ ]\n`) no longer cause a stacktrace.


## [v3.3] - 2026-04-13

**Added:**
- `next` reads from stdin when no task text is provided, allowing piping of
  multiple tasks (one per line) into a file.
- `next` wraps the text of added tasks, to a default of 80 chars, which can be
  overriden in the config `wrap_width` setting, or `WHATNEXT_WRAP_WIDTH`. If
  the file has any existing lines longer than that, the file takes precedence
  and the text is instead wrapped to match that longer width.
- `next --config {file}` specifies a non-default location config file,
  or set `WHATNEXT_CONFIG`.
- Summary totals line is now shown in yellow as a differentiator.


## [v3.2] - 2026-04-09

**Added:**
- Summary view now shows a progress bar on the totals line.
- `--ignore-queue` flag to ignore `@queue` constraints.
- `--ignore-phase` flag to ignore `@phase` constraints.
- `--ignore-all` flag to ignore all deferral constraints.

**Fixes:**
- Directories are now properly ignored without requiring wildcards,
  (`example/` and `example` both now work, `example/**` continues to work).


## [v3.1] - 2026-03-14

**Fixes:**
- `@after` ignoring dependencies not explicitly in search terms.


## [v3.0] - 2026-02-14

**Breaking change:** `@after` filenames are now resolved relative to the
file containing the directive, supporting

```
@after ../project-b/setup.md
@after subtask/notes.md
@after ~/tasks/dependency.md
```

Previously `whatnext` assumed a flat hierarchy of unique filenames.

**Added:**
- `@phase` directive in section headers creates a dependency chain within
  the file; the first phase is always visible, and subsequent phases
  will only show when all previous phases are complete.

## [v2.1.1] - 2026-02-10

**Fixes:**
- `@after` referencing a file excluded by `--ignore` no longer warns about
  the file not existing, instead treating the dependency as complete.


## [v2.1] - 2026-02-09

Added `@queue` directive show only one task at a time, for simple sequential
work that doesn't need to be split across files using `@after`.

**Fixes:**
- Annotation and priority indicators were not appearing for headerless files


## [v2.0] - 2026-01-28

**Breaking change:** `whatnext` now ignores tasks and headers within
quoting elements -- blockquotes, code fences, and indented text.

**Fixes:**
- bug in relative summaries was reusing characters for different states


## [v1.4] - 2026-01-27

`next` now shows a diff of the change made to the task file.

Prefer `tasks.md` in the current directory to `~/tasks.md`.

**Fixes:**
- Bare `@after` waiting for all incomplete tasks, including those with
  `@after file.md` dependencies.
- `next` rejecting task text containing flag-like arguments (e.g. `-e`).
- `next -a` inserting after the last task instead of at the end of the file.


## [v1.3.2] - 2026-01-11

Fixed repeated warnings when a file has a missing `@after` dependency.

Added `--ignore-after` flag to show all outstanding tasks regardless of
`@after` constraints.


## [v1.3.1] - 2026-01-10

Fixed file-level `@after` being ignored when the file has no headings.


## [v1.3] - 2026-01-09

Added `next` command to quickly add tasks from the command line.

Files can self-exclude from results using `@notnext`.


## [v1.2] - 2026-01-08

Files, sections, or individual tasks can be deferred using `@after` to hide
them until other tasks are complete.

Added `--guide` to show a short Markdown formatting reference, separating
it out of the `--help` usage.


## [v1.1] - 2025-12-04

Fixed relative summaries to include all tasks, not just some.

Removed slashes from summary columns for cleaner output.

Added `-e`/`--edit` flag to open task files in your editor at the line number
of the first matching task.


## [v1.0] - 2025-12-02

Output is now colour-coded by default, override with `--color/--no-color`
or by setting `WHATNEXT_COLOR`.

Focused task selection:

- `whatnext 5` will show the five highest status tasks.
- `whatnext 5r` will show five randomly selected tasks.

Annotations, including a ` ```whatnext ` fenced block allows notes that appear
in context in the output.

Include totals in summaries.


## [v0.5] - 2025-12-01

Tasks can have deadlines using the `@YYYY-MM-DD/4w` syntax. As the deadline
approaches, the task's priority automatically shifts to `imminent` (two weeks
before by default). Once past the deadline, the priority becomes `overdue`.


## [v0.4] - 2025-12-01

Individual tasks and sections of tasks can be marked with emphasis to denote
\_medium\_ priority or as \*\*high\*\* priority. They will be displayed at the
top of the output, each priority in separate blocks.


## [v0.3] — 2025-11-29

Adding more states to the roster, tasks can be marked as open (unstarted),
in progress, cancelled, blocked, and completed.

Tasks can be filtered by any of these states when showing tasks or summaries.


## [v0.2] — 2025-11-28

Filtering tasks by text/header can be helpful. And as useful as it
can be to use `--dir` to specify the base dir, sometimes you just
want to do it quicker, so you can also specify a dir or file as
an argument to restrict searching just to that.

Arguments can be mixed and matched freely. Multiple search terms
are additive not exclusive.


## [v0.1] — 2025-11-28

First version, very basic. Lists tasks found in Markdown files in a
given directory. Can produce summaries.
