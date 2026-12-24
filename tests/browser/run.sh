#!/usr/bin/env bash
set -euo pipefail
program=$(realpath "$1")
cd "$(dirname "$0")/../.."
browser=${CHROMIUM:-chromium}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

visit() {
    "$browser" --headless=new --disable-extensions --disable-background-networking --disable-gpu --no-first-run --no-proxy-server \
        --user-data-dir="$work/profile" --window-size="$2,1050" --virtual-time-budget=20000 --dump-dom "file://$1" 2> "$work/log" |
        sed -n 's/.*<pre id="check-result">\([^<]*\)<.*/\1/p' || tail -3 "$work/log" >&2
}

exercise() {
    local checks=$1 widths=$2 width found page=$work/page.html
    shift 2
    "$program" "$@" --html "$work/made.html" --replace > /dev/null
    {
        sed -e 's|^<body>|&<script>window.errors=[];addEventListener("error",event=>errors.push(event.message))</script>|' -e '/^<\/body>/,$d' "$work/made.html"
        echo '<script>'
        cat "tests/browser/$checks"
        echo '</script></body></html>'
    } > "$page"
    for width in $widths; do
        if [ "$width" -lt 500 ]; then
            { echo "<!doctype html><meta charset=utf-8><iframe width=$width height=1050 srcdoc=\""; sed 's/&/\&amp;/g; s/"/\&quot;/g' "$page"; echo '"></iframe>'; } > "$work/narrow.html"
            found=$(visit "$work/narrow.html" 1000)
        else
            found=$(visit "$page" "$width")
        fi
        case $found in
        "$width wide, "*" checks") echo "$1 ${*:2:2} $found" ;;
        *) echo "$1 ${*:2:2} at $width: ${found:-no result}" >&2; exit 1 ;;
        esac
    done
}

fair="examples/spring-fair.ics examples/workshops.ics examples/reading-final.ics examples/reading-desk.ics"
exercise planner.js "320 390 790 820 1024 1366" planner 2026-03-02 2026-03-30 examples/workshop.team
exercise planner.js "390 1280" planner 2026-11-01 2026-11-02 examples/overnight.team --durations 30,60 --step 30
exercise planner.js "390 1280" planner 2026-10-05 2026-10-06 tests/browser/markup.team
exercise calendar.js "320 390 580 820 960 1024 1150 1366" agenda 2026-03-01 2026-04-13 $fair --zone Europe/Stockholm --title "Spring print fair"
exercise calendar.js "390 1280" agenda 2026-11-01 2026-11-02 examples/shift.ics --zone America/New_York
exercise calendar.js "390 1280" agenda 2011-12-29 2012-01-02 tests/browser/markup.ics --zone Pacific/Apia --mask
exercise calendar.js "320 1280" agenda 2026-03-01 2026-04-01 tests/browser/markup.ics --title "$(sed -n 's/^NAME://p' tests/browser/markup.ics)"
