Deferring tasks improvements.

- [X] what if an \@after file is queried solo on the command line?
- [#] \@after with headers from the current file, not just filenames?
      (decided on \@phase, below)
- [X] \@after combined with --ignore on the command line produces warnings,
      it should check we're not deliberately ignoring

Deferring to another file should be relative to the current file, but it
is not working:

```
(computer)% whatnext
WARNING: tasks/notebooks.md: 'wiki/modelling.md' does not exist
```

- [X] \@after should be relative to the file in question
- [X] \@after filenames should support `~/...` as a shortcut to `$HOME`

`@phase` in a section header creates a dependency chain within the file.
Later sections also tagged with phase are not shown when earlier phases
are incomplete. Non-tagged sections are shown as normal.

- [X] implement \@phase directive for section-level sequencing

Be able to ignore deferring controls to list all incomplete tasks.

- [X] implement --ignore-queue
- [X] implement --ignore-phase
- [X] implement catch-all ignore flag

Deadlines only raise priority as they approach; they never hide a task. A
task that can't be started until a certain date (eg "after the session") is
listed from the moment it is written, cluttering the output until then.

- [X] be able to ignore a task completely until a given date
