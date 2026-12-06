from datetime import date
from textwrap import dedent

from whatnext.models import MarkdownFile, Priority, State


class TestContentFiltering:
    def filtered_content(self, source):
        file = MarkdownFile(
            source=source,
            today=date(2025, 1, 1),
        )
        return "\n".join(
            line
                for _, line in file.relevant_content()
        ) + "\n"

    def test_tasks(self):
        assert self.filtered_content("example/tasks.md") == dedent("""\
            # Get S Done
            - [ ] **come up with better projects** @due 2025-11-01
            - [ ] start third project @due 2026-01-05
            - [ ] _question entire existence_
        """)

    def test_template(self):
        assert self.filtered_content("example/template.md") == dedent("""\
            @notnext this is an example template
            # New Project Template
            - [ ] define project scope
            - [ ] identify stakeholders
            - [ ] create timeline
        """)

    def test_obelisk(self):
        assert self.filtered_content("example/projects/obelisk.md") == dedent("""\
            # Project Obelisk
            ```whatnext
            Something   something    star    gate
            ```
            - [X] **secure desert burial site**
            - [ ] research into runic meaning
            - [/] carve runes into obelisk
            - [ ] **bury obelisk in desert** @due 2026-01-05
            ## Discovery
            ~~~whatnext
            Mess with Jackson
            ~~~
            - [<] watch archaeologists discover (needs time machine) @due 1994-10-28
        """)

    def test_curtain(self):
        assert self.filtered_content("example/projects/curtain.md") == dedent("""\
            # Project Curtain
            @after
            ## Final bow @after ../archived/projects/tangerine.md
            - [ ] Take a bow
            ## Safety @after obelisk.md
            - [ ] Lower the safety curtain
            ## Close the theatre
            - [ ] Escort everyone out
            - [ ] Shut up shop
        """)

    def test_harvest(self):
        assert self.filtered_content("example/projects/harvest.md") == dedent("""\
            # Project Harvest
            - [/] turn compost heap
            - [ ] plan raised bed layout
            - [ ] _buy copper tape for slugs_
            - [ ] **order squash seeds**
            ## **Spring planting**
            - [ ] sow tomato seeds indoors
            - [ ] direct sow carrots
            ## Hardening off
            - [X] move seedlings to cold frame
            ## Autumn
            - [#] enter giant marrow contest (too late)
        """)

    def test_tinsel(self):
        assert self.filtered_content("example/projects/tinsel.md") == dedent("""\
            # Project Tinsel
            - [ ] send Christmas cards @due 2025-12-05
            ## Christmas dinner
            - [ ] book Christmas delivery @due 2025-12-23/3w
            - [ ] _prep the make-ahead gravy_ @due 2025-12-25/1d
            - [ ] **roast the potatoes** @due 2025-12-25/0d
            - [ ] prep sprouts @due 2025-12-25
            ## Afterwards @from 2025-12-26
            - [ ] write thank-you letters
        """)

    def test_tangerine(self):
        assert self.filtered_content(
            "example/archived/projects/tangerine.md"
        ) == dedent("""\
            # Project Tangerine
            - [X] acquire trebuchet plans
            - [X] source counterweight materials
            - [X] build it
            - [#] throw fruit at neighbours (they moved away)
        """)


class TestFileParsing:
    def test_open_task(self):
        file = MarkdownFile(
            source_string="- [ ] open, this task is outstanding",
            today=date(2025, 1, 1),
        )
        assert len(file.tasks) == 1
        assert file.max_task_line_width == 36
        assert file.tasks[0].as_dict() == {
            "heading": None,
            "state": State.OPEN,
            "text": "open, this task is outstanding",
            "priority": Priority.NORMAL,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 1,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_empty_task(self):
        file = MarkdownFile(
            source_string="- [ ]",
            today=date(2025, 1, 1),
        )
        assert len(file.tasks) == 1
        assert file.tasks[0].as_dict() == {
            "heading": None,
            "state": State.OPEN,
            "text": "",
            "priority": Priority.NORMAL,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 1,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_empty_task_with_deadline(self):
        # regex looks for text before @, so this becomes literal text
        file = MarkdownFile(
            source_string="- [ ] @due 2025-06-15",
            today=date(2025, 1, 1),
        )
        assert len(file.tasks) == 1
        assert file.tasks[0].text == "@due 2025-06-15"
        assert file.tasks[0].due is None

    def test_empty_task_with_after(self):
        # regex looks for text before @, so this becomes literal text
        file = MarkdownFile(
            source_string="- [ ] @after other.md",
            today=date(2025, 1, 1),
        )
        assert len(file.tasks) == 1
        assert file.tasks[0].text == "@after other.md"
        assert file.tasks[0].after is None

    def test_empty_task_with_from(self):
        # regex looks for text before @, so this becomes literal text
        file = MarkdownFile(
            source_string="- [ ] @from 2025-03-01",
            today=date(2025, 1, 1),
        )
        assert len(file.tasks) == 1
        assert file.tasks[0].text == "@from 2025-03-01"
        assert file.tasks[0].from_ is None

    def test_text_without_space_after_marker(self):
        file = MarkdownFile(
            source_string="- [ ]text on the marker",
            today=date(2025, 1, 1),
        )
        assert len(file.tasks) == 1
        assert file.tasks[0].text == "text on the marker"

    def test_multiple_spaces_after_marker(self):
        file = MarkdownFile(
            source_string="- [ ]     text away from the marker",
            today=date(2025, 1, 1),
        )
        assert len(file.tasks) == 1
        assert file.tasks[0].text == "text away from the marker"

    def test_in_progress_task(self):
        file = MarkdownFile(
            source_string="- [/] in progress, this task is partially complete",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].as_dict() == {
            "heading": None,
            "state": State.IN_PROGRESS,
            "text": "in progress, this task is partially complete",
            "priority": Priority.NORMAL,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 1,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_complete_task(self):
        file = MarkdownFile(
            source_string="- [X] complete, this task has been finished",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].as_dict() == {
            "heading": None,
            "state": State.COMPLETE,
            "text": "complete, this task has been finished",
            "priority": None,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 1,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_cancelled_task(self):
        file = MarkdownFile(
            source_string="- [#] cancelled, this task has been scratched",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].as_dict() == {
            "heading": None,
            "state": State.CANCELLED,
            "text": "cancelled, this task has been scratched",
            "priority": None,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 1,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_blocked_task(self):
        file = MarkdownFile(
            source_string="- [<] blocked, this task needs more input",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].as_dict() == {
            "heading": None,
            "state": State.BLOCKED,
            "text": "blocked, this task needs more input",
            "priority": Priority.NORMAL,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 1,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_multiline_task(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [ ] Lorem ipsum dolor sit amet,
                      consectetur adipisicing elit,
                      sed do  eiusmod  tempor   incididunt
                      ut labore et     dolore magna aliqua.
            """),
            today=date(2025, 1, 1),
        )
        assert file.max_task_line_width == 43
        assert file.tasks[0].as_dict() == {
            "heading": None,
            "state": State.OPEN,
            "text": (
                "Lorem ipsum dolor sit amet, "
                "consectetur adipisicing elit, "
                "sed do eiusmod tempor incididunt "
                "ut labore et dolore magna aliqua."
            ),
            "priority": Priority.NORMAL,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 1,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_multiline_task_wrong_indent(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [ ] Ut enim ad minim veniam,
                     quis nostrud exercitation ullamco laboris
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].as_dict() == {
            "heading": None,
            "state": State.OPEN,
            "text": "Ut enim ad minim veniam,",
            "priority": Priority.NORMAL,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 1,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_normal_priority(self):
        file = MarkdownFile(
            source_string="- [ ] top, but not urgent, task",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].as_dict() == {
            "heading": None,
            "state": State.OPEN,
            "text": "top, but not urgent, task",
            "priority": Priority.NORMAL,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 1,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_medium_priority(self):
        file = MarkdownFile(
            source_string="- [ ] _semi-urgent task_",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].as_dict() == {
            "heading": None,
            "state": State.OPEN,
            "text": "semi-urgent task",
            "priority": Priority.MEDIUM,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 1,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_high_priority(self):
        file = MarkdownFile(
            source_string="- [ ] **super-urgent task**",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].as_dict() == {
            "heading": None,
            "state": State.OPEN,
            "text": "super-urgent task",
            "priority": Priority.HIGH,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 1,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_priority_from_header_and_precedence(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [/] not a high priority task

                # **do these first**

                - [ ] inherently high priority task, because of the header
                - [ ] **no extra priority, still listed second**

                ## grouped, but still highest priority

                - [X] header priority cascades down

                # more tasks

                - [#] normal priority, new header resets that
            """),
            today=date(2025, 1, 1),
        )
        assert len(file.tasks) == 5
        assert file.tasks[0].as_dict() == {
            "heading": None,
            "state": State.IN_PROGRESS,
            "text": "not a high priority task",
            "priority": Priority.NORMAL,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 1,
            "after": None,
            "phase": None,
            "from_": None,
        }
        assert file.tasks[1].as_dict() == {
            "heading": "# do these first",
            "state": State.OPEN,
            "text": "inherently high priority task, because of the header",
            "priority": Priority.HIGH,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 5,
            "after": None,
            "phase": None,
            "from_": None,
        }
        assert file.tasks[2].as_dict() == {
            "heading": "# do these first",
            "state": State.OPEN,
            "text": "no extra priority, still listed second",
            "priority": Priority.HIGH,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 6,
            "after": None,
            "phase": None,
            "from_": None,
        }
        assert file.tasks[3].as_dict() == {
            "heading": "# do these first / grouped, but still highest priority",
            "state": State.COMPLETE,
            "text": "header priority cascades down",
            "priority": None,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 10,
            "after": None,
            "phase": None,
            "from_": None,
        }
        assert file.tasks[4].as_dict() == {
            "heading": "# more tasks",
            "state": State.CANCELLED,
            "text": "normal priority, new header resets that",
            "priority": None,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 14,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_high_task_under_medium_header(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # _Medium section_

                - [ ] **high priority task**
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].as_dict() == {
            "heading": "# Medium section",
            "state": State.OPEN,
            "text": "high priority task",
            "priority": Priority.HIGH,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 3,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_medium_task_under_high_header(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # **High section**

                - [ ] _medium priority task_
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].as_dict() == {
            "heading": "# High section",
            "state": State.OPEN,
            "text": "medium priority task",
            "priority": Priority.HIGH,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 3,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_medium_subsection_under_high_header(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # **High section**

                ## _Medium subsection_

                - [ ] task in medium subsection
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].as_dict() == {
            "heading": "# High section / Medium subsection",
            "state": State.OPEN,
            "text": "task in medium subsection",
            "priority": Priority.HIGH,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 5,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_simple_deadline(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # version 0.5
                - [ ] complete and release @due 2025-12-05
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].as_dict() == {
            "heading": "# version 0.5",
            "state": State.OPEN,
            "text": "complete and release",
            "priority": Priority.NORMAL,
            "due": date(2025, 12, 5),
            "imminent": date(2025, 11, 21),
            "annotation": None,
            "line": 2,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_deadline_outside_urgency_window_no_priority(self):
        file = MarkdownFile(
            source="example/projects/tinsel.md",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].as_dict() == {
            "heading": "# Project Tinsel",
            "state": State.OPEN,
            "text": "send Christmas cards",
            "priority": Priority.NORMAL,
            "due": date(2025, 12, 5),
            "imminent": date(2025, 11, 21),
            "annotation": None,
            "line": 3,
            "after": None,
            "phase": None,
            "from_": None,
        }
        assert file.tasks[1].as_dict() == {
            "heading": "# Project Tinsel / Christmas dinner",
            "state": State.OPEN,
            "text": "book Christmas delivery",
            "priority": Priority.NORMAL,
            "due": date(2025, 12, 23),
            "imminent": date(2025, 12, 2),
            "annotation": None,
            "line": 7,
            "after": None,
            "phase": None,
            "from_": None,
        }
        assert file.tasks[2].as_dict() == {
            "heading": "# Project Tinsel / Christmas dinner",
            "state": State.OPEN,
            "text": "prep the make-ahead gravy",
            "priority": Priority.NORMAL,
            "due": date(2025, 12, 25),
            "imminent": date(2025, 12, 24),
            "annotation": None,
            "line": 8,
            "after": None,
            "phase": None,
            "from_": None,
        }
        assert file.tasks[3].as_dict() == {
            "heading": "# Project Tinsel / Christmas dinner",
            "state": State.OPEN,
            "text": "roast the potatoes",
            "priority": Priority.NORMAL,
            "due": date(2025, 12, 25),
            "imminent": date(2025, 12, 25),
            "annotation": None,
            "line": 9,
            "after": None,
            "phase": None,
            "from_": None,
        }
        assert file.tasks[4].as_dict() == {
            "heading": "# Project Tinsel / Christmas dinner",
            "state": State.OPEN,
            "text": "prep sprouts",
            "priority": Priority.NORMAL,
            "due": date(2025, 12, 25),
            "imminent": date(2025, 12, 11),
            "annotation": None,
            "line": 10,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_deadline_inside_urgency_gains_imminent_priority(self):
        file = MarkdownFile(
            source="example/projects/tinsel.md",
            today=date(2025, 12, 15),
        )
        assert file.tasks[0].priority == Priority.OVERDUE
        assert file.tasks[1].priority == Priority.IMMINENT
        assert file.tasks[2].priority == Priority.NORMAL
        assert file.tasks[3].priority == Priority.NORMAL
        assert file.tasks[4].priority == Priority.IMMINENT

    def test_deadline_inside_urgency_regains_priority(self):
        file = MarkdownFile(
            source="example/projects/tinsel.md",
            today=date(2025, 12, 24),
        )
        assert file.tasks[0].priority == Priority.OVERDUE
        assert file.tasks[1].priority == Priority.OVERDUE
        assert file.tasks[2].priority == Priority.MEDIUM
        assert file.tasks[3].priority == Priority.NORMAL
        assert file.tasks[4].priority == Priority.IMMINENT

    def test_deadline_past_deadline_always_overdue(self):
        file = MarkdownFile(
            source="example/projects/tinsel.md",
            today=date(2025, 12, 26),
        )
        assert file.tasks[0].priority == Priority.OVERDUE
        assert file.tasks[1].priority == Priority.OVERDUE
        assert file.tasks[2].priority == Priority.OVERDUE
        assert file.tasks[3].priority == Priority.OVERDUE
        assert file.tasks[4].priority == Priority.OVERDUE

    def test_invalid_date_ignored(self):
        file = MarkdownFile(
            source_string="- [ ] task with bad date @due 2025-13-45",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].as_dict() == {
            "heading": None,
            "state": State.OPEN,
            "text": "task with bad date @due 2025-13-45",
            "priority": Priority.NORMAL,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 1,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_non_date_format_ignored(self):
        file = MarkdownFile(
            source_string="- [ ] task with text @due december-25",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].as_dict() == {
            "heading": None,
            "state": State.OPEN,
            "text": "task with text @due december-25",
            "priority": Priority.NORMAL,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 1,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_invalid_urgency_invalidates_deadline(self):
        file = MarkdownFile(
            source_string="- [ ] promote Random Task @due 2025-12-15/3m",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].as_dict() == {
            "heading": None,
            "state": State.OPEN,
            "text": "promote Random Task @due 2025-12-15/3m",
            "priority": Priority.NORMAL,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 1,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_last_due_wins(self):
        file = MarkdownFile(
            source_string="- [ ] file the report @due 2025-03-01 @due 2025-04-01",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "file the report @due 2025-03-01"
        assert file.tasks[0].due == date(2025, 4, 1)

    def test_due_followed_by_text_is_text(self):
        file = MarkdownFile(
            source_string="- [ ] the report @due 2025-03-20 was late",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "the report @due 2025-03-20 was late"
        assert file.tasks[0].due is None

    def test_bare_date_is_text(self):
        file = MarkdownFile(
            source_string="- [ ] this task is about Christmas @2025-12-15",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].as_dict() == {
            "heading": None,
            "state": State.OPEN,
            "text": "this task is about Christmas @2025-12-15",
            "priority": Priority.NORMAL,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 1,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_backticks_prevent_deadline_parsing(self):
        file = MarkdownFile(
            source_string="- [ ] document `@due 2025-12-15` format",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "document `@due 2025-12-15` format"
        assert file.tasks[0].due is None

    def test_backslash_prevents_deadline_parsing(self):
        file = MarkdownFile(
            source_string=r"- [ ] document \@due 2025-12-15 format",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == r"document \@due 2025-12-15 format"
        assert file.tasks[0].due is None

    def test_backticks_with_urgency_not_parsed(self):
        file = MarkdownFile(
            source_string="- [ ] use `@due 2025-12-15/2w` syntax",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "use `@due 2025-12-15/2w` syntax"
        assert file.tasks[0].due is None

    def test_backslash_with_urgency_not_parsed(self):
        file = MarkdownFile(
            source_string=r"- [ ] use \@due 2025-12-15/2w syntax",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == r"use \@due 2025-12-15/2w syntax"
        assert file.tasks[0].due is None

    def test_header_with_due(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Christmas dinner @due 2025-12-25

                - [ ] prep sprouts
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].heading == "# Christmas dinner"
        assert file.tasks[0].due == date(2025, 12, 25)
        assert file.tasks[0].imminent == date(2025, 12, 11)

    def test_header_with_due_and_urgency(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Christmas dinner @due 2025-12-25/1d

                - [ ] prep the make-ahead gravy
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].due == date(2025, 12, 25)
        assert file.tasks[0].imminent == date(2025, 12, 24)

    def test_header_with_emphasis_and_due(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # **Christmas dinner** @due 2025-12-25

                - [ ] prep sprouts
            """),
            today=date(2025, 12, 20),
        )
        assert file.tasks[0].heading == "# Christmas dinner"
        assert file.tasks[0].due == date(2025, 12, 25)
        assert file.tasks[0].priority == Priority.HIGH

    def test_subsection_inherits_due(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Christmas dinner @due 2025-12-25

                ## Vegetables

                - [ ] prep sprouts
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].due == date(2025, 12, 25)

    def test_new_section_resets_due(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Christmas dinner @due 2025-12-25

                - [ ] prep sprouts

                # Someday

                - [ ] learn to juggle
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].due == date(2025, 12, 25)
        assert file.tasks[1].due is None

    def test_file_level_due(self):
        file = MarkdownFile(
            source_string=dedent("""\
                @due 2025-12-25

                - [ ] prep sprouts
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].due == date(2025, 12, 25)

    def test_file_level_due_anywhere_in_file(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # First section

                - [ ] first task

                @due 2025-12-25

                # Second section

                - [ ] second task
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].due == date(2025, 12, 25)
        assert file.tasks[1].due == date(2025, 12, 25)

    def test_repeated_file_level_due_uses_first(self):
        file = MarkdownFile(
            source_string=dedent("""\
                @due 2025-12-25
                @due 2025-12-31

                - [ ] prep sprouts
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].due == date(2025, 12, 25)

    def test_task_due_overrides_section(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Christmas dinner @due 2025-12-25

                - [ ] prep sprouts
                - [ ] roast the potatoes @due 2025-12-25/0d
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].imminent == date(2025, 12, 11)
        assert file.tasks[1].due == date(2025, 12, 25)
        assert file.tasks[1].imminent == date(2025, 12, 25)

    def test_section_due_overrides_file(self):
        file = MarkdownFile(
            source_string=dedent("""\
                @due 2025-12-25

                # Inherits file date

                - [ ] inherits from file

                # Overrides @due 2025-12-31

                - [ ] inherits from section override
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].due == date(2025, 12, 25)
        assert file.tasks[1].due == date(2025, 12, 31)

    def test_task_due_overrides_file(self):
        file = MarkdownFile(
            source_string=dedent("""\
                @due 2025-12-25

                - [ ] inherits file date
                - [ ] overrides file date @due 2025-12-31
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].due == date(2025, 12, 25)
        assert file.tasks[1].due == date(2025, 12, 31)


class TestAnnotationParsing:
    def test_annotations_associated_with_headings(self):
        file = MarkdownFile(
            source="example/projects/obelisk.md",
            today=date(2025, 1, 1),
        )
        assert len(file.tasks) == 5
        assert file.tasks[0].as_dict() == {
            "heading": "# Project Obelisk",
            "state": State.COMPLETE,
            "text": "secure desert burial site",
            "priority": None,
            "due": None,
            "imminent": None,
            "annotation": "Something something star gate",
            "line": 7,
            "after": None,
            "phase": None,
            "from_": None,
        }
        assert file.tasks[1].as_dict() == {
            "heading": "# Project Obelisk",
            "state": State.OPEN,
            "text": "research into runic meaning",
            "priority": Priority.NORMAL,
            "due": None,
            "imminent": None,
            "annotation": "Something something star gate",
            "line": 8,
            "after": None,
            "phase": None,
            "from_": None,
        }
        assert file.tasks[2].as_dict() == {
            "heading": "# Project Obelisk",
            "state": State.IN_PROGRESS,
            "text": "carve runes into obelisk",
            "priority": Priority.NORMAL,
            "due": None,
            "imminent": None,
            "annotation": "Something something star gate",
            "line": 9,
            "after": None,
            "phase": None,
            "from_": None,
        }
        assert file.tasks[3].as_dict() == {
            "heading": "# Project Obelisk",
            "state": State.OPEN,
            "text": "bury obelisk in desert",
            "priority": Priority.NORMAL,
            "due": date(2026, 1, 5),
            "imminent": date(2025, 12, 22),
            "annotation": "Something something star gate",
            "line": 10,
            "after": None,
            "phase": None,
            "from_": None,
        }
        assert file.tasks[4].as_dict() == {
            "heading": "# Project Obelisk / Discovery",
            "state": State.BLOCKED,
            "text": "watch archaeologists discover (needs time machine)",
            "priority": Priority.OVERDUE,
            "due": date(1994, 10, 28),
            "imminent": date(1994, 10, 14),
            "annotation": "Mess with Jackson",
            "line": 21,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_other_fenced_blocks_ignored(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Only 'whatnext' blocks

                ```
                notes notes notes
                ```

                - [ ] not this one

                ##

                ```python
                print("hello")
                ```

                - [ ] not this one either
            """),
            today=date(2025, 1, 1),
        )
        assert len(file.tasks) == 2
        assert file.tasks[0].as_dict() == {
            "heading": "# Only 'whatnext' blocks",
            "state": State.OPEN,
            "text": "not this one",
            "priority": Priority.NORMAL,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 7,
            "after": None,
            "phase": None,
            "from_": None,
        }
        assert file.tasks[1].as_dict() == {
            "heading": "# Only 'whatnext' blocks",
            "state": State.OPEN,
            "text": "not this one either",
            "priority": Priority.NORMAL,
            "due": None,
            "imminent": None,
            "annotation": None,
            "line": 15,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_multiple_annotations_combine(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Shattered thoughts

                ```whatnext
                notes notes notes
                ```

                ```whatnext
                more notes
                ```

                - [ ] something about notes

                ```whatnext
                what are this?
                ```

                - [ ] are this?
            """),
            today=date(2025, 1, 1),
        )
        assert len(file.tasks) == 2
        assert file.tasks[0].as_dict() == {
            "heading": "# Shattered thoughts",
            "state": State.OPEN,
            "text": "something about notes",
            "priority": Priority.NORMAL,
            "due": None,
            "imminent": None,
            "annotation": "notes notes notes more notes what are this?",
            "line": 11,
            "after": None,
            "phase": None,
            "from_": None,
        }
        assert file.tasks[1].as_dict() == {
            "heading": "# Shattered thoughts",
            "state": State.OPEN,
            "text": "are this?",
            "priority": Priority.NORMAL,
            "due": None,
            "imminent": None,
            "annotation": "notes notes notes more notes what are this?",
            "line": 17,
            "after": None,
            "phase": None,
            "from_": None,
        }

    def test_directives_inside_annotation_are_text(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Tasks

                ```whatnext
                @queue
                @notnext
                @stop
                @include included.md
                @after
                @from 2025-03-01
                @due 2025-12-25
                ```

                - [ ] first task
                - [ ] second task
            """),
            path="tests/including/probe.md",
            today=date(2025, 1, 1),
        )
        assert file.queue is False
        assert file.notnext is False
        assert [task.text for task in file.tasks] == [
            "first task",
            "second task",
        ]
        assert file.tasks[0].after is None
        assert file.tasks[0].from_ is None
        assert file.tasks[0].due is None
        assert file.tasks[0].annotation == (
            "@queue @notnext @stop @include included.md "
            "@after @from 2025-03-01 @due 2025-12-25"
        )

    def test_directives_inside_quotes_and_code_ignored(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Tasks

                ```
                @queue
                @notnext
                @stop
                @include included.md
                @after
                @from 2025-03-01
                @due 2025-12-25
                ```

                ```python
                @queue
                @notnext
                @stop
                @include included.md
                @after
                @from 2025-03-01
                @due 2025-12-25
                ```

                > @queue
                > @notnext
                > @stop
                > @include included.md
                > @after
                > @from 2025-03-01
                > @due 2025-12-25

                    @queue
                    @notnext
                    @stop
                    @include included.md
                    @after
                    @from 2025-03-01
                    @due 2025-12-25

                - [ ] first task
                - [ ] second task
            """),
            path="tests/including/probe.md",
            today=date(2025, 1, 1),
        )
        assert file.queue is False
        assert file.notnext is False
        assert [task.text for task in file.tasks] == [
            "first task",
            "second task",
        ]
        assert file.tasks[0].after is None
        assert file.tasks[0].from_ is None
        assert file.tasks[0].due is None
        assert file.tasks[0].annotation is None


class TestNotnextParsing:
    def test_file_without_notnext(self):
        file = MarkdownFile(
            source_string="- [ ] normal task",
            today=date(2025, 1, 1),
        )
        assert file.notnext is False

    def test_file_with_notnext_at_start(self):
        file = MarkdownFile(
            source_string=dedent("""\
                @notnext

                # Example tasks

                - [ ] this file will not be included
            """),
            today=date(2025, 1, 1),
        )
        assert file.notnext is True
        assert len(file.tasks) == 1

    def test_file_with_notnext_after_content(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Example tasks

                - [ ] this file will not be included

                @notnext
            """),
            today=date(2025, 1, 1),
        )
        assert file.notnext is True

    def test_file_with_notnext_and_explanation(self):
        file = MarkdownFile(
            source_string=dedent("""\
                @notnext for many reasons

                # Example tasks

                - [ ] this file will not be included
            """),
            today=date(2025, 1, 1),
        )
        assert file.notnext is True
        assert len(file.tasks) == 1

    def test_file_with_notnext_between_sections(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Section one

                - [ ] task one

                @notnext ignores the whole file, not just after the marker

                # Section two

                - [ ] task two
            """),
            today=date(2025, 1, 1),
        )
        assert file.notnext is True
        assert len(file.tasks) == 2

    def test_notnext_must_be_on_own_line(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Tasks

                - [ ] something @notnext something else
            """),
            today=date(2025, 1, 1),
        )
        assert file.notnext is False

    def test_escaped_notnext_in_backticks(self):
        file = MarkdownFile(
            source_string=dedent("""\
                Use `@notnext` to hide a file.

                - [ ] first task
            """),
            today=date(2025, 1, 1),
        )
        assert file.notnext is False

    def test_escaped_notnext_with_backslash(self):
        file = MarkdownFile(
            source_string=dedent("""\
                Use \\@notnext to hide a file.

                - [ ] first task
            """),
            today=date(2025, 1, 1),
        )
        assert file.notnext is False


class TestQueueParsing:
    def test_file_without_queue(self):
        file = MarkdownFile(
            source_string="- [ ] normal task",
            today=date(2025, 1, 1),
        )
        assert file.queue is False

    def test_file_with_queue(self):
        file = MarkdownFile(
            source_string=dedent("""\
                @queue

                - [ ] first task
                - [ ] second task
            """),
            today=date(2025, 1, 1),
        )
        assert file.queue is True

    def test_queue_anywhere_in_file(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Tasks

                - [ ] first task

                @queue
            """),
            today=date(2025, 1, 1),
        )
        assert file.queue is True

    def test_escaped_queue_in_backticks(self):
        file = MarkdownFile(
            source_string=dedent("""\
                Use `@queue` to limit output.

                - [ ] first task
            """),
            today=date(2025, 1, 1),
        )
        assert file.queue is False

    def test_escaped_queue_with_backslash(self):
        file = MarkdownFile(
            source_string=dedent("""\
                Use \\@queue to limit output.

                - [ ] first task
            """),
            today=date(2025, 1, 1),
        )
        assert file.queue is False

    def test_queue_must_be_on_own_line(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Tasks

                - [ ] something @queue something else
            """),
            today=date(2025, 1, 1),
        )
        assert file.queue is False


class TestStopParsing:
    def test_tasks_after_stop_are_dropped(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Tasks

                - [ ] first task
                - [ ] second task

                @stop

                - [ ] ignored task
            """),
            today=date(2025, 1, 1),
        )
        assert [task.text for task in file.tasks] == [
            "first task",
            "second task",
        ]


class TestFromParsing:
    def test_task_without_from(self):
        file = MarkdownFile(
            source_string="- [ ] normal task",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "normal task"
        assert file.tasks[0].from_ is None

    def test_task_with_from(self):
        file = MarkdownFile(
            source_string="- [ ] write up the session notes @from 2025-03-01",
            today=date(2025, 1, 1),
        )
        assert len(file.tasks) == 1
        assert file.tasks[0].text == "write up the session notes"
        assert file.tasks[0].from_ == date(2025, 3, 1)

    def test_invalid_date_is_text(self):
        file = MarkdownFile(
            source_string="- [ ] task with bad date @from 2025-13-45",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "task with bad date @from 2025-13-45"
        assert file.tasks[0].from_ is None

    def test_non_date_is_text(self):
        file = MarkdownFile(
            source_string="- [ ] task with text @from march",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "task with text @from march"
        assert file.tasks[0].from_ is None

    def test_missing_date_is_text(self):
        file = MarkdownFile(
            source_string="- [ ] task without date @from",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "task without date @from"
        assert file.tasks[0].from_ is None

    def test_last_from_wins(self):
        file = MarkdownFile(
            source_string="- [ ] book the venue @from 2025-03-01 @from 2025-04-01",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "book the venue @from 2025-03-01"
        assert file.tasks[0].from_ == date(2025, 4, 1)

    def test_line_order_due_then_from(self):
        file = MarkdownFile(
            source_string="- [ ] file the report @due 2025-03-20 @from 2025-03-01",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "file the report"
        assert file.tasks[0].due == date(2025, 3, 20)
        assert file.tasks[0].from_ == date(2025, 3, 1)

    def test_line_order_from_then_due(self):
        file = MarkdownFile(
            source_string="- [ ] file the report @from 2025-03-01 @due 2025-03-20",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "file the report"
        assert file.tasks[0].due == date(2025, 3, 20)
        assert file.tasks[0].from_ == date(2025, 3, 1)

    def test_from_followed_by_text_is_text(self):
        file = MarkdownFile(
            source_string="- [ ] move the deadline @from 2025-03-01 onwards",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "move the deadline @from 2025-03-01 onwards"
        assert file.tasks[0].from_ is None

    def test_from_must_start_a_word(self):
        file = MarkdownFile(
            source_string="- [ ] email user@from 2025-03-01",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "email user@from 2025-03-01"
        assert file.tasks[0].from_ is None

    def test_escaped_from_in_backticks(self):
        file = MarkdownFile(
            source_string="- [ ] document `@from 2025-03-01` usage",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == "document `@from 2025-03-01` usage"
        assert file.tasks[0].from_ is None

    def test_escaped_from_with_backslash(self):
        file = MarkdownFile(
            source_string=r"- [ ] document \@from 2025-03-01 usage",
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].text == r"document \@from 2025-03-01 usage"
        assert file.tasks[0].from_ is None

    def test_header_with_from(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # After the session @from 2025-03-01

                - [ ] write up the session notes
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].heading == "# After the session"
        assert file.tasks[0].from_ == date(2025, 3, 1)

    def test_header_with_emphasis_and_from(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # **After the session** @from 2025-03-01

                - [ ] write up the session notes
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].heading == "# After the session"
        assert file.tasks[0].from_ == date(2025, 3, 1)
        assert file.tasks[0].priority == Priority.HIGH

    def test_subsection_inherits_from(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # After the session @from 2025-03-01

                ## Notes

                - [ ] write up the session notes
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].from_ == date(2025, 3, 1)

    def test_new_section_resets_from(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # After the session @from 2025-03-01

                - [ ] write up the session notes

                # Now

                - [ ] prepare the slides
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].from_ == date(2025, 3, 1)
        assert file.tasks[1].from_ is None

    def test_file_level_from(self):
        file = MarkdownFile(
            source_string=dedent("""\
                @from 2025-03-01

                - [ ] write up the session notes
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].from_ == date(2025, 3, 1)

    def test_file_level_from_anywhere_in_file(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # First section

                - [ ] first task

                @from 2025-03-01

                # Second section

                - [ ] second task
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].from_ == date(2025, 3, 1)
        assert file.tasks[1].from_ == date(2025, 3, 1)

    def test_repeated_file_level_from_uses_first(self):
        file = MarkdownFile(
            source_string=dedent("""\
                @from 2025-03-01
                @from 2025-04-01

                - [ ] write up the session notes
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].from_ == date(2025, 3, 1)

    def test_task_overrides_section(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # After the session @from 2025-03-01

                - [ ] inherits section date
                - [ ] overrides with own date @from 2025-04-01
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].from_ == date(2025, 3, 1)
        assert file.tasks[1].from_ == date(2025, 4, 1)

    def test_section_overrides_file(self):
        file = MarkdownFile(
            source_string=dedent("""\
                @from 2025-03-01

                # Inherits file date

                - [ ] inherits from file

                # Overrides @from 2025-04-01

                - [ ] inherits from section override
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].from_ == date(2025, 3, 1)
        assert file.tasks[1].from_ == date(2025, 4, 1)

    def test_task_overrides_file(self):
        file = MarkdownFile(
            source_string=dedent("""\
                @from 2025-03-01

                - [ ] inherits file date
                - [ ] overrides file date @from 2025-04-01
            """),
            today=date(2025, 1, 1),
        )
        assert file.tasks[0].from_ == date(2025, 3, 1)
        assert file.tasks[1].from_ == date(2025, 4, 1)


class TestIncludeParsing:
    def test_included_tasks_substituted_at_directive(self):
        file = MarkdownFile(
            source="tests/including/list.md",
            today=date(2025, 1, 1),
        )
        assert [task.text for task in file.tasks] == [
            "first in list",
            "from the included file",
            "last in list",
        ]

    def test_including_empty_file_contributes_nothing(self):
        file = MarkdownFile(
            source="tests/including/includes-empty.md",
            today=date(2025, 1, 1),
        )
        assert [task.text for task in file.tasks] == ["only task"]

    def test_included_file_can_itself_include(self):
        file = MarkdownFile(
            source="tests/including/chain-a.md",
            today=date(2025, 1, 1),
        )
        assert [task.text for task in file.tasks] == [
            "task in a",
            "task in b",
            "task in c",
        ]

    def test_circular_include_silently_skips_already_present(self):
        file = MarkdownFile(
            source="tests/including/loop-a.md",
            today=date(2025, 1, 1),
        )
        assert [task.text for task in file.tasks] == [
            "task in a",
            "task in b",
        ]
        assert file.warnings == []

    def test_bare_include_is_silent_no_op(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [ ] real task
                @include
            """),
            path="tests/including/probe.md",
            today=date(2025, 1, 1),
        )
        assert [task.text for task in file.tasks] == ["real task"]
        assert file.warnings == []

    def test_included_queue_does_not_apply_to_parent(self):
        file = MarkdownFile(
            source="tests/including/transitive.md",
            today=date(2025, 1, 1),
        )
        assert file.queue is False
        assert [task.text for task in file.tasks] == [
            "parent task",
            "child one",
            "child two",
        ]

    def test_included_notnext_does_not_apply_to_parent(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [ ] parent task
                @include notnext.md
            """),
            path="tests/including/probe.md",
            today=date(2025, 1, 1),
        )
        assert file.notnext is False
        assert [task.text for task in file.tasks] == [
            "parent task",
            "hidden template task",
        ]

    def test_included_file_after_does_not_defer_parent(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [ ] parent task
                @include file-after.md
            """),
            path="tests/including/probe.md",
            today=date(2025, 1, 1),
        )
        assert [task.text for task in file.tasks] == [
            "parent task",
            "child task",
        ]
        assert [task.after for task in file.tasks] == [None, None]

    def test_included_file_after_with_dependency_does_not_defer_parent(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [ ] parent task
                @include file-after-deps.md
            """),
            path="tests/including/probe.md",
            today=date(2025, 1, 1),
        )
        assert [task.text for task in file.tasks] == [
            "parent task",
            "child task",
        ]
        assert [task.after for task in file.tasks] == [None, None]

    def test_included_task_after_is_preserved(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [ ] parent task
                @include subdir/deferring.md
            """),
            path="tests/including/probe.md",
            today=date(2025, 1, 1),
        )
        assert [task.text for task in file.tasks] == [
            "parent task",
            "deferred child",
        ]
        assert file.tasks[1].after == ["tests/including/sibling.md"]

    def test_included_phase_is_preserved(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [ ] parent task
                @include phased.md
            """),
            path="tests/including/probe.md",
            today=date(2025, 1, 1),
        )
        assert file.total_phases == 1
        assert [task.phase for task in file.tasks] == [None, 1]

    def test_included_file_from_does_not_apply_to_parent(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [ ] parent task
                @include file-from.md
            """),
            path="tests/including/probe.md",
            today=date(2025, 1, 1),
        )
        assert [task.text for task in file.tasks] == [
            "parent task",
            "child task",
        ]
        assert [task.from_ for task in file.tasks] == [None, None]

    def test_included_task_from_is_preserved(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [ ] parent task
                @include from.md
            """),
            path="tests/including/probe.md",
            today=date(2025, 1, 1),
        )
        assert [task.text for task in file.tasks] == [
            "parent task",
            "later child",
        ]
        assert [task.from_ for task in file.tasks] == [None, date(2025, 3, 1)]

    def test_included_file_due_does_not_apply_to_parent(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [ ] parent task
                @include file-due.md
            """),
            path="tests/including/probe.md",
            today=date(2025, 1, 1),
        )
        assert [task.text for task in file.tasks] == [
            "parent task",
            "child task",
        ]
        assert [task.due for task in file.tasks] == [None, None]

    def test_included_stop_does_not_apply_to_parent(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [ ] parent task
                @include stop.md
                - [ ] parent task after include
            """),
            path="tests/including/probe.md",
            today=date(2025, 1, 1),
        )
        assert [task.text for task in file.tasks] == [
            "parent task",
            "child before stop",
            "parent task after include",
        ]

    def test_included_unclosed_fence_does_not_apply_to_parent(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [ ] parent task
                @include unclosed-fence.md
                - [ ] parent task after include
            """),
            path="tests/including/probe.md",
            today=date(2025, 1, 1),
        )
        assert [task.text for task in file.tasks] == [
            "parent task",
            "child task",
            "parent task after include",
        ]

    def test_included_fences_behave_as_in_any_file(self):
        file = MarkdownFile(
            source_string=dedent("""\
                - [ ] parent task
                @include fenced.md
            """),
            path="tests/including/probe.md",
            today=date(2025, 1, 1),
        )
        assert file.queue is False
        assert file.notnext is False
        assert [task.text for task in file.tasks] == [
            "parent task",
            "child task",
        ]
        assert file.tasks[0].annotation is None
        assert file.tasks[1].annotation == "a note about the child"
        assert file.tasks[1].after is None
        assert file.tasks[1].from_ is None
        assert file.tasks[1].due is None

    def test_diamond_include_present_file_included_once(self):
        file = MarkdownFile(
            source="tests/including/diamond-a.md",
            today=date(2025, 1, 1),
        )
        assert [task.text for task in file.tasks] == [
            "task in a",
            "task in b",
            "task in d",
            "task in c",
        ]

    def test_escaped_include_in_backticks(self):
        file = MarkdownFile(
            source_string=dedent("""\
                Use `@include included.md` to pull a file in.

                - [ ] first task
            """),
            path="tests/including/probe.md",
            today=date(2025, 1, 1),
        )
        assert [task.text for task in file.tasks] == ["first task"]

    def test_escaped_include_with_backslash(self):
        file = MarkdownFile(
            source_string=dedent("""\
                Use \\@include included.md to pull a file in.

                - [ ] first task
            """),
            path="tests/including/probe.md",
            today=date(2025, 1, 1),
        )
        assert [task.text for task in file.tasks] == ["first task"]

    def test_include_must_be_on_own_line(self):
        file = MarkdownFile(
            source_string=dedent("""\
                # Tasks

                - [ ] something @include included.md something else
            """),
            path="tests/including/probe.md",
            today=date(2025, 1, 1),
        )
        assert [task.text for task in file.tasks] == [
            "something @include included.md something else"
        ]
