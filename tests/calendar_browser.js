function exerciseCalendar() {
  const id = name => document.getElementById(name)
  const text = name => id(name).textContent
  const all = selector => [...document.querySelectorAll(selector)]
  const click = name => id(name).click()
  const key = name => document.body.dispatchEvent(new KeyboardEvent("keydown", { key: name, bubbles: true }))
  const change = (name, value) => {
    id(name).value = value
    id(name).dispatchEvent(new Event(name === "find" ? "input" : "change"))
  }
  const data = JSON.parse(text("data"))
  const result = { width: innerWidth, checks: 0 }
  const check = (ok, message) => {
    if (!ok) throw new Error(data.title + " " + innerWidth + " " + message)
    result.checks++
  }
  const chosen = () => document.querySelector(".tile[aria-pressed=true], .entry[aria-pressed=true]")?.id
  const layout = () => {
    check(document.documentElement.scrollWidth <= innerWidth, "horizontal overflow")
    for (const selector of [".mast", ".filters", "#month-grid", ".spread", ".day-heading", ".sources", ".result-line", "#visits", "#agenda-list"]) {
      const node = document.querySelector(selector)
      if (node.hidden) continue
      const rect = node.getBoundingClientRect()
      check(rect.left >= -1 && rect.right <= innerWidth + 1, selector + " outside viewport")
      check(node.scrollWidth <= node.clientWidth + 1, selector + " overflow")
    }
    const grid = !id("month-grid").hidden
    check(id("agenda-list").hidden === grid, "two displays")
    if (grid) {
      check(all(".tile[aria-pressed=true]").length === 1, "selected day count")
      check(all(".tile").length % 7 === 0, "partial week")
      check(all(".tile").every(node => node.scrollHeight <= node.clientHeight + 1), "cell overflow")
    }
  }
  const has = (name, content) => text(name).includes(content)
  layout()
  check(!window.inserted && !document.querySelector("img"), "calendar text interpreted as markup")
  check(!performance.getEntriesByType("resource").length, "remote resources")
  if (data.title === "Spring print fair") {
    check(chosen() === "day-2026-03-28", "default date")
    check(has("results", "56 events across 38 dates"), "repeated event count")
    check(has("occupancy", "6h busy") && has("occupancy", "1h 30m double booked"), "utilization")
    check(all(".visit").length === 7 && all(".visit .clash").length === 4, "overlap details")
    check(all(".lane").length === 2 && all(".bar").length === 6, "timeline channels")
    check(id("previous").disabled && !id("next").disabled, "month limits")
    click("next")
    check(has("month", "April") && id("next").disabled, "next month")
    check(all("button.tile").length === 12, "exclusive range")
    click("previous")
    click("day-2026-03-29")
    check(has("zone-label", "23h day") && has("visits", "01:45 +01:00 – 03:15 +02:00"), "short day")
    check(has("visits", "30m elapsed"), "elapsed duration on short day")
    key("ArrowLeft")
    check(chosen() === "day-2026-03-28", "previous day key")
    key("ArrowUp")
    check(chosen() === "day-2026-03-21", "previous week key")
    key("ArrowDown")
    check(chosen() === "day-2026-03-28", "next week key")
    click("list")
    check(chosen() === "day-2026-03-28", "active list date")
    check(all(".entry").length === 29, "March days with visits")
    layout()
    change("scope", "conflict")
    check(all(".visit").length === 4 && all(".entry").length === 3, "overlap lens")
    check(!id("filter-note").hidden && all(".bar.faded").length === 2, "filtered bars")
    all(".source")[3].click()
    check(all(".visit").length === 2 && has("occupancy", "1h 30m double booked"), "hidden calendar")
    check(all(".source")[3].getAttribute("aria-pressed") === "false", "calendar selection")
    click("match")
    check(chosen() === "day-2026-03-11", "matches wrap")
    click("grid")
    click("clear")
    change("find", "GaLLerY")
    check(chosen() === "day-2026-03-28" && all(".visit").length === 1, "search by location")
    check(has("visits", "Tour of the collection"), "replacement title")
    check(!location.hash.includes("GaLLerY"), "search in address")
    change("find", "nothing-at-all")
    check(has("results", "0 events") && all(".visit").length === 0 && id("match").hidden, "no hits")
    layout()
    click("clear")
    change("scope", "tentative")
    check(has("visits", "Tentative") && all(".visit").length === 1, "tentative lens")
    change("scope", "open")
    check(all(".bar:not(.faded)").length === 0, "notice lens")
    click("clear")
    click("day-2026-03-27")
    check(has("visits", "← 00:30"), "continued visit")
    click("back-day")
    check(has("visits", "20:30 →"), "overnight start")
    click("next-day")
    const first = all(".visit")[0]
    first.querySelector("summary").click()
    check(first.open && first.querySelector(".visit-info").textContent.includes("Starts"), "expanded visit")
    let printed = false
    window.print = () => {
      window.dispatchEvent(new Event("beforeprint"))
      check(all(".visit").every(node => node.open), "print details")
      window.dispatchEvent(new Event("afterprint"))
      printed = true
    }
    click("print")
    check(printed && all(".visit[open]").length === 1, "print restoration")
    key("?")
    check(id("instructions").open, "guide")
    const before = chosen()
    key("ArrowRight")
    check(chosen() === before, "guide keys")
    click("dismiss")
    key("/")
    check(document.activeElement === id("find"), "search shortcut")
    layout()
  } else if (data.zone === "America/New_York") {
    check(has("zone-label", "25h day"), "fold length")
    check(has("visits", "01:30 −04:00 – 01:30 −05:00"), "repeated clock labels")
    check(has("occupancy", "1h busy"), "fold occupancy")
    check(id("previous").disabled && id("next").disabled, "one month limits")
    check(id("back-day").disabled && id("next-day").disabled, "one day limits")
    click("list")
    layout()
  } else if (data.zone === "Pacific/Apia") {
    click("day-2011-12-30")
    check(id("timeline").hidden && has("visits", "skipped this date"), "skipped date")
    check(text("occupancy") === "", "unavailable date")
    layout()
  } else {
    check(text("team").includes("<\/script>") && has("visits", "雪"), "literal title")
    check(!has("visits", "secret"), "sensitive information")
    click("list")
    layout()
  }
  check(!window.errors.length, "page errors " + window.errors.join(" "))
  return result
}
function reportCalendar(result) {
  const node = document.createElement("pre")
  node.id = "check-result"
  node.textContent = JSON.stringify(result)
  window.parent.document.body.append(node)
}
try { reportCalendar(exerciseCalendar()) }
catch (error) { reportCalendar({ error: String(error), stack: error.stack, errors: window.errors }) }
