#!/bin/sh
set -eu
module=$(mktemp)
trap 'rm -f "$module"' EXIT
gzip -9 -n < "$1" | base64 | tr -d '\n' > "$module"
cd "$(dirname "$0")"

page() {
    name=$1 title=$2 guide=$3 policy=$4
    shift 4
    cat mast.html "$name.html" | awk -v title="$title" -v guide="$guide" -v policy="$policy" -v module="$module" -v sheet="$name.css" -v scripts="$*" '
    function paste(file, line) { while ((getline line < file) > 0) print line; close(file) }
    $0 == "@STYLE@" { print "<style>"; paste("base.css"); paste(sheet); print "</style>"; next }
    $0 == "@SCRIPT@" { print "<script>"; n = split(scripts, files, " "); for (i = 1; i <= n; i++) paste(files[i]); print "</script>"; next }
    $0 == "@MODULE@" { print "<script id=\"module\" type=\"application/octet-stream\">"; paste(module); print "</script>"; next }
    { sub(/@TITLE@/, title); sub(/@GUIDE@/, guide); sub(/@POLICY@/, policy); print }
    '
}

cat <<END
namespace daybook.cli

const CALENDAR_PAGE: str = r###"$(page calendar Agenda "How to read the calendar" "" calendar.js)
"###

const PLANNER_PAGE: str = r###"$(page planner "Meeting planner" "How to plan a meeting" " 'wasm-unsafe-eval'" screen.js planner.js)
"###
END
