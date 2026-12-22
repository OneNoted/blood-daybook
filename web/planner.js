function openPlanner() {
  const byId = id => document.getElementById(id)
  const data = JSON.parse(byId("data").textContent)
  const m = plannerModel(data, location.hash)
  const { state } = m
  const svg = "http://www.w3.org/2000/svg"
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
  const position = (t, span) => (t - span.start) / (span.end - span.start)
  function band(container, span, domain, style, note = "") {
    const part = element("span", style)
    const a = position(Math.max(span.start, domain.start), domain)
    const b = position(Math.min(span.end, domain.end), domain)
    if (b <= a) return
    part.style.left = percent(a)
    part.style.width = percent(b - a)
    if (note) part.title = note
    container.append(part)
  }
  function options(selector, values) {
    const select = byId(selector)
    for (const [value, text] of values) select.add(new Option(text, value))
    select.disabled = values.length < 2
  }
  function setup() {
    document.title = data.team + " · Daybook"
    byId("team").textContent = data.team
    byId("team").title = data.team
    const cities = data.clocks.map(clock => m.city(clock.name))
    options("zone", data.clocks.map((clock, i) => [
      clock.name, cities.indexOf(cities[i]) === cities.lastIndexOf(cities[i]) ? cities[i] : clock.name
    ]))
    options("duration", data.slots.map(pack => pack.duration).sort((a, b) => a - b).map(n => [n, n / 60 + " min"]))
    const people = []
    for (let k = data.required; k <= data.people; k++) {
      const label = k === data.people ? `All ${k}` : k === data.required ? `${k}+ required` : `At least ${k}`
      people.push([k, label])
    }
    options("quorum", people)
    byId("extent").textContent = `${data.clocks[0].days[0].date} – ${data.clocks[0].days.at(-1).date} · ${data.zone}`
    byId("grid-step").textContent = `${data.step / 60} min grid · Offline snapshot`
  }
  function renderWeek() {
    const day = m.currentDay()
    const [year, month] = day.date.split("-")
    byId("month").replaceChildren(m.months[Number(month) - 1] + " ", element("span", "", year))
    byId("date").textContent = m.dayLabel(day)
    const week = m.week()
    const indexes = week.filter(d => d.day).map(d => d.index)
    byId("previous").disabled = Math.min(...indexes) === 0
    byId("next").disabled = Math.max(...indexes) === m.currentClock().days.length - 1
    const nav = byId("dates")
    nav.replaceChildren()
    for (const entry of week) {
      const { date, label, index, day, choices } = entry
      const tile = element("button", "date")
      tile.id = "date-" + date
      const top = element("span", "day-head")
      top.append(element("span", "weekday", label), element("span", "number", Number(date.slice(-2))))
      const strip = element("span", "preview")
      const count = choices.length
      if (day) {
        const common = m.clipped(data.common, day)
        for (const range of common) band(strip, range, day, "shared")
        for (const range of m.clipped(data.everyone, day)) band(strip, range, day, "all")
        tile.setAttribute("aria-label", `${m.dayLabel(day)}, ${plural(count, "start")}`)
        tile.title = m.dayLabel(day) + " · " + plural(count, "available start")
        tile.setAttribute("aria-pressed", index === state.day)
        tile.addEventListener("click", () => { m.setDay(index, true); paint() })
      } else {
        tile.disabled = true
        tile.setAttribute("aria-label", date + ", outside the snapshot")
      }
      const sub = element("span", "count", !day ? "—" : !count ? "No starts" : plural(count, "start"))
      if (!count) tile.classList.add("empty")
      tile.append(top, strip, sub)
      nav.append(tile)
    }
  }
  function axis(chart, domain, marks) {
    const row = element("div", "line axis")
    const clock = element("span", "label")
    const city = m.city(state.zone)
    clock.append(icon("globe"), city)
    clock.title = state.zone
    const scale = element("div", "scale")
    const width = chart.clientWidth - parseFloat(getComputedStyle(chart).getPropertyValue("--label"))
    const unit = Math.max(1, Math.ceil(marks.length * 38 / Math.max(1, width)))
    let last = -Infinity
    for (const tick of marks) {
      const x = position(tick.t, domain)
      const hour = Number(tick.label.slice(0, 2))
      const repeat = m.repeated(tick.t)
      if (!repeat && (hour % unit || x * width - last < 28)) continue
      if (repeat && x * width - last < 17) continue
      const text = element("span", repeat ? "fold" : "", m.pad(hour))
      text.title = tick.label + " UTC" + m.offsetText(tick.offset)
      text.style.left = percent(x)
      scale.append(text)
      last = x * width
    }
    row.append(clock, scale)
    chart.append(row)
  }
  function note(day, domain) {
    const messages = []
    if (data.window.start > day.start || data.window.end < day.end) messages.push("Partial day in this clock")
    for (const section of m.currentClock().sections.slice(1)) {
      const t = section.span.start
      if (t >= day.start && t < day.end) {
        const diff = section.offset - m.offset(t - 1)
        messages.push(`Clocks move ${diff > 0 ? "forward" : "back"} ${m.elapsed(Math.abs(diff))} at ${m.time(t)} (new time)`)
      }
    }
    if (m.selected()?.span.end > domain.end) messages.push("Meeting continues into the next date")
    byId("clock-note").textContent = messages.join(" · ")
    byId("clock-note").hidden = !messages.length
  }
  function renderChart() {
    const chart = byId("chart")
    const day = m.currentDay()
    const choice = m.selected()
    const domain = m.domain()
    const ticks = m.ticks(domain)
    chart.replaceChildren()
    note(day, domain)
    byId("hours").textContent = state.full ? "Shift hours" : "Full day"
    byId("hours").setAttribute("aria-pressed", state.full)
    axis(chart, domain, ticks)
    const body = element("div", "lanes")
    const grid = element("div", "grid")
    for (const tick of ticks) {
      const line = element("span", m.repeated(tick.t) ? "fold" : "")
      line.style.left = percent(position(tick.t, domain))
      grid.append(line)
    }
    let guests = 0
    for (const row of data.rows) {
      const { label, role, zone } = row.member
      const member = element("div", "line member " + role)
      const name = element("div", "label")
      const mark = element("span", "mark")
      if (role === "resource") mark.append(icon("room"))
      else mark.textContent = m.pad(++guests)
      const who = element("div", "who")
      who.append(element("b", "", label), element("span", "", m.city(zone) + " · " + role))
      who.title = label + " · " + zone + " · " + role
      name.append(mark, who)
      const track = element("div", "track off")
      const bands = []
      const add = (ranges, style, title) => {
        for (const range of m.clipped(ranges, domain)) {
          const message = title + " " + m.localRange(range).join("–")
          band(track, range, domain, style, message)
          if (style === "free") bands.push(message)
        }
      }
      add(row.open, "reserved", "Reserved")
      add(row.free, "free", "Available")
      add(row.preferred, "preferred", role === "resource" ? "Available" : "Preferred")
      track.setAttribute("role", "img")
      track.setAttribute("aria-label", (bands.join(", ") || "No openings") + " in " + state.zone)
      member.append(name, track)
      body.append(member)
    }
    const overlay = element("div", "overlay")
    if (choice) band(overlay, choice.span, domain, "focus")
    body.append(grid, overlay)
    chart.append(body)
    const starts = m.starts()
    if (!starts.length) return
    body.classList.add("interactive")
    body.addEventListener("click", event => {
      const rect = overlay.getBoundingClientRect()
      if (event.clientX < rect.left || event.clientX > rect.right) return
      const point = domain.start + (event.clientX - rect.left) / rect.width * (domain.end - domain.start)
      const distance = item => Math.abs(point - item.span.start)
      m.choose(starts.reduce((a, b) => distance(a) <= distance(b) ? a : b).span.start)
      paint()
    })
  }
  function renderOptions() {
    const list = byId("starts")
    list.replaceChildren()
    const choices = m.starts()
    const first = m.ranked(m.currentDay())[0]
    list.classList.toggle("compact", choices.length <= 9)
    const index = choices.findIndex(c => c.span.start === state.at)
    byId("earlier").disabled = index <= 0
    byId("later").disabled = index < 0 || index === choices.length - 1
    byId("count").textContent = choices.length ? plural(choices.length, "available start") : "No available starts"
    for (const choice of choices) {
      const t = choice.span.start
      const name = m.time(t) + (m.repeated(t) ? " " + m.offsetText(m.offset(t)) : "")
      const item = element("button", "start")
      item.id = "start-" + t
      item.setAttribute("aria-pressed", t === state.at)
      item.setAttribute("aria-label", name + (choice === first ? ", best on this date" : "") + ", " + choice.people + " of " + data.people)
      item.title = m.localRange(choice.span).join("–") + " · " + choice.people + " of " + data.people
      if (choice === first) item.append(icon("star"))
      item.append(name)
      item.addEventListener("click", () => { m.choose(t); paint() })
      list.append(item)
      if (t === state.at) {
        if (item.offsetLeft < list.scrollLeft) list.scrollLeft = item.offsetLeft
        else if (item.offsetLeft + item.offsetWidth > list.scrollLeft + list.clientWidth) {
          list.scrollLeft = item.offsetLeft + item.offsetWidth - list.clientWidth
        }
      }
    }
    const alternatives = byId("alternatives")
    alternatives.replaceChildren()
    if (first) {
      alternatives.append(icon("star"), "Best on this date")
      return
    }
    const days = m.currentClock().days
    const next = days.slice(state.day + 1).find(day => m.ranked(day).length)
    const other = next ? m.ranked(next)[0] : m.ranked()[0]
    if (other) {
      const day = m.currentClock().days[m.dayIndex(other.span.start)]
      const button = element("button", "jump", "Try " + m.dayLabel(day))
      button.append(icon("arrow"))
      button.addEventListener("click", () => { m.choose(other.span.start); paint() })
      alternatives.append(button)
    } else alternatives.textContent = "Adjust the duration or the attendance requirement."
  }

  function renderMeeting() {
    const choice = m.selected()
    const ranked = m.ranked()
    const best = ranked[0]
    const date = m.dayLabel(m.currentDay(), true)
    const panel = byId("meeting")
    const attendance = byId("attendance")
    const rank = byId("rank")
    const people = byId("participants")
    const resources = data.rows.filter(row => row.member.role === "resource").length
    byId("best").disabled = !best
    byId("best-date").textContent = best ? m.dayLabel(m.currentClock().days[m.dayIndex(best.span.start)], true) : ""
    byId("download-hold").disabled = !choice
    byId("copy-slot").disabled = !choice
    panel.replaceChildren()
    rank.replaceChildren()
    people.replaceChildren()
    if (choice) {
      const match = choice === best
      if (match) rank.append(icon("star"))
      rank.append(match ? "Best match" : `#${ranked.indexOf(choice) + 1} of ${ranked.length}`)
      const times = element("div", "time")
      const [a, b] = m.localRange(choice.span)
      if (a.length + b.length > 10) times.classList.add("long")
      times.append(element("span", "", a), element("span", "dash", "–"), element("span", "", b))
      const here = element("div", "where", `${date} · ${m.city(state.zone)} · ${state.duration / 60} min`)
      panel.append(times, here)
      attendance.textContent = `${choice.people} of ${data.people} people` + (resources ? ` · ${plural(resources, "resource")} free` : "")
      const worst = choice.worst ? m.elapsed(choice.worst) + " maximum outside preference" : "Within all attendees’ preferences"
      attendance.title = worst
      byId("announcement").textContent = `${date}, ${a} to ${b}, ${m.city(state.zone)}. ${attendance.textContent}. ${worst}.`
    } else {
      panel.append(element("div", "time blank", "No match"), element("div", "where", date + " · " + m.city(state.zone)))
      attendance.textContent = "Available time on this date"
      attendance.title = "Local shifts within the snapshot, less reservations"
      byId("announcement").textContent = date + ", no available starts"
    }
    for (const row of data.rows) {
      const info = element("div", "person")
      const { label, zone } = row.member
      const tag = element("span", "tag")
      const name = element("span", "person-name", label)
      name.title = label
      const hours = element("span", "person-hours")
      if (choice) {
        const { times, available, outside, status } = m.detail(row, choice)
        if (!available) {
          info.classList.add("absent")
          tag.textContent = "–"
        } else if (outside) {
          info.classList.add("outside")
          tag.append(icon("clock"))
        } else tag.append(icon("check"))
        const timed = times.join("–")
        hours.textContent = timed
        if (timed.length > 11) info.classList.add("expanded")
        info.title = `${label} · ${zone} · ${status}`
        tag.setAttribute("role", "img")
        tag.setAttribute("aria-label", status)
        if (!available || outside) info.append(element("span", "reason", status))
      } else {
        const available = m.clipped(row.free, m.currentDay()).reduce((sum, range) => sum + range.end - range.start, 0)
        hours.textContent = available ? m.elapsed(available) : "Off"
        tag.textContent = "·"
        if (!available) info.classList.add("absent")
      }
      info.prepend(tag, name, hours)
      people.append(info)
    }
  }
  function paint() {
    const active = document.activeElement
    const focus = active.id
    byId("zone").value = state.zone
    byId("zone").title = state.zone
    byId("duration").value = state.duration
    byId("quorum").value = state.quorum
    renderWeek()
    renderChart()
    renderOptions()
    renderMeeting()
    if (!active.isConnected && focus) byId(focus)?.focus({ preventScroll: true })
    const hash = m.hash()
    if (location.hash !== hash) {
      try { history.replaceState(null, "", hash) } catch {}
    }
  }
  function compact(instant) {
    return m.iso(instant).replaceAll("-", "").replaceAll(":", "").replace(".000", "")
  }
  function hold() {
    const c = m.selected()
    if (!c) return
    const uid = Array.from(crypto.getRandomValues(new Uint8Array(16)), x => x.toString(16).padStart(2, "0")).join("")
    const text = [
      "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Local//Meeting hold//EN", "BEGIN:VEVENT",
      "UID:" + uid, "DTSTAMP:" + compact(Math.floor(Date.now() / 1000)), "DTSTART:" + compact(c.span.start),
      "DTEND:" + compact(c.span.end), "SUMMARY:Meeting hold", "STATUS:TENTATIVE", "END:VEVENT", "END:VCALENDAR", ""
    ].join("\r\n")
    const url = URL.createObjectURL(new Blob([text], { type: "text/calendar;charset=utf-8" }))
    const link = element("a")
    link.href = url
    link.download = "meeting-" + compact(c.span.start) + ".ics"
    document.body.append(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 30000)
    notify("Tentative hold prepared. No invitations sent.")
  }
  async function copy() {
    const choice = m.selected()
    if (!choice) return
    const { span } = choice
    const text = `${m.currentDay().date} · ${m.localRange(span).join("–")} ${state.zone} (${m.elapsed(state.duration)})\n${m.iso(span.start).slice(0, 19)}Z – ${m.iso(span.end).slice(0, 19)}Z`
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
  function on(id, run) {
    byId(id).addEventListener("click", () => { run(); paint() })
  }
  function change(id, run) {
    byId(id).addEventListener("change", event => { run(event.target.value); paint() })
  }
  change("zone", m.setZone)
  change("duration", value => m.setDuration(Number(value)))
  change("quorum", value => m.setQuorum(Number(value)))
  on("next", () => m.moveWeek(1))
  on("previous", () => m.moveWeek(-1))
  on("hours", () => { state.full = !state.full })
  on("earlier", () => m.moveStart(-1))
  on("later", () => m.moveStart(1))
  on("best", m.jumpBest)
  byId("print").addEventListener("click", () => window.print())
  byId("guide").addEventListener("click", () => byId("instructions").showModal())
  byId("download-hold").addEventListener("click", hold)
  byId("copy-slot").addEventListener("click", copy)
  for (const button of document.querySelectorAll(".dismiss")) {
    button.addEventListener("click", () => button.closest("dialog").close())
  }
  window.addEventListener("keydown", event => {
    if (event.ctrlKey || event.altKey || event.metaKey || document.querySelector("dialog[open]")) return
    if (["SELECT", "TEXTAREA", "INPUT"].includes(event.target.tagName)) return
    if (event.key === "?") { byId("guide").click(); return }
    const dates = event.target.closest("#dates")
    const choices = event.target.closest("#starts")
    if (event.key === "ArrowLeft") m.setDay(state.day - 1)
    else if (event.key === "ArrowRight") m.setDay(state.day + 1)
    else if (event.key === "[") m.moveStart(-1)
    else if (event.key === "]") m.moveStart(1)
    else return
    event.preventDefault()
    paint()
    if (dates) byId("date-" + m.currentDay().date)?.focus({ preventScroll: true })
    if (choices) byId("start-" + state.at)?.focus({ preventScroll: true })
  })
  let resize
  window.addEventListener("resize", () => {
    cancelAnimationFrame(resize)
    resize = requestAnimationFrame(renderChart)
  })
  window.addEventListener("hashchange", () => { m.reset(location.hash); paint() })
  setup()
  paint()
}
openPlanner()
