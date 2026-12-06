from datetime import date
from textwrap import dedent

import pytest

from whatnext.models import MarkdownFile, Priority, State
from whatnext.whatnext import (
    filter_deferred,
    filter_from,
    filter_phases,
    filter_queue,
    check_dependencies,
    CircularDependencyError,
)


class TestAfterParsingOnTasks:
    def test_task_without_after(self):
        file = MarkdownFile(
            source_string="- [ ] normal task",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "normal task"
        assert file.tasks[0].after is None

    def test_task_with_bare_after(self):
        file = MarkdownFile(
            source_string="- [ ] rewrite everything in Rust @after",
            today=date(2025, 1, 1),
        )
        assert len(file.tasks) == 1
        assert file.tasks[0].text == "rewrite everything in Rust"
        assert file.tasks[0].after == []

    def test_task_with_after_single_file(self):
        file = MarkdownFile(
            source_string="- [ ] design the booster @after stage_one.md",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "design the booster"
        assert file.tasks[0].after == ["stage_one.md"]

    def test_after_resolved_relative_to_file_path(self):
        file = MarkdownFile(
            source_string="- [ ] task @after sibling.md",
            path="dir/subdir/file.md",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].after == ["dir/subdir/sibling.md"]

    def test_after_tilde_expands_to_home(self):
        import os
        file = MarkdownFile(
            source_string="- [ ] task @after ~/tasks.md",
            today=date(2025, 1, 1),
        )
        expected = os.path.expanduser("~/tasks.md")
        assert file.tasks[0].after == [expected]

    def test_task_with_after_multiple_files(self):
        file = MarkdownFile(
            source_string="- [ ] design the booster @after stage_one.md stage_two.md",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "design the booster"
        assert file.tasks[0].after == ["stage_one.md", "stage_two.md"]

    def test_after_with_deadline(self):
        file = MarkdownFile(
            source_string="- [ ] task with both @due 2025-12-25 @after",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "task with both"
        assert file.tasks[0].due == date(2025, 12, 25)
        assert file.tasks[0].after == []

    def test_after_consumes_remaining_text(self):
        file = MarkdownFile(
            source_string="- [ ] task reversed @after @due 2025-12-25",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "task reversed"
        assert file.tasks[0].due is None
        assert file.tasks[0].after == ["@due", "2025-12-25"]

    def test_after_must_start_a_word(self):
        file = MarkdownFile(
            source_string="- [ ] ping alerts@after 5pm",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "ping alerts@after 5pm"
        assert file.tasks[0].after is None


class TestAfterEscapedOnTasks:
    def test_backticks_prevent_after_parsing(self):
        file = MarkdownFile(
            source_string="- [ ] document `@after` usage",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "document `@after` usage"
        assert file.tasks[0].after is None

    def test_backslash_prevents_after_parsing(self):
        file = MarkdownFile(
            source_string=r"- [ ] document \@after usage",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == r"document \@after usage"
        assert file.tasks[0].after is None

    def test_backticks_with_files_not_parsed(self):
        file = MarkdownFile(
            source_string="- [ ] use `@after file.md` syntax",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "use `@after file.md` syntax"
        assert file.tasks[0].after is None

    def test_backslash_with_files_not_parsed(self):
        file = MarkdownFile(
            source_string=r"- [ ] use \@after file.md syntax",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == r"use \@after file.md syntax"
        assert file.tasks[0].after is None


class TestAfterParsingOnHeaders:
    def test_header_with_bare_after(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Someday @after

                - [ ] rewrite everything in Rust
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "rewrite everything in Rust"
        assert file.tasks[0].after == []

    def test_header_with_after_single_file(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Stage three @after stage_one.md

                - [ ] design the booster separation
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "design the booster separation"
        assert file.tasks[0].after == ["stage_one.md"]

    def test_header_with_after_multiple_files(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Stage three @after stage_one.md stage_two.md

                - [ ] design the booster separation
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].after == ["stage_one.md", "stage_two.md"]

    def test_subsection_inherits_after(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Someday @after

                ## Subtasks

                - [ ] subtask inherits deferral
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].after == []

    def test_new_section_resets_after(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Someday @after

                - [ ] deferred task

                # Now

                - [ ] normal task
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].after == []
        assert file.tasks[1].after is None


class TestAfterParsingFileLevel:
    def test_file_level_bare_after(self):
        file = MarkdownFile(
            source_string=dedent("""\
                @after

                - [ ] all tasks in file are deferred
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].after == []

    def test_file_level_after_with_files(self):
        file = MarkdownFile(
            source_string=dedent("""\
                @after prerequisites.md

                # Tasks

                - [ ] depends on prerequisites
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].after == ["prerequisites.md"]

    def test_file_level_after_anywhere_in_file(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Tasks

                - [ ] still deferred

                @after
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].after == []

    def test_file_level_after_in_middle(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # First section

                - [ ] first task

                @after

                # Second section

                - [ ] second task
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].after == []
        assert file.tasks[1].after == []

    def test_file_level_after_lines_combine(self):
        file = MarkdownFile(
            source_string=dedent("""\
                @after stage_one.md
                @after stage_two.md

                - [ ] depends on both stages
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].after == ["stage_one.md", "stage_two.md"]


class TestAfterOverrides:
    def test_task_overrides_section(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Deferred section @after stage_one.md

                - [ ] inherits section deferral
                - [ ] overrides with own deferral @after stage_two.md
                - [ ] overrides to wait for all @after
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].after == ["stage_one.md"]
        assert file.tasks[1].after == ["stage_two.md"]
        assert file.tasks[2].after == []

    def test_section_overrides_file(self):
        file = MarkdownFile(
            source_string=dedent("""\
                @after stage_one.md

                # Inherits file deferral

                - [ ] inherits from file

                # Overrides @after stage_two.md

                - [ ] inherits from section override

                # Removes deferral @after

                - [ ] now waits for all
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].after == ["stage_one.md"]
        assert file.tasks[1].after == ["stage_two.md"]
        assert file.tasks[2].after == []

    def test_task_overrides_file_level(self):
        file = MarkdownFile(
            source_string=dedent("""\
                @after prerequisites.md

                # Tasks

                - [ ] inherits file deferral
                - [ ] overrides file deferral @after other.md
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].after == ["prerequisites.md"]
        assert file.tasks[1].after == ["other.md"]


class TestAfterPreservesOtherAttributes:
    def test_deferred_task_keeps_priority(self):
        file = MarkdownFile(
            source_string="- [ ] **urgent deferred task** @after",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].priority == Priority.HIGH
        assert file.tasks[0].after == []

    def test_deferred_task_keeps_state(self):
        file = MarkdownFile(
            source_string="- [/] in progress but deferred @after",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].state == State.IN_PROGRESS
        assert file.tasks[0].after == []

    def test_completed_task_can_be_deferred(self):
        file = MarkdownFile(
            source_string="- [X] done but was deferred @after",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].state == State.COMPLETE
        assert file.tasks[0].after == []


class TestFilterDeferredBasic:
    def test_non_deferred_tasks_always_shown(self):
        file = MarkdownFile(
            source_string="- [ ] normal task",
            today=date(2025, 1, 1),
        )
        data = [(file, file.tasks)]
        result = filter_deferred(data, ignore_patterns=())
        assert len(result) == 1
        assert len(result[0][1]) == 1
        assert result[0][1][0].text == "normal task"

    def test_bare_after_hidden_when_incomplete_tasks_exist(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [ ] normal task
                - [ ] deferred task @after
            """),
            today=date(2025, 1, 1),
        )
        data = [(file, file.tasks)]
        result = filter_deferred(data, ignore_patterns=())
        assert len(result[0][1]) == 1
        assert result[0][1][0].text == "normal task"

    def test_bare_after_shown_when_all_complete(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [X] done task
                - [ ] deferred task @after
            """),
            today=date(2025, 1, 1),
        )
        data = [(file, file.tasks)]
        result = filter_deferred(data, ignore_patterns=())
        assert len(result[0][1]) == 2

    def test_bare_after_shown_when_all_cancelled(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [#] cancelled task
                - [ ] deferred task @after
            """),
            today=date(2025, 1, 1),
        )
        data = [(file, file.tasks)]
        result = filter_deferred(data, ignore_patterns=())
        assert len(result[0][1]) == 2

    def test_bare_after_hidden_when_blocked_exists(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [<] blocked task
                - [ ] deferred task @after
            """),
            today=date(2025, 1, 1),
        )
        data = [(file, file.tasks)]
        result = filter_deferred(data, ignore_patterns=())
        assert len(result[0][1]) == 1
        assert result[0][1][0].text == "blocked task"

    def test_bare_after_hidden_when_in_progress_exists(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [/] in progress task
                - [ ] deferred task @after
            """),
            today=date(2025, 1, 1),
        )
        data = [(file, file.tasks)]
        result = filter_deferred(data, ignore_patterns=())
        assert len(result[0][1]) == 1
        assert result[0][1][0].text == "in progress task"


class TestFilterDeferredAcrossFiles:
    def test_bare_after_considers_all_files(self):
        file1 = MarkdownFile(
            source_string="- [ ] task in file 1",
            path="file1.md",
            today=date(2025, 1, 1),
        )
        file2 = MarkdownFile(
            source_string="- [ ] deferred task @after",
            path="file2.md",
            today=date(2025, 1, 1),
        )
        data = [(file1, file1.tasks), (file2, file2.tasks)]
        result = filter_deferred(data, ignore_patterns=())
        assert len(result[0][1]) == 1
        assert len(result[1][1]) == 0

    def test_bare_after_waits_for_tasks_with_file_dependencies(self):
        setup = MarkdownFile(
            source_string="- [X] configure environment",
            path="setup.md",
            today=date(2025, 1, 1),
        )
        implementation = MarkdownFile(
            source_string="- [ ] build the feature @after setup.md",
            path="implementation.md",
            today=date(2025, 1, 1),
        )
        documentation = MarkdownFile(
            source_string="- [ ] write docs @after",
            path="documentation.md",
            today=date(2025, 1, 1),
        )
        release = MarkdownFile(
            source_string="- [ ] publish release @after",
            path="release.md",
            today=date(2025, 1, 1),
        )
        data = [
            (setup, setup.tasks),
            (implementation, implementation.tasks),
            (documentation, documentation.tasks),
            (release, release.tasks),
        ]
        result = filter_deferred(data, ignore_patterns=())
        assert len(result[1][1]) == 1
        assert result[1][1][0].text == "build the feature"
        assert len(result[2][1]) == 0
        assert len(result[3][1]) == 0

    def test_bare_after_shown_when_all_files_complete(self):
        implementation = MarkdownFile(
            source_string="- [X] build the feature",
            path="implementation.md",
            today=date(2025, 1, 1),
        )
        documentation = MarkdownFile(
            source_string="- [ ] write docs @after",
            path="documentation.md",
            today=date(2025, 1, 1),
        )
        release = MarkdownFile(
            source_string="- [ ] publish release @after",
            path="release.md",
            today=date(2025, 1, 1),
        )
        data = [
            (implementation, implementation.tasks),
            (documentation, documentation.tasks),
            (release, release.tasks),
        ]
        result = filter_deferred(data, ignore_patterns=())
        assert len(result[1][1]) == 1
        assert len(result[2][1]) == 1


class TestFilterDeferredWithFileDependencies:
    def test_after_file_hidden_when_dependency_incomplete(self):
        prereq = MarkdownFile(
            source_string="- [ ] prerequisite task",
            path="prereq.md",
            today=date(2025, 1, 1),
        )
        dependent = MarkdownFile(
            source_string="- [ ] depends on prereq @after prereq.md",
            path="dependent.md",
            today=date(2025, 1, 1),
        )
        data = [(prereq, prereq.tasks), (dependent, dependent.tasks)]
        result = filter_deferred(data, ignore_patterns=())
        assert len(result[0][1]) == 1
        assert len(result[1][1]) == 0

    def test_after_file_shown_when_dependency_complete(self):
        prereq = MarkdownFile(
            source_string="- [X] prerequisite task",
            path="prereq.md",
            today=date(2025, 1, 1),
        )
        dependent = MarkdownFile(
            source_string="- [ ] depends on prereq @after prereq.md",
            path="dependent.md",
            today=date(2025, 1, 1),
        )
        data = [(prereq, prereq.tasks), (dependent, dependent.tasks)]
        result = filter_deferred(data, ignore_patterns=())
        assert len(result[1][1]) == 1

    def test_after_multiple_files_all_must_be_complete(self):
        file1 = MarkdownFile(
            source_string="- [X] done in file 1",
            path="stage1.md",
            today=date(2025, 1, 1),
        )
        file2 = MarkdownFile(
            source_string="- [ ] incomplete in file 2",
            path="stage2.md",
            today=date(2025, 1, 1),
        )
        dependent = MarkdownFile(
            source_string="- [ ] needs both @after stage1.md stage2.md",
            path="stage3.md",
            today=date(2025, 1, 1),
        )
        data = [
            (file1, file1.tasks),
            (file2, file2.tasks),
            (dependent, dependent.tasks),
        ]
        result = filter_deferred(data, ignore_patterns=())
        assert len(result[2][1]) == 0

    def test_after_multiple_files_shown_when_all_complete(self):
        file1 = MarkdownFile(
            source_string="- [X] done in file 1",
            path="stage1.md",
            today=date(2025, 1, 1),
        )
        file2 = MarkdownFile(
            source_string="- [X] done in file 2",
            path="stage2.md",
            today=date(2025, 1, 1),
        )
        dependent = MarkdownFile(
            source_string="- [ ] needs both @after stage1.md stage2.md",
            path="stage3.md",
            today=date(2025, 1, 1),
        )
        data = [
            (file1, file1.tasks),
            (file2, file2.tasks),
            (dependent, dependent.tasks),
        ]
        result = filter_deferred(data, ignore_patterns=())
        assert len(result[2][1]) == 1


class TestFilterFrom:
    def test_task_without_from_shown(self):
        file = MarkdownFile(
            source_string="- [ ] normal task",
            today=date(2025, 1, 1),
        )
        data = [(file, file.tasks)]
        result = filter_from(data)
        assert len(result[0][1]) == 1
        assert result[0][1][0].text == "normal task"

    def test_hidden_before_date(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [ ] available now
                - [ ] write up the session notes @from 2025-03-01
            """),
            today=date(2025, 2, 28),
        )
        data = [(file, file.tasks)]
        result = filter_from(data)
        assert len(result[0][1]) == 1
        assert result[0][1][0].text == "available now"

    def test_shown_on_date(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [ ] available now
                - [ ] write up the session notes @from 2025-03-01
            """),
            today=date(2025, 3, 1),
        )
        data = [(file, file.tasks)]
        result = filter_from(data)
        assert len(result[0][1]) == 2
        assert result[0][1][1].text == "write up the session notes"

    def test_from_does_not_hide_finished_tasks(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [X] booked the venue early @from 2025-03-01
                - [#] cancelled the caterer @from 2025-03-01
            """),
            today=date(2025, 2, 28),
        )
        data = [(file, file.tasks)]
        result = filter_from(data)
        assert len(result[0][1]) == 2

    def test_hidden_even_when_overdue(self):
        file = MarkdownFile(
            source_string="- [ ] file the report @due 2025-02-01 @from 2025-03-01",
            today=date(2025, 2, 15),
        )
        data = [(file, file.tasks)]
        result = filter_from(data)
        assert len(result[0][1]) == 0

    def test_shown_overdue_on_date(self):
        file = MarkdownFile(
            source_string="- [ ] file the report @due 2025-02-01 @from 2025-03-01",
            today=date(2025, 3, 1),
        )
        data = [(file, file.tasks)]
        result = filter_from(data)
        assert len(result[0][1]) == 1
        assert result[0][1][0].priority == Priority.OVERDUE

    def test_hidden_inside_imminent_window(self):
        file = MarkdownFile(
            source_string="- [ ] file the report @due 2025-03-10 @from 2025-03-01",
            today=date(2025, 2, 25),
        )
        data = [(file, file.tasks)]
        result = filter_from(data)
        assert len(result[0][1]) == 0

    def test_shown_imminent_on_date(self):
        file = MarkdownFile(
            source_string="- [ ] file the report @due 2025-03-10 @from 2025-03-01",
            today=date(2025, 3, 1),
        )
        data = [(file, file.tasks)]
        result = filter_from(data)
        assert len(result[0][1]) == 1
        assert result[0][1][0].priority == Priority.IMMINENT

    def test_shown_imminent_when_dates_equal(self):
        file = MarkdownFile(
            source_string="- [ ] file the report @due 2025-03-01 @from 2025-03-01",
            today=date(2025, 3, 1),
        )
        data = [(file, file.tasks)]
        result = filter_from(data)
        assert len(result[0][1]) == 1
        assert result[0][1][0].priority == Priority.IMMINENT


class TestCheckDependencies:
    def test_circular_dependency_raises_error(self):
        file1 = MarkdownFile(
            source_string="- [ ] task @after file2.md",
            path="file1.md",
            today=date(2025, 1, 1),
        )
        file2 = MarkdownFile(
            source_string="- [ ] task @after file1.md",
            path="file2.md",
            today=date(2025, 1, 1),
        )
        with pytest.raises(CircularDependencyError):
            check_dependencies([file1, file2], ignore_patterns=(), quiet=True)

    def test_three_way_circular_dependency(self):
        file1 = MarkdownFile(
            source_string="- [ ] task @after file3.md",
            path="file1.md",
            today=date(2025, 1, 1),
        )
        file2 = MarkdownFile(
            source_string="- [ ] task @after file1.md",
            path="file2.md",
            today=date(2025, 1, 1),
        )
        file3 = MarkdownFile(
            source_string="- [ ] task @after file2.md",
            path="file3.md",
            today=date(2025, 1, 1),
        )
        with pytest.raises(CircularDependencyError):
            check_dependencies([file1, file2, file3], ignore_patterns=(), quiet=True)

    def test_self_reference_raises_error(self):
        file1 = MarkdownFile(
            source_string="- [ ] task @after file1.md",
            path="file1.md",
            today=date(2025, 1, 1),
        )
        with pytest.raises(CircularDependencyError):
            check_dependencies([file1], ignore_patterns=(), quiet=True)

    def test_no_error_when_no_cycles(self):
        file1 = MarkdownFile(
            source_string="- [ ] task",
            path="file1.md",
            today=date(2025, 1, 1),
        )
        file2 = MarkdownFile(
            source_string="- [ ] task @after file1.md",
            path="file2.md",
            today=date(2025, 1, 1),
        )
        check_dependencies([file1, file2], ignore_patterns=(), quiet=True)


class TestFilterPhases:
    def test_backticks_prevent_phase_parsing(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Document `@phase` usage

                - [ ] write docs
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].phase is None

    def test_backslash_prevents_phase_parsing(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Document \\@phase usage

                - [ ] write docs
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].phase is None

    def test_second_phase_hidden_when_first_incomplete(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Bugs

                - [ ] fix bug

                # Setup @phase

                - [ ] install dependencies

                # Implementation @phase

                - [ ] write code
            """),
            today=date(2025, 1, 1),
        )
        data = [(file, file.tasks)]
        result = filter_phases(data)
        assert len(result[0][1]) == 2
        assert result[0][1][0].text == "fix bug"
        assert result[0][1][1].text == "install dependencies"

    def test_second_phase_shown_when_first_complete(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Bugs

                - [ ] fix bug

                # Setup @phase

                - [X] install dependencies

                # Implementation @phase

                - [ ] write code
            """),
            today=date(2025, 1, 1),
        )
        data = [(file, file.tasks)]
        result = filter_phases(data)
        assert len(result[0][1]) == 3
        assert result[0][1][0].text == "fix bug"
        assert result[0][1][1].text == "install dependencies"
        assert result[0][1][2].text == "write code"

    def test_phases_are_per_file(self):
        file1 = MarkdownFile(
            source_string=dedent("""\
                # Setup @phase

                - [ ] file1 setup
            """),
            path="file1.md",
            today=date(2025, 1, 1),
        )
        file2 = MarkdownFile(
            source_string=dedent("""\
                # Setup @phase

                - [X] file2 setup

                # Implementation @phase

                - [ ] file2 impl
            """),
            path="file2.md",
            today=date(2025, 1, 1),
        )
        data = [(file1, file1.tasks), (file2, file2.tasks)]
        result = filter_phases(data)
        assert len(result[0][1]) == 1
        assert len(result[1][1]) == 2
        assert result[1][1][1].text == "file2 impl"

    def test_queue_limits_tasks_within_phase(self):
        file = MarkdownFile(
            source_string=dedent("""\
                @queue

                # Setup @phase

                - [ ] first setup task
                - [ ] second setup task

                # Implementation @phase

                - [ ] first impl task
            """),
            today=date(2025, 1, 1),
        )
        data = [(file, file.tasks)]
        result = filter_phases(data)
        result = filter_queue(result)
        assert len(result[0][1]) == 1
        assert result[0][1][0].text == "first setup task"

    def test_empty_phase_skips_to_next(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Setup @phase

                - [X] install dependencies

                ## Configuration @phase

                # Implementation @phase

                - [ ] write code
            """),
            today=date(2025, 1, 1),
        )
        assert file.total_phases == 3
        data = [(file, file.tasks)]
        result = filter_phases(data)
        assert len(result[0][1]) == 2
        texts = [t.text for t in result[0][1]]
        assert "install dependencies" in texts
        assert "write code" in texts
