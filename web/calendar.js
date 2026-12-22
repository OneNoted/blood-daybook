function openCalendar() {
  const id = name => document.getElementById(name)
  const data = JSON.parse(id("data").textContent)
  const { days, events, sources } = data
  const monthNames = "January February March April May June July August September October November December".split(" ")
  const weekdayNames = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split(" ")
  const monthOf = day => day.date.slice(0, 7)
  const months = [...new Set(days.map(monthOf))]
  const numberOf = day => Number(day.date.slice(8))
  const monthName = day => monthNames[Number(day.date.slice(5, 7)) - 1]
  const weekdayName = day => weekdayNames[day.weekday - 1]
  const dayName = day => `${weekdayName(day)}, ${numberOf(day)} ${monthName(day)} ${day.date.slice(0, 4)}`
  const current = () => days[selected]
  const scope = id("scope")
  const search = id("find")
  const hidden = new Set()
  const color = source => "c" + source % 7
  const show = (name, value) => { id(name).textContent = value }
  const element = (tag, cls, label = "") => {
    const node = document.createElement(tag)
    node.className = cls
    if (label !== "") node.textContent = label
    return node
  }
  const span = (cls, label) => element("span", cls, label)
  const quantity = (n, name) => `${n} ${name}${n === 1 ? "" : "s"}`
  const duration = s => {
    const hours = Math.floor(s / 3600)
    const minutes = Math.floor(s / 60) % 60
    const seconds = s % 60
    return [hours && hours + "h", minutes && minutes + "m", seconds && seconds + "s"].filter(Boolean).join(" ") || "0m"
  }
  const time = (label, offset) => {
    const reading = label.slice(11, 19).replace(/:00$/, "")
    return offset ? reading + " " + label.slice(19).replace("-", "−") : reading
  }
  const changedClock = day => day.seconds !== 86400 || day.sections.length !== 1
  const firstLabel = (event, part, clock) => {
    if (event.all_day) return "All day"
    if (part.before) return "← In progress"
    return time(event.start, clock)
  }
  function visitTime(event, part, day) {
    if (event.all_day) return (part.before ? "← " : "") + "All day" + (part.after ? " →" : "")
    const clock = changedClock(day)
    if (!event.seconds) return time(event.start, clock)
    const a = part.before ? "←" : time(event.start, clock)
    const b = part.after ? "→" : event.end_exclusive.slice(0, 10) !== day.date ? "24:00" : time(event.end_exclusive, clock)
    if (part.before && part.after) return "← All day →"
    return a + (part.before || part.after ? " " : " – ") + b
  }
  let selected = 0
  let list = false
  let filtered = false
  let visible = []
  let matches = []
  let count = 0
  const labels = events.map(event => (event.title + "\n" + event.location).toLowerCase())
  function filter(move = true) {
    const term = search.value.trim().toLowerCase()
    filtered = term !== "" || scope.value !== "all" || hidden.size > 0
    const keep = events.map((event, index) => {
      if (hidden.has(event.source) || !labels[index].includes(term)) return false
      if (scope.value === "tentative") return event.tentative
      if (scope.value === "busy") return event.busy
      if (scope.value === "open") return !event.busy
      return true
    })
    const seen = new Set()
    matches = []
    visible = days.map((day, i) => {
      const parts = day.parts.filter(part => keep[part.event] && (scope.value !== "conflict" || part.conflict_seconds))
      for (const part of parts) seen.add(part.event)
      if (parts.length) matches.push(i)
      return parts
    })
    count = seen.size
    if (move && matches.length && !visible[selected].length) selected = matches[0]
  }
  function readLocation() {
    const hash = new URLSearchParams(location.hash.slice(1))
    list = hash.get("view") === "list"
    const wanted = days.findIndex(day => day.date === hash.get("date"))
    if (wanted >= 0) selected = wanted
    else {
      selected = 0
      for (let i = 1; i < days.length; i++) {
        const a = days[i], b = current()
        if (a.conflict_seconds > b.conflict_seconds ||
            (a.conflict_seconds === b.conflict_seconds && a.parts.length > b.parts.length)) selected = i
      }
    }
  }
  function move(i, focus = false) {
    selected = Math.max(0, Math.min(i, days.length - 1))
    paint()
    const button = id("day-" + current().date)
    if (button && list) {
      const panel = id("agenda-list")
      const y = button.offsetTop - panel.offsetTop
      if (y < panel.scrollTop || y + button.offsetHeight > panel.scrollTop + panel.clientHeight) panel.scrollTop = y
    }
    if (focus) button?.focus({ preventScroll: true })
  }
  function moveMonth(step) {
    const target = months[months.indexOf(monthOf(current())) + step]
    if (!target) return
    const dates = days.map((day, i) => i).filter(i => monthOf(days[i]) === target)
    const active = dates.filter(i => visible[i].length)
    const choices = active.length ? active : dates
    const n = numberOf(current())
    move(choices.find(i => numberOf(days[i]) >= n) ?? choices.at(-1))
  }
  function dayButton(i, cls) {
    const day = days[i]
    const button = element("button", cls)
    button.id = "day-" + day.date
    button.setAttribute("aria-pressed", i === selected)
    const busy = day.conflict_seconds ? ", " + duration(day.conflict_seconds) + " double booked" : ""
    const summary = day.seconds ? quantity(visible[i].length, "event") + busy : "skipped date"
    button.setAttribute("aria-label", dayName(day) + ", " + summary)
    button.title = button.getAttribute("aria-label")
    button.addEventListener("click", event => {
      move(i, event.detail === 0)
      if (event.detail && matchMedia("(max-width: 925px)").matches) id("date-label").scrollIntoView({ block: "nearest" })
    })
    return button
  }
  function tile(i) {
    const day = days[i], parts = visible[i]
    const button = dayButton(i, "tile")
    const top = span("tile-top", numberOf(day))
    if (day.conflict_seconds) top.append(span("conflict-dot"))
    button.append(top)
    if (!day.seconds) button.append(span("more", "Skipped"))
    const dots = span("dots")
    for (const part of parts.slice(0, 3)) {
      const event = events[part.event]
      const cls = color(event.source)
      const title = (part.before ? "← " : "") + event.title + (part.after ? " →" : "")
      if (dots.childElementCount < 2) {
        const chip = span("chip " + cls + (event.busy ? "" : " notice"), title)
        chip.title = firstLabel(event, part, false) + " · " + event.title
        button.append(chip)
      }
      dots.append(span("dot " + cls))
    }
    if (parts.length > 2) button.append(span("more", "+" + (parts.length - 2) + " more"))
    if (parts.length > 3) dots.append(span("extra", "+" + (parts.length - 3)))
    button.append(dots)
    return button
  }
  function grid(monthDays) {
    const tiles = document.createDocumentFragment()
    const first = days[monthDays[0]]
    const offset = first.weekday - 1
    for (let k = 0; k < offset; k++) tiles.append(span("tile out"))
    for (const i of monthDays) tiles.append(tile(i))
    while (tiles.childElementCount % 7) tiles.append(span("tile out"))
    id("tiles").replaceChildren(tiles)
  }
  function rows(monthDays) {
    const content = document.createDocumentFragment()
    for (const i of monthDays) {
      if (!visible[i].length) continue
      const day = days[i]
      const button = dayButton(i, "entry")
      button.append(span("entry-day", weekdayName(day).slice(0, 3) + " " + numberOf(day)))
      const body = span("rows")
      for (const part of visible[i]) {
        const event = events[part.event]
        const row = span("event-line " + color(event.source))
        row.append(span("dot"), span("row-time", firstLabel(event, part, changedClock(day))), span("row-name", event.title))
        if (part.conflict_seconds) row.append(span("conflict-dot"))
        body.append(row)
      }
      button.append(body)
      content.append(button)
    }
    if (!content.childElementCount) content.append(element("p", "empty", "No matching events this month."))
    id("agenda-list").replaceChildren(content)
  }
  function renderMonth() {
    const day = current()
    const month = monthOf(day)
    const monthDays = days.map((_, i) => i).filter(i => monthOf(days[i]) === month)
    id("month").replaceChildren(monthName(day) + " ", span("", day.date.slice(0, 4)))
    id("previous").disabled = months.indexOf(month) === 0
    id("next").disabled = months.indexOf(month) === months.length - 1
    id("month-grid").hidden = list
    id("agenda-list").hidden = !list
    id("grid").setAttribute("aria-pressed", !list)
    id("list").setAttribute("aria-pressed", list)
    if (list) {
      id("tiles").replaceChildren()
      rows(monthDays)
    } else {
      id("agenda-list").replaceChildren()
      grid(monthDays)
    }
    show("results", quantity(count, "event") + " across " + quantity(matches.length, "date"))
    id("results").title = "In the full file, including other months"
    id("clear").hidden = !filtered
    id("match").hidden = !matches.length || (matches.length === 1 && matches[0] === selected)
  }
  function timeline(day) {
    id("timeline").hidden = !day.seconds
    if (!day.seconds) return
    const tracks = Array.from({ length: Math.max(day.lanes, 1) }, () => element("div", "lane"))
    const shown = new Set(visible[selected])
    const percent = seconds => (100 * seconds / day.seconds) + "%"
    for (const part of day.parts) {
      if (!part.lane) continue
      const event = events[part.event]
      const bar = span("bar " + color(event.source) + (shown.has(part) ? "" : " faded"))
      bar.style.left = percent(part.position.start)
      bar.style.width = percent(part.position.end - part.position.start)
      bar.title = event.title + " · " + visitTime(event, part, day)
      tracks[part.lane - 1].append(bar)
    }
    id("tracks").replaceChildren(...tracks)
    const ticks = []
    let origin = 0
    const addTick = (seconds, label) => {
      const node = span("tick", label)
      node.style.left = percent(seconds)
      ticks.push(node)
    }
    const valueAt = instant => (instant % 86400 + 86400) % 86400
    const label = s => String(Math.floor(s / 3600)).padStart(2, "0") + ":" + String(Math.floor(s / 60) % 60).padStart(2, "0")
    addTick(0, label(valueAt(day.sections[0].span.start + day.sections[0].offset)))
    let last = 0
    for (const { span, offset } of day.sections) {
      const start = valueAt(span.start + offset), length = span.end - span.start
      for (const tick of [21600, 43200, 64800]) {
        const pos = origin + tick - start
        if (tick >= start && tick < start + length && pos - last > day.seconds / 6 && day.seconds - pos > day.seconds / 6) {
          addTick(pos, label(tick))
          last = pos
        }
      }
      origin += length
    }
    const end = day.sections.at(-1)
    const finish = valueAt(end.span.end + end.offset)
    addTick(day.seconds, finish ? label(finish) : "24:00")
    id("ticks").replaceChildren(...ticks)
  }
  function visit(part, day) {
    const event = events[part.event]
    const details = element("details", "visit " + color(event.source))
    const summary = element("summary", "")
    const head = span("visit-main")
    head.append(span("dot"), span("visit-time", visitTime(event, part, day)))
    if (part.conflict_seconds) head.append(span("clash", duration(part.conflict_seconds) + " overlap"))
    summary.append(head, span("visit-name", event.title))
    const tags = [event.location, event.tentative ? "Tentative" : "", !event.busy ? "Doesn’t block time" : ""].filter(Boolean)
    if (tags.length) summary.append(span("visit-note", tags.join(" · ")))
    const info = element("div", "visit-info")
    info.append(span("", sources[event.source]), span("", "Starts " + event.start.replace("T", " ")))
    if (event.seconds) {
      info.append(span("", (event.all_day ? "Until, exclusive " : "Ends ") + event.end_exclusive.replace("T", " ")))
      info.append(span("", duration(event.seconds) + " elapsed"))
    }
    details.append(summary, info)
    return details
  }
  function renderDay() {
    const day = current()
    show("day-name", weekdayName(day))
    id("date-label").replaceChildren(numberOf(day) + " " + monthName(day), span("print-year", " " + day.date.slice(0, 4)))
    show("zone-label", data.zone + "  ·  " + (day.seconds ? duration(day.seconds) + " day" : "Skipped date"))
    id("back-day").disabled = selected === 0
    id("next-day").disabled = selected === days.length - 1
    timeline(day)
    const load = id("occupancy")
    load.replaceChildren()
    if (day.seconds) load.append(span("", duration(day.busy_seconds) + " busy"))
    if (day.conflict_seconds) load.append(span("clash", duration(day.conflict_seconds) + " double booked"))
    id("filter-note").hidden = !filtered || !day.seconds
    const parts = visible[selected]
    const empty = !day.seconds ? "The clock skipped this date." : filtered ? "No matching events this day." : "No events scheduled."
    id("visits").replaceChildren(...(parts.length ? parts.map(part => visit(part, day)) : [element("p", "empty", empty)]))
    id("visits").scrollTop = 0
  }
  function paint() {
    renderMonth()
    renderDay()
    const hash = "#date=" + current().date + (list ? "&view=list" : "")
    if (location.hash !== hash && window === window.parent) {
      try { history.replaceState(null, "", hash) } catch {}
    }
  }
  function refresh() {
    filter()
    move(selected)
  }
  function reset() {
    search.value = ""
    scope.value = "all"
    hidden.clear()
    for (const button of id("sources").children) button.setAttribute("aria-pressed", true)
    refresh()
  }
  function nextMatch() {
    if (matches.length) move(matches.find(i => i > selected) ?? matches[0])
  }
  for (const [i, name] of sources.entries()) {
    const button = element("button", "source " + color(i))
    button.append(span("dot"), name)
    button.setAttribute("aria-pressed", true)
    button.addEventListener("click", () => {
      if (hidden.has(i)) hidden.delete(i)
      else hidden.add(i)
      button.setAttribute("aria-pressed", !hidden.has(i))
      refresh()
    })
    id("sources").append(button)
  }
  const click = (name, action) => id(name).addEventListener("click", action)
  click("grid", () => { list = false; move(selected) })
  click("list", () => { list = true; move(selected) })
  click("previous", () => moveMonth(-1))
  click("next", () => moveMonth(1))
  click("back-day", () => move(selected - 1))
  click("next-day", () => move(selected + 1))
  click("match", nextMatch)
  click("clear", reset)
  click("guide", () => id("instructions").showModal())
  click("dismiss", () => id("instructions").close())
  click("print", () => window.print())
  let closed = []
  window.addEventListener("beforeprint", () => {
    closed = [...document.querySelectorAll(".visit:not([open])")]
    for (const visit of closed) visit.open = true
  })
  window.addEventListener("afterprint", () => { for (const visit of closed) visit.open = false })
  search.addEventListener("input", refresh)
  search.addEventListener("keydown", event => { if (event.key === "Enter") nextMatch() })
  scope.addEventListener("change", refresh)
  window.addEventListener("hashchange", () => { readLocation(); move(selected) })
  window.addEventListener("keydown", event => {
    if (event.ctrlKey || event.altKey || event.metaKey || id("instructions").open) return
    if (["SELECT", "INPUT"].includes(event.target.tagName)) return
    const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[event.key]
    if (step) move(selected + step, !!event.target.closest(".tile, .entry"))
    else if (event.key === "PageUp") moveMonth(-1)
    else if (event.key === "PageDown") moveMonth(1)
    else if (event.key === "?") id("guide").click()
    else if (event.key === "/") search.focus()
    else return
    event.preventDefault()
  })
  document.title = data.title + " · Daybook"
  show("team", data.title)
  show("range", days[0].date + " to " + days.at(-1).date + (data.masked ? " · Details masked" : " · Offline calendar"))
  readLocation()
  filter(false)
  move(selected)
}
openCalendar()
