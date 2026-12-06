bats_require_minimum_version 1.5.0

setup_file() {
    echo "- [ ] complete task" > /tmp/whatnext-test-prereq.md
}

teardown_file() {
    rm -f /tmp/whatnext-test-prereq.md
}

@test "circular dependency exits with error" {
    run --separate-stderr \
        whatnext \
            tests/deferring/circular-a.md \
            tests/deferring/circular-b.md

    expected_stderr=$(sed -e 's/^        //' <<"        EOF"
        ERROR: Circular dependency: circular-a.md -> circular-b.md -> circular-a.md
        EOF
    )
    diff -u <(echo "$expected_stderr") <(echo "$stderr")
    [ $status -eq 1 ]
}

@test "warning on nonexistent file dependency" {
    run --separate-stderr \
        whatnext \
            tests/deferring/missing-dep.md

    expected_stderr=$(sed -e 's/^        //' <<"        EOF"
        WARNING: tests/deferring/missing-dep.md: 'nonexistent.md' does not exist
        EOF
    )
    diff -u <(echo "$expected_stderr") <(echo "$stderr")
    [ $status -eq 0 ]
}

@test "all errors and warnings shown" {
    run --separate-stderr \
        whatnext \
            tests/deferring

    expected_stderr=$(sed -e 's/^        //' <<"        EOF"
        WARNING: @phase has no meaning except in a header
        WARNING: duplicate-warnings.md: 'missing-a.md' does not exist
        WARNING: duplicate-warnings.md: 'missing-b.md' does not exist
        WARNING: missing-dep.md: 'nonexistent.md' does not exist
        ERROR: Circular dependency: circular-a.md -> circular-b.md -> circular-a.md
        EOF
    )
    diff -u <(echo "$expected_stderr") <(echo "$stderr")
    [ $status -eq 1 ]
}

@test "warnings are not duplicated" {
    run --separate-stderr \
        whatnext \
            tests/deferring/duplicate-warnings.md

    expected_stderr=$(sed -e 's/^        //' <<"        EOF"
        WARNING: tests/deferring/duplicate-warnings.md: 'missing-a.md' does not exist
        WARNING: tests/deferring/duplicate-warnings.md: 'missing-b.md' does not exist
        EOF
    )
    diff -u <(echo "$expected_stderr") <(echo "$stderr")
    [ $status -eq 0 ]
}

@test "warning suppresseds" {
    run --separate-stderr \
        whatnext \
            --quiet \
            tests/deferring/missing-dep.md

    diff -u <(echo "") <(echo "$stderr")
    [ $status -eq 0 ]
}

@test "deferred tasks hidden by default" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/regular.md:
            - [ ] do the thing
        EOF
    )

    run whatnext tests/deferring/regular.md tests/deferring/deferred.md
    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "tasks shown when file queried directly" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/bare-after.md:
            - [ ] do this last
        EOF
    )

    # nothing else is outstanding (as nothing else was loaded),
    # so the contents should be shown
    run whatnext tests/deferring/bare-after.md
    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "after can be ignored" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/deferred.md:
            - [ ] wait for regular
        tests/deferring/regular.md:
            - [ ] do the thing
        EOF
    )

    run whatnext --ignore-after tests/deferring/regular.md tests/deferring/deferred.md
    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "dependency treated as satisfied when file is deliberately ignored" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/deferred.md:
            - [ ] wait for regular
        EOF
    )

    run --separate-stderr \
        whatnext \
            --ignore regular.md \
            tests/deferring/deferred.md

    diff -u <(echo "$expected_output") <(echo "$output")
    diff -u <(echo "") <(echo "$stderr")
    [ $status -eq 0 ]
}

@test "after resolves bare filename relative to file" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/samename.md:
            - [ ] incomplete task at root
        tests/deferring/subdir/needs-sibling.md:
            - [ ] depends on sibling
        EOF
    )

    run --separate-stderr \
        whatnext \
            tests/deferring/subdir/needs-sibling.md \
            tests/deferring/subdir/samename.md \
            tests/deferring/samename.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "after resolves path descending into subdirectory" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/needs-subdir-file.md:
            - [ ] depends on subdir file
        EOF
    )

    run --separate-stderr \
        whatnext \
            tests/deferring/needs-subdir-file.md \
            tests/deferring/subdir/target.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "after resolves path ascending to parent directory" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/subdir/needs-parent.md:
            - [ ] depends on parent file
        EOF
    )

    run --separate-stderr \
        whatnext \
            tests/deferring/subdir/needs-parent.md \
            tests/deferring/root-target.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "after resolves absolute path" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        /tmp/whatnext-test-prereq.md:
            - [ ] complete task
        EOF
    )

    run --separate-stderr \
        whatnext \
            tests/deferring/needs-absolute.md \
            /tmp/whatnext-test-prereq.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "phase sections filter later phases" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/phases.md:
            # Bugs
            - [ ] fix bug
            # New feature [phase 1/3]
            - [ ] install dependencies
        EOF
    )

    run --separate-stderr \
        whatnext \
            tests/deferring/phases.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "dependencies checked when not in search" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/subdir/needs-parent.md:
            - [ ] depends on parent file
        EOF
    )

    run --separate-stderr \
        whatnext \
            tests/deferring/subdir/needs-parent.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "phase shows next when previous complete" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/phases-partial.md:
            # Bugs
            - [ ] fix bug
            # Implementation [phase 2/3]
            - [ ] write code
        EOF
    )

    run --separate-stderr \
        whatnext \
            tests/deferring/phases-partial.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "all phases shown with --all" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/phases.md:
            # Bugs
            - [ ] fix bug
            # New feature [phase 1/3]
            - [ ] install dependencies
            # New feature / Implement [phase 2/3]
            - [ ] write code
            # New feature / Test [phase 3/3]
            - [ ] run tests
        EOF
    )

    run --separate-stderr \
        whatnext \
            --all \
            tests/deferring/phases.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "queue limits tasks within phase" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/phases-queue.md:
            # Implementation [phase 2/3]
            - [ ] first impl task
        EOF
    )

    run --separate-stderr \
        whatnext \
            tests/deferring/phases-queue.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "empty phase skips to next" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/phases-empty.md:
            # Implementation [phase 3/3]
            - [ ] write code
            - [ ] add tests
        EOF
    )

    run --separate-stderr \
        whatnext \
            tests/deferring/phases-empty.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "warning when @phase outside header" {
    expected_stderr=$(sed -e 's/^        //' <<"        EOF"
        WARNING: @phase has no meaning except in a header
        EOF
    )

    run --separate-stderr \
        whatnext \
            tests/deferring/phase-misplaced.md

    diff -u <(echo "$expected_stderr") <(echo "$stderr")
    [ $status -eq 0 ]
}

@test "queue can be ignored" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        example/projects/fountain.md:
            - [ ] nigredo, the blackening or melanosis
            - [ ] albedo, the whitening or leucosis
            - [ ] citrinitas, the yellowing or xanthosis
            - [ ] rubedo, the reddening, purpling, or iosis
        EOF
    )

    WHATNEXT_TODAY=2025-01-01 \
        run whatnext --ignore-queue example/projects/fountain.md
    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "phase can be ignored" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/phases.md:
            # Bugs
            - [ ] fix bug
            # New feature [phase 1/3]
            - [ ] install dependencies
            # New feature / Implement [phase 2/3]
            - [ ] write code
            # New feature / Test [phase 3/3]
            - [ ] run tests
        EOF
    )

    run --separate-stderr \
        whatnext \
            --ignore-phase \
            tests/deferring/phases.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "all deferral constraints can be ignored" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        example/projects/fountain.md:
            - [ ] nigredo, the blackening or melanosis
            - [ ] albedo, the whitening or leucosis
            - [ ] citrinitas, the yellowing or xanthosis
            - [ ] rubedo, the reddening, purpling, or iosis
        tests/deferring/deferred.md:
            - [ ] wait for regular
        tests/deferring/from.md:
            - [ ] available now
            - [ ] write up the session notes
        tests/deferring/phases.md:
            # Bugs
            - [ ] fix bug
            # New feature [phase 1/3]
            - [ ] install dependencies
            # New feature / Implement [phase 2/3]
            - [ ] write code
            # New feature / Test [phase 3/3]
            - [ ] run tests
        EOF
    )

    WHATNEXT_TODAY=2025-01-01 \
        run --separate-stderr \
            whatnext \
                --ignore-all \
                example/projects/fountain.md \
                tests/deferring/deferred.md \
                tests/deferring/from.md \
                tests/deferring/phases.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "after directory with incomplete tasks hides deferred task" {
    run whatnext tests/deferring/needs-subdir.md

    diff -u <(echo "") <(echo "$output")
    [ $status -eq 0 ]
}

@test "after directory with all complete tasks shows deferred task" {
    expected_output=$(sed -e 's/^        //' <<"    EOF"
        tests/deferring/needs-dir-complete.md:
            # Waiting
            - [ ] depends on directory
    EOF
    )

    run whatnext tests/deferring/needs-dir-complete.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "from hides task until its date" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/from.md:
            - [ ] available now
        EOF
    )

    WHATNEXT_TODAY=2025-02-28 \
        run --separate-stderr \
            whatnext \
                tests/deferring/from.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "from shows task on its date" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/from.md:
            - [ ] available now
            - [ ] write up the session notes
        EOF
    )

    WHATNEXT_TODAY=2025-03-01 \
        run --separate-stderr \
            whatnext \
                tests/deferring/from.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "from can be ignored" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/from.md:
            - [ ] available now
            - [ ] write up the session notes
        EOF
    )

    WHATNEXT_TODAY=2025-02-28 \
        run --separate-stderr \
            whatnext \
                --ignore-from \
                tests/deferring/from.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "queue skips task not yet available" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/from-queue.md:
            - [ ] send the invitations
        EOF
    )

    WHATNEXT_TODAY=2025-02-28 \
        run --separate-stderr \
            whatnext \
                tests/deferring/from-queue.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "queue shows task once available" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/from-queue.md:
            - [ ] book the venue
        EOF
    )

    WHATNEXT_TODAY=2025-03-01 \
        run --separate-stderr \
            whatnext \
                tests/deferring/from-queue.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "queue presents most important available task" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/from-queue-priority.md:
            # MEDIUM
            - [ ] choose the menu
        EOF
    )

    WHATNEXT_TODAY=2025-02-28 \
        run --separate-stderr \
            whatnext \
                tests/deferring/from-queue-priority.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]

    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/from-queue-priority.md:
            # HIGH
            - [ ] book the venue
        EOF
    )

    WHATNEXT_TODAY=2025-03-01 \
        run --separate-stderr \
            whatnext \
                tests/deferring/from-queue-priority.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "phase blocked by task not yet available" {
    WHATNEXT_TODAY=2025-02-28 \
        run --separate-stderr \
            whatnext \
                tests/deferring/from-phase.md

    diff -u <(echo "") <(echo "$output")
    [ $status -eq 0 ]
}

@test "phase shows task once available" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/from-phase.md:
            # Book [phase 1/2]
            - [ ] book the venue
        EOF
    )

    WHATNEXT_TODAY=2025-03-01 \
        run --separate-stderr \
            whatnext \
                tests/deferring/from-phase.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "from tasks shown with --all" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/deferring/from.md:
            - [ ] available now
            - [ ] write up the session notes
        EOF
    )

    WHATNEXT_TODAY=2025-02-28 \
        run --separate-stderr \
            whatnext \
                --all \
                tests/deferring/from.md

    diff -u <(echo "$expected_output") <(echo "$output")
    [ $status -eq 0 ]
}

@test "repeated file-level from warns and uses the first" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/repeated/from.md:
            - [ ] write up the session notes
        EOF
    )
    expected_stderr=$(sed -e 's/^        //' <<"        EOF"
        WARNING: tests/repeated/from.md: multiple @from, using 2025-03-01
        EOF
    )

    WHATNEXT_TODAY=2025-03-15 \
        run --separate-stderr \
            whatnext \
                tests/repeated/from.md

    diff -u <(echo "$expected_output") <(echo "$output")
    diff -u <(echo "$expected_stderr") <(echo "$stderr")
    [ $status -eq 0 ]
}

@test "repeated file-level due warns and uses the first" {
    expected_output=$(sed -e 's/^        //' <<"        EOF"
        tests/repeated/due.md:
            # OVERDUE 1d
            - [ ] prep sprouts
        EOF
    )
    expected_stderr=$(sed -e 's/^        //' <<"        EOF"
        WARNING: tests/repeated/due.md: multiple @due, using 2025-12-25
        EOF
    )

    WHATNEXT_TODAY=2025-12-26 \
        run --separate-stderr \
            whatnext \
                tests/repeated/due.md

    diff -u <(echo "$expected_output") <(echo "$output")
    diff -u <(echo "$expected_stderr") <(echo "$stderr")
    [ $status -eq 0 ]
}

@test "bare and qualified file-level after is an error" {
    expected_stderr=$(sed -e 's/^        //' <<"        EOF"
        ERROR: tests/repeated/after-conflict.md: @after with and without files
        EOF
    )

    run --separate-stderr \
        whatnext \
            tests/repeated/after-conflict.md

    diff -u <(echo "$expected_stderr") <(echo "$stderr")
    [ $status -eq 1 ]
}

@test "bare and qualified file-level after is an error in a dependency" {
    expected_stderr=$(sed -e 's/^        //' <<"        EOF"
        ERROR: tests/repeated/after-conflict.md: @after with and without files
        EOF
    )

    run --separate-stderr \
        whatnext \
            tests/repeated/needs-conflict.md

    diff -u <(echo "$expected_stderr") <(echo "$stderr")
    [ $status -eq 1 ]
}
