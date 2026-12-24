#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
root=$PWD
out=$root/build/site
zones=/usr/share/zoneinfo
rm -rf "$out"
mkdir -p "$out/zones" "$out/planner" "$out/agenda"
umask 022
parts=$(mktemp -d)
trap 'rm -rf "$parts"' EXIT

blood build -o build/daybook >&2
blood build daybook.site --opt z --target wasm32-unknown-unknown --emit cdylib -o "$out/board.wasm" >&2
chmod 644 "$out/board.wasm"
cp site/app.js site/engine.js site/team.js site/style.css site/besley.woff2 site/mark.svg site/touch.png site/card.png site/planner.webp site/agenda.webp site/sitemap.xml "$out"
{ cat web/screen.js; echo 'export { loadScreen }'; } > "$out/screen.js"

for region in Africa America Antarctica Arctic Asia Atlantic Australia Europe Indian Pacific US; do
    [ ! -d "$zones/$region" ] || cp -RL "$zones/$region" "$out/zones/"
done
awk -F '\t' '!/^#/ { print $1 "\t" $3 }' "$zones/zone.tab" > "$out/zones/cities.txt"
former=$zones/tzdata.zi
[ -f "$former" ] || former=/dev/null
awk 'NR == FNR { city[$2] = 1; next } $1 == "L" && $2 in city && $3 ~ /\// && !($3 in city) { print $2, $3 }' "$out/zones/cities.txt" "$former" > "$parts/former"
while read -r now then; do
    mkdir -p "$out/zones/${then%/*}"
    [ -e "$out/zones/$then" ] || cp -L "$zones/$now" "$out/zones/$then"
done < "$parts/former"
awk 'BEGIN { print "export const NEW_NAMES = {" } { print "  \"" $2 "\": \"" $1 "\"," } END { print "}" }' "$parts/former" > "$out/names.js"
chmod -R u=rwX,go=rX "$out/zones"

build/daybook planner 2026-03-02 2026-03-30 examples/workshop.team --html "$parts/planner.html" >&2
build/daybook agenda 2026-03-01 2026-04-13 examples/spring-fair.ics examples/workshops.ics examples/reading-final.ics examples/reading-desk.ics \
    --zone Europe/Stockholm --title "Spring print fair" --html "$parts/agenda.html" >&2

base=https://onenoted.github.io/blood-daybook
wrap() {
    name=$1 title=$2 about=$3
    awk -v title="$title" -v about="$about" -v url="$base/$name/" -v base="$base" '
    /^<title>/ && !done {
        done = 1
        print "<title>" title "</title>"
        print "<meta name=\"description\" content=\"" about "\">"
        print "<link rel=\"canonical\" href=\"" url "\">"
        print "<meta name=\"theme-color\" content=\"#f8f7f3\">"
        print "<meta property=\"og:type\" content=\"website\">"
        print "<meta property=\"og:site_name\" content=\"Daybook\">"
        print "<meta property=\"og:title\" content=\"" title "\">"
        print "<meta property=\"og:description\" content=\"" about "\">"
        print "<meta property=\"og:url\" content=\"" url "\">"
        print "<meta property=\"og:image\" content=\"" base "/card.png\">"
        print "<meta property=\"og:image:width\" content=\"1200\">"
        print "<meta property=\"og:image:height\" content=\"630\">"
        print "<meta property=\"og:image:alt\" content=\"The working days of five people in three cities and a ribbon through the hour that suits them all\">"
        print "<meta name=\"twitter:card\" content=\"summary_large_image\">"
        print "<link rel=\"icon\" href=\"../mark.svg\" type=\"image/svg+xml\">"
        print "<link rel=\"apple-touch-icon\" href=\"../touch.png\">"
        print "<script type=\"application/ld+json\">{\"@context\":\"https://schema.org\",\"@type\":\"WebPage\",\"name\":\"" title "\",\"url\":\"" url "\",\"about\":{\"@id\":\"" base "/#program\"}}</script>"
        next
    }
    /<span>Daybook<\/span>/ { sub(/<span>Daybook<\/span>/, "<a href=\"../\" style=\"color: inherit; text-decoration: none\">Daybook</a>") }
    { sub(/img-src data:/, "img-src data: \x27self\x27"); print }
    ' "$parts/$name.html" > "$out/$name/index.html"
}
wrap planner "Meeting planner of a print shop, made with Daybook" \
    "Four weeks of shifts in Stockholm, London and New York. Pick a day, a length and how many must come, and save the time as a calendar event."
wrap agenda "Spring fair calendar from four .ics files, by Daybook" \
    "Four iCalendar files on one page: search the workshops of a print fair, see which bookings overlap, and print the program of any day."

escape() { sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g'; }
escape < examples/five.team > "$parts/team"
cd examples
PATH=$root/build:$PATH
show() {
    printf '$ %s\n' "$*"
    "$@"
    echo
}
{
    show daybook suggest 2027-01-11 2027-01-18 five.team --duration 45 --limit 1
    show daybook why 2027-01-11 2027-01-12 five.team --duration 45 --limit 1
} | sed '$d' | escape > "$parts/session"
cd "$root"

kilobytes() { echo $((($(wc -c < "$1") + 500) / 1000)); }
sed -e "s/{{size}}/$(kilobytes "$out/board.wasm")/" -e "s/{{planner-size}}/$(kilobytes "$parts/planner.html")/" -e "s/{{agenda-size}}/$(kilobytes "$parts/agenda.html")/" \
    -e "/^{{team}}\$/{" -e "r $parts/team" -e d -e "}" -e "/^{{session}}\$/{" -e "r $parts/session" -e d -e "}" site/index.html > "$out/index.html"
if grep '{{' "$out/index.html"; then exit 1; fi
