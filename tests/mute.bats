bats_require_minimum_version 1.5.0

@test "--mute creates mute entry" {
    run whatnext --config "$BATS_TEST_TMPDIR/.whatnext" --mute 1d "apples"

    # check pattern is in file (until timestamp varies)
    diff -u <(echo 'pattern = "apples"') <(grep 'pattern' "$BATS_TEST_TMPDIR/.whatnext.mute")
    [ $status -eq 0 ]
}

@test "--mute appends to existing file" {
    sed -e 's/^        //' > "$BATS_TEST_TMPDIR/.whatnext.mute" <<-EOF
        [[mute]]
        until = 2099-12-31T23:59:59
        pattern = "existing"
	EOF

    run whatnext --config "$BATS_TEST_TMPDIR/.whatnext" --mute 1w "new"

    expected=$(sed -e 's/^        //' <<-EOF
        pattern = "existing"
        pattern = "new"
	EOF
    )
    diff -u <(echo "$expected") <(grep 'pattern' "$BATS_TEST_TMPDIR/.whatnext.mute")
    [ $status -eq 0 ]
}

@test "--mute accepts multiple patterns" {
    run whatnext --config "$BATS_TEST_TMPDIR/.whatnext" --mute 1d "buy apples" "oranges"

    expected=$(sed -e 's/^        //' <<-EOF
        pattern = "buy apples"
        pattern = "oranges"
	EOF
    )
    diff -u <(echo "$expected") <(grep 'pattern' "$BATS_TEST_TMPDIR/.whatnext.mute")
    [ $status -eq 0 ]
}

@test "--mute rejects empty pattern" {
    run --separate-stderr \
        whatnext --config "$BATS_TEST_TMPDIR/.whatnext" --mute 1d ""

    diff -u <(echo "ERROR: pattern cannot be empty") <(echo "$stderr")
    [ $status -eq 1 ]
}

@test "--mute rejects invalid period" {
    run --separate-stderr \
        whatnext --config "$BATS_TEST_TMPDIR/.whatnext" --mute "abc" "pattern"

    diff -u <(echo "ERROR: invalid period 'abc'") <(echo "$stderr")
    [ $status -eq 1 ]
}

@test "muted tasks are excluded from output" {
    sed -e 's/^        //' > "$BATS_TEST_TMPDIR/.whatnext.mute" <<-EOF
        [[mute]]
        until = 2099-12-31T23:59:59
        pattern = "apples"
	EOF

    expected_output=$(sed -e 's/^        //' <<-EOF
        tasks.md:
            # Shopping
            - [ ] buy oranges
            # Gardening
            - [ ] plant seeds
            - [ ] water plants

        (1 task muted)
	EOF
    )

    run --separate-stderr \
        whatnext --config "$BATS_TEST_TMPDIR/.whatnext" tests/mute

    diff -u <(echo "$expected_output") <(echo "$output")
    [[ $status -eq 0 ]]
}

@test "muting matches heading" {
    sed -e 's/^        //' > "$BATS_TEST_TMPDIR/.whatnext.mute" <<-EOF
        [[mute]]
        until = 2099-12-31T23:59:59
        pattern = "shopping"
	EOF

    expected_output=$(sed -e 's/^        //' <<-EOF
        tasks.md:
            # Gardening
            - [ ] plant seeds
            - [ ] water plants

        (2 tasks muted)
	EOF
    )

    run --separate-stderr \
        whatnext --config "$BATS_TEST_TMPDIR/.whatnext" tests/mute

    diff -u <(echo "$expected_output") <(echo "$output")
    [[ $status -eq 0 ]]
}

@test "muting matches filename" {
    sed -e 's/^        //' > "$BATS_TEST_TMPDIR/.whatnext.mute" <<-EOF
        [[mute]]
        until = 2099-12-31T23:59:59
        pattern = "tasks"
	EOF

    expected_output=$(sed -e 's/^        //' <<-EOF
        Only muted tasks remain:

        tasks.md:
            # Shopping
            - [ ] buy apples
            - [ ] buy oranges
            # Gardening
            - [ ] plant seeds
            - [ ] water plants
	EOF
    )

    run --separate-stderr \
        whatnext --config "$BATS_TEST_TMPDIR/.whatnext" tests/mute

    diff -u <(echo "$expected_output") <(echo "$output")
    [[ $status -eq 0 ]]
}

@test "multiple patterns exclude multiple tasks" {
    sed -e 's/^        //' > "$BATS_TEST_TMPDIR/.whatnext.mute" <<-EOF
        [[mute]]
        until = 2099-12-31T23:59:59
        pattern = "apples"

        [[mute]]
        until = 2099-12-31T23:59:59
        pattern = "seeds"
	EOF

    expected_output=$(sed -e 's/^        //' <<-EOF
        tasks.md:
            # Shopping
            - [ ] buy oranges
            # Gardening
            - [ ] water plants

        (2 tasks muted)
	EOF
    )

    run --separate-stderr \
        whatnext --config "$BATS_TEST_TMPDIR/.whatnext" tests/mute

    diff -u <(echo "$expected_output") <(echo "$output")
    [[ $status -eq 0 ]]
}

@test "options bypass mute filtering" {
    sed -e 's/^        //' > "$BATS_TEST_TMPDIR/.whatnext.mute" <<-EOF
        [[mute]]
        until = 2099-12-31T23:59:59
        pattern = "apples"
	EOF

    # no count when nothing muted
    expected_output=$(sed -e 's/^        //' <<-EOF
        tasks.md:
            # Shopping
            - [ ] buy apples
            - [ ] buy oranges
            # Gardening
            - [ ] plant seeds
            - [ ] water plants
	EOF
    )

    for flag in --ignore-mute --all --ignore-all; do
        run --separate-stderr \
            whatnext \
                --config "$BATS_TEST_TMPDIR/.whatnext" \
                "$flag" \
                    tests/mute

        diff -u <(echo "$expected_output") <(echo "$output")
        [[ $status -eq 0 ]]
    done
}

@test "root mute applies to a scoped query" {
    export WHATNEXT_TODAY=2025-01-01
    cp -r example/. "$BATS_TEST_TMPDIR"
    cd "$BATS_TEST_TMPDIR"

    sed -e 's/^        //' > .whatnext.mute <<-EOF
        [[mute]]
        until = 2099-12-31T23:59:59
        pattern = "projects/harvest"
	EOF

    expected_output=$(sed -e 's/^        //' <<-EOF
        obelisk.md:
            # Project Obelisk / Discovery / OVERDUE 30y 2m
            Mess with Jackson
            - [<] watch archaeologists discover (needs time machine)

        curtain.md:
            # Project Curtain / Final bow
            - [ ] Take a bow
        fountain.md:
            - [ ] nigredo, the blackening or melanosis
        obelisk.md:
            # Project Obelisk
            Something something star gate
            - [/] carve runes into obelisk
            - [ ] research into runic meaning
            - [ ] bury obelisk in desert
        tinsel.md:
            # Project Tinsel
            - [ ] send Christmas cards
            # Project Tinsel / Christmas dinner
            - [ ] book Christmas delivery
            - [ ] prep the make-ahead gravy
            - [ ] roast the potatoes
            - [ ] prep sprouts

        (6 tasks muted)
	EOF
    )

    run --separate-stderr \
        whatnext projects

    diff -u <(echo "$expected_output") <(echo "$output")
    [[ $status -eq 0 ]]
}

@test "mute from a config outside the dir root applies" {
    export WHATNEXT_TODAY=2025-01-01
    mkdir "$BATS_TEST_TMPDIR/project"
    cp -r example/. "$BATS_TEST_TMPDIR/project"
    cd "$BATS_TEST_TMPDIR/project"

    # only matches if paths are relative to the config, not the dir root
    sed -e 's/^        //' > "$BATS_TEST_TMPDIR/.whatnext.mute" <<-EOF
        [[mute]]
        until = 2099-12-31T23:59:59
        pattern = "project/projects/harvest"
	EOF

    expected_output=$(sed -e 's/^        //' <<-EOF
        obelisk.md:
            # Project Obelisk / Discovery / OVERDUE 30y 2m
            Mess with Jackson
            - [<] watch archaeologists discover (needs time machine)

        curtain.md:
            # Project Curtain / Final bow
            - [ ] Take a bow
        fountain.md:
            - [ ] nigredo, the blackening or melanosis
        obelisk.md:
            # Project Obelisk
            Something something star gate
            - [/] carve runes into obelisk
            - [ ] research into runic meaning
            - [ ] bury obelisk in desert
        tinsel.md:
            # Project Tinsel
            - [ ] send Christmas cards
            # Project Tinsel / Christmas dinner
            - [ ] book Christmas delivery
            - [ ] prep the make-ahead gravy
            - [ ] roast the potatoes
            - [ ] prep sprouts

        (6 tasks muted)
	EOF
    )

    run --separate-stderr \
        whatnext --config "$BATS_TEST_TMPDIR/.whatnext" projects

    diff -u <(echo "$expected_output") <(echo "$output")
    [[ $status -eq 0 ]]
}

@test "mute patterns match from the dir root when overridden" {
    export WHATNEXT_TODAY=2025-01-01
    cp -r example/. "$BATS_TEST_TMPDIR"
    cd "$BATS_TEST_TMPDIR"

    # only matches if paths are relative to where whatnext is run
    sed -e 's/^        //' > projects/.whatnext.mute <<-EOF
        [[mute]]
        until = 2099-12-31T23:59:59
        pattern = "projects/harvest"
	EOF

    expected_output=$(sed -e 's/^        //' <<-EOF
        obelisk.md:
            # Project Obelisk / Discovery / OVERDUE 30y 2m
            Mess with Jackson
            - [<] watch archaeologists discover (needs time machine)

        harvest.md:
            # Project Harvest / HIGH
            - [ ] order squash seeds
            # Project Harvest / Spring planting / HIGH
            - [ ] sow tomato seeds indoors
            - [ ] direct sow carrots

        harvest.md:
            # Project Harvest / MEDIUM
            - [ ] buy copper tape for slugs

        curtain.md:
            # Project Curtain / Final bow
            - [ ] Take a bow
        fountain.md:
            - [ ] nigredo, the blackening or melanosis
        harvest.md:
            # Project Harvest
            - [/] turn compost heap
            - [ ] plan raised bed layout
        obelisk.md:
            # Project Obelisk
            Something something star gate
            - [/] carve runes into obelisk
            - [ ] research into runic meaning
            - [ ] bury obelisk in desert
        tinsel.md:
            # Project Tinsel
            - [ ] send Christmas cards
            # Project Tinsel / Christmas dinner
            - [ ] book Christmas delivery
            - [ ] prep the make-ahead gravy
            - [ ] roast the potatoes
            - [ ] prep sprouts
	EOF
    )

    run --separate-stderr \
        whatnext --dir projects

    diff -u <(echo "$expected_output") <(echo "$output")
    [[ $status -eq 0 ]]
}
