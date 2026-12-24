async function openPlanner() {
  const byId = id => document.getElementById(id)
  const planner = JSON.parse(byId("data").textContent)
  const answer = await loadScreen(await unpack(byId("module").textContent))
  const svg = "http://www.w3.org/2000/svg"
  let screen
  const ask = gesture => answer({ planner, fragment: screen?.fragment ?? location.hash, gesture, uid: randomId(), now: Math.floor(Date.now() / 1000) })
  const randomId = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), x => x.toString(16).padStart(2, "0")).join("")
  const icon = name => {
    const item = document.createElementNS(svg, "svg")
    item.classList.add("icon")
    item.setAttribute("aria-hidden", "true")
    const use = document.createElementNS(svg, "use")
    use.setAttribute("href", "#" + name)
    item.append(use)
    return item
  }
  const element = (name, style = "", label = "") => {
    const item = document.createElement(name)
    if (style) item.className = style
    if (label !== "") item.textContent = label
    return item
  }
  const plural = (n, name) => `${n} ${name}${n === 1 ? "" : "s"}`
  const percent = n => `${100 * n}%`
  const position = (at, span) => (at - span.start) / (span.end - span.start)
  function band(container, span, domain, style, note = "") {
    const from = Math.max(0, position(span.start, domain))
    const to = Math.min(1, position(span.end, domain))
    if (to <= from) return
    const part = element("span", style)
    part.style.left = percent(from)
    part.style.width = percent(to - from)
    if (note) part.title = note
    container.append(part)
  }
  function options(selector, values) {
    const select = byId(selector)
    for (const [value, text] of values) select.add(new Option(text, value))
    select.disabled = values.length < 2
  }
  function setup() {
    const { team, clocks, durations, required, people, step, zone } = planner
    document.title = team + " · Daybook"
    byId("team").textContent = byId("team").title = team
    const cities = clocks.map(clock => clock.name.split("/").pop().replaceAll("_", " "))
    options("zone", clocks.map((clock, i) => [clock.name, cities.indexOf(cities[i]) === cities.lastIndexOf(cities[i]) ? cities[i] : clock.name]))
    options("duration", durations.toSorted((a, b) => a - b).map(n => [n, n / 60 + " min"]))
    const crowd = Array.from({ length: people - required + 1 }, (_, i) => required + i)
    options("quorum", crowd.map(n => [n, n === people ? `All ${n}` : n === required ? `${n}+ required` : `At least ${n}`]))
    byId("extent").textContent = `${clocks[0].days[0].date} – ${clocks[0].days.at(-1).date} · ${zone}`
    byId("grid-step").textContent = `${step / 60} min grid · Offline snapshot`
  }
  function renderWeek() {
    byId("month").replaceChildren(screen.month + " ", element("span", "", screen.year))
    byId("date").textContent = screen.date
    byId("previous").disabled = !screen.earlier_week
    byId("next").disabled = !screen.later_week
    byId("dates").replaceChildren(...screen.week.map(day => {
      const tile = element("button", "date")
      tile.id = "date-" + day.date
      const top = element("span", "day-head")
      top.append(element("span", "weekday", day.weekday), element("span", "number", Number(day.date.slice(-2))))
      const strip = element("span", "preview")
      const known = day.index !== null
      if (known) {
        for (const span of day.shared) band(strip, span, day.span, "shared")
        for (const span of day.everyone) band(strip, span, day.span, "all")
        tile.setAttribute("aria-label", `${day.name}, ${plural(day.starts, "start")}`)
        tile.title = day.name + " · " + plural(day.starts, "available start")
        tile.setAttribute("aria-pressed", day.name === screen.date)
        tile.addEventListener("click", () => act("date=" + day.index))
      } else {
        tile.disabled = true
        tile.setAttribute("aria-label", day.name + ", outside the snapshot")
      }
      tile.classList.toggle("empty", !day.starts)
      tile.append(top, strip, element("span", "count", !known ? "—" : day.starts ? plural(day.starts, "start") : "No starts"))
      return tile
    }))
  }
  function axis(chart) {
    const { domain, ticks } = screen
    const row = element("div", "line axis")
    const clock = element("span", "label")
    clock.append(icon("globe"), screen.city)
    clock.title = screen.zone
    const scale = element("div", "scale")
    const width = chart.clientWidth - parseFloat(getComputedStyle(chart).getPropertyValue("--label"))
    const unit = Math.max(1, Math.ceil(ticks.length * 38 / Math.max(1, width)))
    let last = -Infinity
    for (const tick of ticks) {
      const x = position(tick.at, domain)
      const room = x * width - last
      if (tick.repeated ? room < 17 : tick.hour % unit || room < 28) continue
      const text = element("span", tick.repeated ? "fold" : "", String(tick.hour).padStart(2, "0"))
      text.title = tick.title
      text.style.left = percent(x)
      scale.append(text)
      last = x * width
    }
    row.append(clock, scale)
    return row
  }
  function member(row, number) {
    const line = element("div", "line member " + row.role)
    const name = element("div", "label")
    const mark = element("span", "mark")
    mark.append(row.role === "resource" ? icon("room") : String(number).padStart(2, "0"))
    const who = element("div", "who")
    who.append(element("b", "", row.label), element("span", "", row.place + " · " + row.role))
    who.title = [row.label, row.zone, row.role].join(" · ")
    name.append(mark, who)
    const track = element("div", "track off")
    for (const { span, kind, title } of row.bands) band(track, span, screen.domain, kind, title)
    track.setAttribute("role", "img")
    track.setAttribute("aria-label", row.description)
    line.append(name, track)
    return line
  }
  function renderChart() {
    const chart = byId("chart")
    const { domain, meeting, ticks } = screen
    byId("clock-note").textContent = screen.note
    byId("clock-note").hidden = !screen.note
    byId("hours").textContent = screen.whole_day ? "Shift hours" : "Full day"
    byId("hours").setAttribute("aria-pressed", screen.whole_day)
    const body = element("div", "lanes")
    const grid = element("div", "grid")
    for (const tick of ticks) {
      const line = element("span", tick.repeated ? "fold" : "")
      line.style.left = percent(position(tick.at, domain))
      grid.append(line)
    }
    let people = 0
    for (const row of screen.rows) body.append(member(row, row.role === "resource" ? 0 : ++people))
    const overlay = element("div", "overlay")
    if (meeting) band(overlay, meeting.span, domain, "focus")
    body.append(grid, overlay)
    chart.replaceChildren(axis(chart), body)
    if (!screen.starts.length) return
    body.classList.add("interactive")
    body.addEventListener("click", event => {
      const { left, right, width } = overlay.getBoundingClientRect()
      if (event.clientX < left || event.clientX > right) return
      act("near=" + Math.round(domain.start + (event.clientX - left) / width * (domain.end - domain.start)))
    })
  }
  function renderOptions() {
    const { starts, advice } = screen
    const list = byId("starts")
    list.classList.toggle("compact", starts.length <= 9)
    byId("earlier").disabled = !screen.earlier_start
    byId("later").disabled = !screen.later_start
    byId("count").textContent = starts.length ? plural(starts.length, "available start") : "No available starts"
    list.replaceChildren(...starts.map(start => {
      const item = element("button", "start")
      const attending = `${start.people} of ${planner.people}`
      item.id = "start-" + start.at
      item.setAttribute("aria-pressed", start.selected)
      item.setAttribute("aria-label", start.label + (start.best ? ", best on this date" : "") + ", " + attending)
      item.title = start.title + " · " + attending
      if (start.best) item.append(icon("star"))
      item.append(start.label)
      item.addEventListener("click", () => act("pick=" + start.at))
      return item
    }))
    const chosen = list.querySelector("[aria-pressed=true]")
    if (chosen && chosen.offsetLeft < list.scrollLeft) list.scrollLeft = chosen.offsetLeft
    else if (chosen) list.scrollLeft = Math.max(list.scrollLeft, chosen.offsetLeft + chosen.offsetWidth - list.clientWidth)
    const alternatives = byId("alternatives")
    if (starts.length) alternatives.replaceChildren(icon("star"), "Best on this date")
    else if (advice) {
      const button = element("button", "jump", advice.text)
      button.append(icon("arrow"))
      button.addEventListener("click", () => act("pick=" + advice.at))
      alternatives.replaceChildren(button)
    } else alternatives.textContent = "Adjust the duration or the attendance requirement."
  }
  function person(guest) {
    const info = element("div", "person")
    const tag = element("span", "tag")
    const name = element("span", "person-name", guest.label)
    name.title = guest.label
    info.append(tag, name, element("span", "person-hours", guest.hours))
    info.classList.toggle("expanded", guest.status !== null && guest.hours.length > 11)
    if (guest.status === null) {
      tag.textContent = "·"
      info.classList.toggle("absent", guest.hours === "Off")
      return info
    }
    const outside = guest.status === "outside-preference"
    const present = outside || guest.status === "available"
    info.classList.toggle("absent", !present)
    info.classList.toggle("outside", outside)
    info.title = guest.title
    tag.append(present ? icon(outside ? "clock" : "check") : "–")
    tag.setAttribute("role", "img")
    tag.setAttribute("aria-label", guest.reason)
    if (!present || outside) info.append(element("span", "reason", guest.reason))
    return info
  }
  function renderMeeting() {
    const { meeting } = screen
    byId("best").disabled = !screen.best_date
    byId("best-date").textContent = screen.best_date ?? ""
    byId("download-hold").disabled = byId("copy-slot").disabled = !meeting
    byId("rank").replaceChildren()
    if (meeting?.rank === 1) byId("rank").append(icon("star"), "Best match")
    else if (meeting) byId("rank").append(`#${meeting.rank} of ${meeting.of}`)
    const time = element("div", meeting ? "time" : "time blank", meeting ? "" : "No match")
    if (meeting) {
      time.classList.toggle("long", meeting.start.length + meeting.end.length > 10)
      time.append(element("span", "", meeting.start), element("span", "dash", "–"), element("span", "", meeting.end))
    }
    byId("meeting").replaceChildren(time, element("div", "where", screen.place))
    byId("attendance").textContent = screen.attendance
    byId("attendance").title = screen.hint
    byId("announcement").textContent = screen.announcement
    byId("participants").replaceChildren(...screen.people.map(person))
  }
  function paint() {
    const active = document.activeElement
    const focus = active.id
    byId("zone").value = byId("zone").title = screen.zone
    byId("duration").value = screen.duration
    byId("quorum").value = screen.quorum
    renderWeek()
    renderChart()
    renderOptions()
    renderMeeting()
    if (!active.isConnected && focus) byId(focus)?.focus({ preventScroll: true })
    if (location.hash !== screen.fragment) {
      try { history.replaceState(null, "", screen.fragment) } catch {}
    }
  }
  function act(gesture) {
    screen = ask(gesture)
    paint()
  }
  function save() {
    const url = URL.createObjectURL(new Blob([screen.meeting.hold], { type: "text/calendar;charset=utf-8" }))
    const link = element("a")
    link.href = url
    link.download = screen.meeting.file
    document.body.append(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 30000)
    notify("Tentative hold prepared. No invitations sent.")
  }
  async function copy() {
    const text = screen.meeting.copy
    try {
      await navigator.clipboard.writeText(text)
      notify("Time and date copied")
    } catch {
      const dialog = byId("copy-dialog")
      const field = dialog.querySelector("textarea")
      field.value = text
      dialog.showModal()
      field.select()
    }
  }
  let timeout
  function notify(message) {
    const box = byId("notice")
    box.textContent = message
    box.hidden = false
    clearTimeout(timeout)
    timeout = setTimeout(() => { box.hidden = true }, 3200)
  }
  const buttons = { next: "week=1", previous: "week=-1", hours: "whole-day", earlier: "start=-1", later: "start=1", best: "best" }
  for (const [id, gesture] of Object.entries(buttons)) byId(id).addEventListener("click", () => act(gesture))
  const lists = { zone: "zone", duration: "duration", quorum: "people" }
  for (const [id, name] of Object.entries(lists)) byId(id).addEventListener("change", event => act(name + "=" + event.target.value))
  byId("print").addEventListener("click", () => window.print())
  byId("guide").addEventListener("click", () => byId("instructions").showModal())
  byId("download-hold").addEventListener("click", save)
  byId("copy-slot").addEventListener("click", copy)
  for (const button of document.querySelectorAll(".dismiss")) {
    button.addEventListener("click", () => button.closest("dialog").close())
  }
  const keys = { ArrowLeft: "day=-1", ArrowRight: "day=1", "[": "start=-1", "]": "start=1" }
  window.addEventListener("keydown", event => {
    if (event.ctrlKey || event.altKey || event.metaKey || document.querySelector("dialog[open]")) return
    if (["SELECT", "TEXTAREA", "INPUT"].includes(event.target.tagName)) return
    if (event.key === "?") byId("guide").click()
    const gesture = keys[event.key]
    if (!gesture) return
    const dates = event.target.closest("#dates")
    const choices = event.target.closest("#starts")
    event.preventDefault()
    act(gesture)
    if (dates) byId("dates").querySelector("[aria-pressed=true]")?.focus({ preventScroll: true })
    if (choices) byId("starts").querySelector("[aria-pressed=true]")?.focus({ preventScroll: true })
  })
  let resize
  window.addEventListener("resize", () => {
    cancelAnimationFrame(resize)
    resize = requestAnimationFrame(renderChart)
  })
  window.addEventListener("hashchange", () => {
    screen = answer({ planner, fragment: location.hash, gesture: null, uid: randomId(), now: Math.floor(Date.now() / 1000) })
    paint()
  })
  setup()
  act(null)
}
openPlanner().catch(error => {
  document.querySelector("main").prepend(Object.assign(document.createElement("p"), { textContent: "The planner cannot start: " + error.message }))
})
