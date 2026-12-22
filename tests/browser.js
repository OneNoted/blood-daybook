async function exercisePlanner() {
  const id = name => document.getElementById(name)
  const text = name => id(name).textContent
  const list = selector => [...document.querySelectorAll(selector)]
  const selected = () => document.querySelector(".start[aria-pressed=true]")
  const clicks = name => id(name).click()
  const data = JSON.parse(text("data"))
  const readHash = () => window === window.parent
    ? new URLSearchParams(location.hash.slice(1))
    : new URLSearchParams({ at: selected().id.slice(6), minutes: Number(id("duration").value) / 60 })
  const change = (name, value) => {
    id(name).value = String(value)
    id(name).dispatchEvent(new Event("change"))
  }
  const key = name => document.body.dispatchEvent(new KeyboardEvent("keydown", { key: name, bubbles: true }))
  const count = { checks: 0, width: innerWidth, height: innerHeight }
  const check = (ok, reason) => {
    if (!ok) throw new Error(reason + " at " + location.hash)
    count.checks++
  }
  const layout = () => {
    check(document.documentElement.scrollWidth <= innerWidth, "page overflows")
    for (const selector of [".time", ".ticket-actions", ".filters", "#dates", ".person", ".mast", ".period", ".line"]) {
      for (const item of list(selector)) {
        const bounds = item.getBoundingClientRect()
        check(bounds.left >= -1 && bounds.right <= innerWidth + 1, selector + " outside viewport")
        check(item.scrollWidth <= item.clientWidth + 1, selector + " overflows")
      }
    }
    check(list(".track").length === data.rows.length, "track count")
    check(list(".person").length === data.rows.length, "member details")
    check(list(".date").length === 7 && list(".date[aria-pressed=true]").length === 1, "week selection")
    check(id("download-hold").disabled === !selected(), "download enabled for missing choice")
    check(id("copy-slot").disabled === !selected(), "copy enabled for missing choice")
    check(list(".focus").length === Number(!!selected()), "selected column")
  }
  const download = async () => {
    let exported, filename, sent
    URL.createObjectURL = blob => { exported = blob; return "blob:local-hold" }
    HTMLAnchorElement.prototype.click = function () { filename = this.download }
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: async value => { sent = value } } })
    clicks("copy-slot")
    await Promise.resolve()
    check(sent.includes("Z") && !sent.includes(data.team), "copy summary")
    clicks("download-hold")
    check(exported.type.startsWith("text/calendar") && filename.endsWith(".ics"), "calendar file")
    const hold = await exported.text()
    check(hold.includes("STATUS:TENTATIVE\r\n"), "tentative status")
    check(!hold.includes("ATTENDEE") && !hold.includes(data.team), "hold metadata")
    count.hold = hold
    count.start = Number(readHash().get("at"))
    count.duration = Number(readHash().get("minutes")) * 60
    Object.defineProperty(navigator, "clipboard", { value: null })
    clicks("copy-slot")
    check(id("copy-dialog").open && id("copy-dialog").querySelector("textarea").value === sent, "copy fallback")
    id("copy-dialog").querySelector("button").click()
    check(!id("copy-dialog").open, "copy dialog closes")
  }
  layout()
  check(new Set(list("[id]").map(item => item.id)).size === list("[id]").length, "duplicate document id")
  check(text("team") === data.team, "team label")
  check(list("script").length === 5 && !document.querySelector("img,iframe"), "unexpected elements")
  if (data.team === "Riverbend Press") {
    check(text("meeting").includes("15:00–15:45"), "best time")
    check(text("date") === "Monday, 2 March", "first day")
    check(text("rank") === "Best match", "best rank")
    check(text("attendance").includes("4 of 4 people"), "attendance")
    check(text("participants").includes("09:00–09:45"), "New York clock")
    check(list(".start").length === 5 && id("previous").disabled, "initial week")
    check(list(".track .reserved").length >= 5 && list(".track .preferred").length >= 4, "availability bands")
    key("]")
    check(selected().textContent === "15:15", "later shortcut")
    clicks("earlier")
    key("[")
    check(selected().textContent === "14:45" && id("earlier").disabled, "earlier shortcut")
    clicks("later")
    change("zone", "America/New_York")
    check(readHash().get("at") === "1772460000" && selected().textContent === "09:00", "same meeting in another zone")
    change("duration", 3600)
    check(text("meeting").includes("09:00–10:00"), "duration")
    clicks("hours")
    check(id("hours").getAttribute("aria-pressed") === "true", "full-day view")
    clicks("date-2026-03-08")
    check(text("clock-note").includes("forward 1h") && !selected(), "spring gap")
    check(list(".grid span").length === 23, "short day length")
    layout()
    clicks("next")
    check(text("date").includes("15 March"), "next week")
    clicks("previous")
    key("ArrowLeft")
    check(text("date").includes("7 March"), "previous day")
    key("ArrowRight")
    check(text("date").includes("8 March"), "next day")
    clicks("best")
    change("zone", "Europe/Stockholm")
    change("duration", 2700)
    clicks("hours")
    clicks("date-2026-03-03")
    check(list(".start").length === 9, "guest openings")
    const track = list(".track")[0]
    const rect = track.getBoundingClientRect()
    track.dispatchEvent(new MouseEvent("click", { bubbles: true, clientX: rect.right - 4, clientY: rect.y + 2 }))
    check(selected().textContent === "17:30", "pointing at the scale")
    check(list(".person.absent").length > 0 && !id("earlier").disabled, "optional absence")
    change("quorum", 4)
    check(list(".start").length < 9 && list(".person.absent").length === 0, "attendance filter")
    layout()
    clicks("best")
    await download()
    for (const pack of data.slots) {
      change("duration", pack.duration)
      for (const clock of data.clocks) {
        change("zone", clock.name)
        const chosen = Number(readHash().get("at"))
        check(pack.choices.some(c => c.span.start === chosen && c.people === 4), "pack membership")
        check(id("zone").value === clock.name, "clock choice")
      }
    }
    key("?")
    check(id("instructions").open, "guide")
    id("instructions").querySelector(".dismiss").click()
    check(!id("instructions").open, "close guide")
    let printed = false
    window.print = () => { printed = true }
    clicks("print")
    check(printed, "print action")
    layout()
  } else if (data.team === "Overnight desk") {
    change("duration", 3600)
    const repeats = list(".start").filter(button => button.textContent.startsWith("01:30"))
    check(repeats.length === 2, "repeated hour")
    check(repeats[0].textContent !== repeats[1].textContent, "offset labels")
    repeats[0].click()
    check(text("meeting").includes("−04:00") && text("meeting").includes("−05:00"), "fold in progress")
    layout()
    await download()
    clicks(repeats[1].id)
    check(readHash().get("at") === String(count.start + 3600), "second reading")
    clicks("hours")
    check(list(".grid span").length === 25, "long day length")
    layout()
  } else {
    check(text("team").includes("<\/script>") && !window.inserted, "literal team label")
    check(text("participants").includes("雪"), "unicode")
    check(!selected() && id("best").disabled, "empty schedule")
    layout()
  }
  check(!window.errors.length, "page errors " + window.errors.join(" "))
  return count
}
function report(result) {
  const marker = document.createElement("pre")
  marker.id = "check-result"
  marker.textContent = JSON.stringify(result)
  window.parent.document.body.append(marker)
}
exercisePlanner().then(report, error => report({ error: String(error), stack: error.stack, errors: window.errors }))
