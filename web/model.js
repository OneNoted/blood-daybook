function plannerModel(data, fragment = "") {
  const clocks = new Map(data.clocks.map(clock => [clock.name, clock]))
  const packs = new Map(data.slots.map(pack => [pack.duration, pack]))
  const daySeconds = 86400
  const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
  const weekdays = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
  const months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
  const pad = number => String(number).padStart(2, "0")
  const clamp = (n, low, high) => Math.min(high, Math.max(low, n))
  const city = name => name.split("/").pop().replaceAll("_", " ")
  const localeDay = text => Date.parse(text + "T00:00:00Z") / 1000
  const iso = seconds => new Date(seconds * 1000).toISOString()
  const dayLabel = (day, brief = false) => {
    const [, m, d] = day.date.split("-").map(Number)
    const names = brief ? days : weekdays
    return `${names[day.weekday - 1]}, ${d} ${brief ? months[m - 1].slice(0, 3) : months[m - 1]}`
  }
  const elapsed = seconds => {
    const h = Math.floor(seconds / 3600)
    const m = Math.floor(seconds / 60) % 60
    const s = seconds % 60
    return [h && h + "h", m && m + "m", s && s + "s"].filter(Boolean).join(" ") || "0m"
  }
  const overlap = (a, b) => Math.max(0, Math.min(a.end, b.end) - Math.max(a.start, b.start))
  const firstRange = (ranges, instant) => {
    let a = 0, b = ranges.length
    while (a < b) {
      const mid = Math.floor((a + b) / 2)
      if (ranges[mid].end <= instant) a = mid + 1
      else b = mid
    }
    return a
  }
  const clipped = (ranges, span) => {
    const parts = []
    for (let i = firstRange(ranges, span.start); i < ranges.length && ranges[i].start < span.end; i++) {
      const range = ranges[i]
      parts.push({ start: Math.max(span.start, range.start), end: Math.min(span.end, range.end) })
    }
    return parts
  }
  const covers = (ranges, span) => {
    const range = ranges[firstRange(ranges, span.start)]
    return !!range && range.start <= span.start && range.end >= span.end
  }
  const offsetText = offset => {
    const n = Math.abs(offset)
    return `${offset < 0 ? "−" : "+"}${pad(Math.floor(n / 3600))}:${pad(Math.floor(n / 60) % 60)}${n % 60 ? ":" + pad(n % 60) : ""}`
  }
  function offset(instant, zone = state.zone) {
    const sections = clocks.get(zone).sections
    return (sections.find(s => s.span.end > instant) || sections[sections.length - 1]).offset
  }
  function wall(instant, zone = state.zone) {
    return iso(instant + offset(instant, zone)).slice(0, 19)
  }
  function time(instant, zone = state.zone) {
    const stamp = wall(instant, zone)
    return stamp.slice(11, stamp.endsWith(":00") ? 16 : 19)
  }
  function repeated(instant, zone = state.zone) {
    const local = instant + offset(instant, zone)
    return clocks.get(zone).sections.some(section => {
      const other = local - section.offset
      return other !== instant && other >= section.span.start && other < section.span.end
    })
  }
  function localRange(span, zone = state.zone, basis = currentDay().date) {
    const start = wall(span.start, zone), end = wall(span.end, zone)
    const note = stamp => {
      const delta = Math.round((localeDay(stamp.slice(0, 10)) - localeDay(basis)) / daySeconds)
      return delta ? ` (${delta > 0 ? "+" : ""}${delta}d)` : ""
    }
    const change = offset(span.start, zone) !== offset(span.end, zone) || repeated(span.start, zone) || repeated(span.end, zone)
    const label = (n, stamp) => time(n, zone) + (change ? " " + offsetText(offset(n, zone)) : "") + note(stamp)
    return [label(span.start, start), label(span.end, end)]
  }
  function detail(row, choice) {
    const { span } = choice
    const duration = span.end - span.start
    const available = covers(row.free, span)
    const within = clipped(row.preferred, span).reduce((sum, range) => sum + range.end - range.start, 0)
    const outside = available && row.member.role !== "resource" ? duration - within : 0
    const status = !covers(row.open, span) ? "Outside hours" : !available ? "Reserved"
      : outside ? elapsed(outside) + " outside preference" : row.member.role === "resource" ? "Available" : "Preferred"
    return { available, outside, status, times: localRange(span, row.member.zone) }
  }
  function currentClock() { return clocks.get(state.zone) }
  function currentDay() { return currentClock().days[state.day] }
  function currentPack() { return packs.get(state.duration) }
  function dayIndex(at) {
    const days = currentClock().days
    return clamp(firstRange(days, at), 0, days.length - 1)
  }
  function ranked(day = null) {
    return currentPack().choices.filter(c => c.people >= state.quorum &&
      (!day || (day.start <= c.span.start && c.span.start < day.end)))
  }
  function starts(day = currentDay()) {
    return ranked(day).sort((a, b) => a.span.start - b.span.start)
  }
  function selected() {
    return state.at === null ? null : currentPack().choices.find(c => c.span.start === state.at && c.people >= state.quorum) || null
  }
  function choose(at) {
    const item = currentPack().choices.find(c => c.span.start === at && c.people >= state.quorum)
    if (!item) return false
    state.day = dayIndex(at)
    state.at = at
    return true
  }
  function setDay(index, keep = false) {
    const clock = currentClock()
    state.day = clamp(index, 0, clock.days.length - 1)
    const choices = ranked(currentDay())
    if (keep && choices.some(c => c.span.start === state.at)) return
    state.at = choices[0]?.span.start ?? null
  }
  function setZone(zone) {
    if (!clocks.has(zone)) return false
    const day = currentDay()
    const anchor = state.at ?? clamp((day.start + day.end) / 2, data.window.start, data.window.end - 1)
    state.zone = zone
    setDay(dayIndex(anchor), true)
    return true
  }
  function setDuration(value) {
    if (!packs.has(value)) return false
    state.duration = value
    setDay(state.day, true)
    return true
  }
  function setQuorum(value) {
    if (!Number.isInteger(value) || value < data.required || value > data.people) return false
    state.quorum = value
    setDay(state.day, true)
    return true
  }
  function jumpBest() {
    const best = ranked()[0]
    return best ? choose(best.span.start) : false
  }
  function moveStart(delta) {
    const options = starts()
    const i = options.findIndex(c => c.span.start === state.at)
    const choice = options[i + delta]
    return choice ? choose(choice.span.start) : false
  }
  function week() {
    const day = currentDay()
    const monday = localeDay(day.date) - (day.weekday - 1) * daySeconds
    const page = []
    for (let i = 0; i < 7; i++) {
      const date = iso(monday + i * daySeconds).slice(0, 10)
      const index = currentClock().days.findIndex(entry => entry.date === date)
      const item = currentClock().days[index]
      const choices = item ? ranked(item) : []
      page.push({ date, index, day: item, label: days[i], choices })
    }
    return page
  }
  function moveWeek(direction) {
    const date = localeDay(currentDay().date)
    const target = date + 7 * daySeconds * direction
    const all = currentClock().days
    const index = all.findIndex(d => localeDay(d.date) >= target)
    setDay(index < 0 ? all.length - 1 : index)
  }
  function domain() {
    const day = currentDay()
    const full = { start: Math.max(day.start, data.window.start), end: Math.min(day.end, data.window.end) }
    if (state.full) return full
    const windows = data.rows.filter(row => row.member.role !== "optional").flatMap(row => clipped(row.open, full))
    if (!windows.length) return full
    const first = Math.min(...windows.map(w => w.start))
    const last = Math.max(...windows.map(w => w.end))
    const start = day.start + Math.floor((first - day.start) / 3600 - 0.25) * 3600
    const end = day.start + Math.ceil((last - day.start) / 3600 + 0.25) * 3600
    return { start: Math.max(full.start, start), end: Math.min(full.end, end) }
  }
  function ticks(span) {
    const ticks = []
    for (const section of currentClock().sections) {
      const start = Math.max(span.start, section.span.start)
      const end = Math.min(span.end, section.span.end)
      const floor = Math.ceil((start + section.offset) / 3600) * 3600 - section.offset
      for (let t = floor; t < end; t += 3600) ticks.push({ t, label: time(t), offset: section.offset })
    }
    return ticks
  }
  function reset(hash = "") {
    const values = new URLSearchParams(hash.replace(/^#/, ""))
    state.zone = clocks.has(values.get("zone")) ? values.get("zone") : data.zone
    const length = Number(values.get("minutes")) * 60
    state.duration = packs.has(length) ? length : data.slots[0].duration
    const people = Number(values.get("people"))
    state.quorum = Number.isInteger(people) ? clamp(people, data.required, data.people) : data.required
    state.full = values.get("full") === "1"
    if (values.has("at") && choose(Number(values.get("at")))) return
    const index = currentClock().days.findIndex(day => day.date === values.get("date"))
    if (index >= 0) setDay(index)
    else if (!jumpBest()) setDay(0)
  }
  function hash() {
    const values = new URLSearchParams({ zone: state.zone, date: currentDay().date, minutes: state.duration / 60, people: state.quorum })
    if (state.at !== null) values.set("at", state.at)
    if (state.full) values.set("full", "1")
    return "#" + values.toString()
  }
  const state = {}
  reset(fragment)
  return {
    data, state, months, weekdays, days, dayLabel, city, elapsed, iso, pad, time, wall, offset, offsetText, repeated,
    currentClock, currentDay, currentPack, dayIndex, selected, ranked, starts, week, domain, ticks,
    overlap, covers, clipped, detail, localRange, choose, setDay, setZone, setDuration, setQuorum,
    moveStart, moveWeek, jumpBest, reset, hash
  }
}
