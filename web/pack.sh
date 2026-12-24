#!/bin/sh
set -eu
module=$(mktemp)
trap 'rm -f "$module"' EXIT
gzip -9 -n < "$1" | base64 | tr -d '\n' > "$module"
cd "$(dirname "$0")"

page() {
    name=$1 guide=$2 policy=$3
    shift 3
    cat mast.html "$name.html" | awk -v guide="$guide" -v policy="$policy" -v module="$module" -v sheet="$name.css" -v scripts="$*" '
    function paste(file, line) { while ((getline line < file) > 0) print line; close(file) }
    $0 == "@STYLE@" { print "<style>"; paste("base.css"); paste(sheet); print "</style>"; next }
    $0 == "@SCRIPT@" { print "<script>"; n = split(scripts, files, " "); for (i = 1; i <= n; i++) paste(files[i]); print "</script>"; next }
    $0 == "@MODULE@" { print "<script id=\"module\" type=\"application/octet-stream\">"; paste(module); print "</script>"; next }
    { sub(/@GUIDE@/, guide); sub(/@POLICY@/, policy); print }
    '
}

parts() { sed -e 's/@NAME@/"###, body: r###"/' -e 's/@DATA@/"###, tail: r###"/'; }

cat <<END
namespace daybook.cli

const CALENDAR_PAGE: Page = Page { head: r###"$(page calendar "How to read the calendar" "" calendar.js | parts)
"### }

const PLANNER_PAGE: Page = Page { head: r###"$(page planner "How to plan a meeting" " 'wasm-unsafe-eval'" screen.js planner.js | parts)
"### }
END
