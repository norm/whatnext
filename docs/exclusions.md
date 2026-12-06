# Excluding files

If you need to ignore tasks from a file (or three), but don't want to keep
typing out the `--ignore` option, there are three ways of doing this.


## Exclude part of a file

To stop tasks being read after some point in a file, add this directive on a
line by itself:

```markdown
@stop
```

This is useful for "commenting out" tasks, or including other task-formatted
text separate from actual tasks.


## Exclude a single file

To have a file declare itself not suitable for finding tasks within,
add this directive anywhere in the file:

```markdown
@notnext [explanation if necessary]
```

## Exclude multiple files

You can include a `.whatnext` file in the directory being examined for tasks:

```toml
# not considered in any summaries
ignore = [
    'README.md',
    'tasks.md',
    'docs/usage.md',
]
```

If you need to store it somewhere else, or have it be a different
filename, you can use the `--config` option, or set the location
in the environment variable `WHATNEXT_CONFIG`.

## Overriding exclusions

Explicitly naming a file on the command line will show its tasks
regardless of `@notnext` or ignore patterns. This allows you to
query a specific file when needed without removing the exclusion.
