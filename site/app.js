import { DAY, WEEK, cityOf, idsOf, newPerson, readTeam, toClock, toMinutes, writeTeam } from "./team.js"
import { NEW_NAMES } from "./names.js"
import { needZones, openEngine, readCalendar, readCities } from "./engine.js"

const STEP = 15
const DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
const id = name => document.getElementById(name)
const lanes = id("lanes")
const example = id("team-file").textContent
const { timeZone } = Intl.DateTimeFormat().resolvedOptions()
const home = NEW_NAMES[timeZone] ?? timeZone

const make = (tag, look = "", text = "") => {
  const item = document.createElement(tag)
  if (look) item.className = look
  if (text !== "") item.textContent = text
  return item
}
const isoDay = date => date.toISOString().slice(0, 10)
const addDays = (day, n) => isoDay(new Date(Date.parse(day) + n * 86400000))
const nextMonday = () => {
  const now = new Date()
  const today = isoDay(new Date(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())))
  return addDays(today, 7 - (now.getDay() + 6) % 7)
}
const names = people => new Intl.ListFormat("en-GB").format(people)
const COUNT = ["", "", "", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`
const lasting = minutes => minutes < 60 ? plural(minutes, "minute") : minutes % 60 ? `${minutes / 60} hours` : plural(minutes / 60, "hour")

let board = { team: readTeam(example), first: nextMonday(), minutes: 45, spot: "" }
let answer, reply, drag, edited, shared
const past = []

function ask(gesture = null) {
  const calendars = []
  const text = writeTeam(board.team, file => {
    calendars.push({ path: `/board/${calendars.length}/${file.name}`, base64: file.base64 })
    return `${calendars.length - 1}/${file.name}`
  })
  const uid = crypto.randomUUID()
  const result = answer({
    team: text, files: calendars, first: board.first, days: 7, minutes: board.minutes,
    fragment: "#full=1" + board.spot, gesture, uid, now: Math.floor(Date.now() / 1000)
  })
  const found = new URLSearchParams(result.screen.fragment.slice(1))
  board.spot = ["date", "at"].filter(key => found.has(key)).map(key => `&${key}=${found.get(key)}`).join("")
  reply = result
}

const place = at => (at - reply.screen.domain.start) / (reply.screen.domain.end - reply.screen.domain.start)
const percent = part => `${100 * part}%`

function lay(item, start, end) {
  const from = Math.max(0, place(start))
  item.style.left = percent(from)
  item.style.width = percent(Math.min(1, place(end)) - from)
  return item
}

function visits(index, { days, from, to }) {
  const { start, end } = reply.screen.domain
  const offset = reply.offsets[index]
  const found = []
  for (let day = Math.floor((start + offset) / 86400) - 1; day * 86400 < end + offset; day++) {
    if (!days.includes(WEEK[(day + 3) % 7])) continue
    const at = minute => (day * DAY + minute) * 60 - offset
    found.push({ day, start: at(from), end: at(to <= from ? to + DAY : to) })
  }
  return found
}

function edge(index, side, at) {
  const person = board.team.people[index]
  const track = lanes.children[index].querySelector(".track")
  const handle = track.querySelector("." + side)
  const shown = at !== undefined
  handle.hidden = !shown
  if (!shown) return
  handle.style.left = percent(place(at))
  handle.classList.toggle("inside", (side === "from" ? place(at) : 1 - place(at)) * track.clientWidth < 48)
  handle.firstChild.textContent = toClock(person[side] % DAY)
  handle.setAttribute("aria-valuenow", person[side])
  handle.setAttribute("aria-valuetext", `${toClock(person[side] % DAY)} in ${cityOf(person.zone)}`)
  handle.setAttribute("aria-label", `${person.name} ${side === "from" ? "starts" : "stops"} work`)
}

function newRow() {
  const row = make("li")
  const who = make("button", "who")
  who.setAttribute("popovertarget", "editor")
  who.append(make("b"), make("span", "city"))
  const track = make("div", "track")
  track.append(make("div", "bands"), make("div", "blocks"))
  for (const side of ["from", "to"]) {
    const handle = make("button", "edge " + side)
    handle.append(make("span"))
    handle.setAttribute("role", "slider")
    handle.setAttribute("aria-valuemin", 0)
    handle.setAttribute("aria-valuemax", DAY)
    track.append(handle)
  }
  track.append(make("span", "here"))
  row.append(who, make("span", "local"), track)
  return row
}

function drawRow(index) {
  const { screen } = reply
  const person = board.team.people[index]
  const row = lanes.children[index]
  const guest = screen.people[index]
  const [who, local, track] = row.children
  who.firstChild.textContent = person.name
  who.lastChild.textContent = cityOf(person.zone)
  who.setAttribute("aria-label", `${person.name}, ${cityOf(person.zone)}. Change hours, city or calendar`)
  const present = guest.status === "available" || guest.status === "outside-preference"
  row.classList.toggle("absent", guest.status !== null && !present)
  row.classList.toggle("guest", person.role === "optional")
  local.textContent = guest.status === null ? "" : present ? guest.hours : "not there"

  const open = screen.rows[index].bands.filter(band => band.kind === "reserved").map(band => band.span)
  track.querySelector(".bands").replaceChildren(...screen.rows[index].bands
    .filter(band => band.kind !== "preferred")
    .map(({ span, kind }) => lay(make("span", kind === "free" ? "free" : "taken"), span.start, span.end)))

  const blocks = []
  person.busy.forEach((item, at) => {
    for (const visit of visits(index, { days: [item.day], from: item.from, to: item.to })) {
      for (const span of open) {
        const start = Math.max(visit.start, span.start), end = Math.min(visit.end, span.end)
        if (end <= start) continue
        const block = lay(make("button", "block"), start, end)
        block.dataset.item = at
        block.setAttribute("aria-label", `${person.name} is busy on ${DAY_NAMES[WEEK.indexOf(item.day)]}s from ${toClock(item.from)} to ${toClock(item.to)}. Remove`)
        block.title = "Click to remove, drag to move"
        blocks.push(block)
      }
    }
  })
  track.querySelector(".blocks").replaceChildren(...blocks)

  const shifts = visits(index, person)
  const inside = at => at >= screen.domain.start && at <= screen.domain.end
  edge(index, "from", shifts.map(shift => shift.start).find(at => inside(at) && at < screen.domain.end))
  edge(index, "to", shifts.map(shift => shift.end).find(at => inside(at) && at > screen.domain.start))

  const here = track.querySelector(".here")
  here.hidden = !screen.meeting
  if (screen.meeting) {
    here.style.left = percent((place(screen.meeting.span.start) + place(screen.meeting.span.end)) / 2)
    here.textContent = present ? guest.hours.split("–")[0].slice(0, 5) : "–"
  }
}

function drawDays() {
  const { screen } = reply
  const last = addDays(board.first, 6)
  const text = (day, options) => new Date(day).toLocaleDateString("en-GB", { timeZone: "UTC", ...options })
  id("week").textContent = `${text(board.first, { day: "numeric", month: "short" })} to ${text(last, { day: "numeric", month: "short", year: "numeric" })}`
  id("days").replaceChildren(...screen.week.map(day => {
    const tab = make("button", "day" + (day.starts ? "" : " none"))
    tab.id = "day-" + day.weekday
    tab.append(make("b", "", `${day.weekday} ${Number(day.date.slice(8))}`), make("span", "", day.starts ? plural(day.starts, "start") : "none"))
    tab.setAttribute("aria-pressed", day.name === screen.date)
    tab.setAttribute("aria-label", `${day.name}, ${day.starts ? plural(day.starts, "possible start") : "no time for all"}`)
    tab.addEventListener("click", () => act("date=" + day.index))
    return tab
  }))
}

function drawRibbon() {
  const { screen, miss } = reply
  const today = screen.week.find(day => day.name === screen.date)
  id("shared").replaceChildren(...today.shared.map(span => lay(make("span"), span.start, span.end)))
  const ribbon = id("ribbon")
  const span = screen.meeting?.span ?? (miss && { start: Date.parse(miss.slot.start_utc) / 1000, end: Date.parse(miss.slot.end_utc) / 1000 })
  ribbon.hidden = !span || !screen.meeting && miss.barriers.length === board.team.people.length
  ribbon.classList.toggle("miss", !screen.meeting)
  if (!ribbon.hidden) lay(ribbon, span.start, span.end)
  id("scale").replaceChildren(...screen.ticks.map(tick => {
    const mark = make("span", tick.hour % 6 ? tick.hour % 2 ? "odd" : "even" : "main", String(tick.hour).padStart(2, "0"))
    mark.style.left = percent(place(tick.at))
    return mark
  }))
}

function homeTime(at) {
  const show = (zone, options) => new Date(at * 1000).toLocaleString("en-GB", { timeZone: zone, ...options })
  const clock = { hour: "2-digit", minute: "2-digit" }
  const zones = [board.team.zone, ...board.team.people.map(person => person.zone)]
  const here = show(home, { weekday: "long", ...clock })
  if (zones.some(zone => show(zone, { weekday: "long", ...clock }) === here)) return ""
  const same = show(home, { weekday: "long" }) === show(board.team.zone, { weekday: "long" })
  return ` Your own clock will say ${show(home, clock)}${same ? "" : " on " + show(home, { weekday: "long" })}.`
}

function drawAnswer() {
  const { screen, miss } = reply
  const { people } = board.team
  const { meeting } = screen
  const day = screen.date
  const choices = []
  const choice = (text, run) => {
    const button = make("button", "choice", text)
    button.addEventListener("click", run)
    choices.push(button)
  }
  id("save").hidden = id("copy").hidden = !meeting
  if (meeting) {
    const missing = people.filter((_, i) => !["available", "outside-preference"].includes(screen.people[i].status)).map(person => person.name)
    const crowd = missing.length ? `Everyone but ${names(missing)} can make it.` : `${people.length === 1 ? "The one person" : people.length === 2 ? "Both" : "All " + (COUNT[people.length] ?? people.length)} can make it.`
    id("when").textContent = `${day} at ${meeting.start}`
    id("how").textContent = `${lasting(board.minutes)}, until ${meeting.end} in ${screen.city}. ${crowd}${homeTime(meeting.span.start)}`
    const others = screen.starts.filter(start => !start.selected)
    const near = others.toSorted((a, b) => Math.abs(a.at - meeting.span.start) - Math.abs(b.at - meeting.span.start)).slice(0, 6).toSorted((a, b) => a.at - b.at)
    for (const start of near) choice(start.label, () => act("pick=" + start.at))
    id("also").textContent = near.length ? "Also possible" : ""
  } else {
    const ids = idsOf(people)
    const away = miss?.barriers.map(barrier => people[ids.indexOf(barrier.member.id)]) ?? []
    const at = miss?.slot.start.slice(11, 16)
    id("when").textContent = `No time on ${day}`
    id("how").textContent = !miss ? `${lasting(board.minutes)} do not fit into that day.`
      : screen.rows.every(row => !row.bands.length) ? "Nobody works on that day."
      : away.length === people.length ? "Nobody is free for that long on that day."
      : `Everyone but ${names(away.map(person => person.name))} can make ${at} in ${screen.city}.`
    id("also").textContent = ""
    if (screen.advice) choice(screen.advice.text, () => act("pick=" + screen.advice.at))
    else choice("Try the next week", () => turn(1))
    if (away.length === 1 && people.filter(person => person.role === "required").length > 1) {
      choice(`Meet without ${away[0].name}`, () => change(() => { away[0].role = "optional" }))
    }
  }
  id("choices").replaceChildren(...choices)
}

function drawControls() {
  const { team, minutes } = board
  const zones = [...new Set([team.zone, ...team.people.map(person => person.zone), home, "UTC"])]
  id("clock").replaceChildren(...zones.map(zone => new Option(zone === home && home !== "UTC" ? `${cityOf(zone)} (yours)` : cityOf(zone), zone, false, zone === team.zone)))
  id("length").value = minutes
  id("undo").disabled = !past.length
  id("team-file").textContent = writeTeam(team)
}

function draw() {
  while (lanes.children.length > board.team.people.length) lanes.lastChild.remove()
  while (lanes.children.length < board.team.people.length) lanes.append(newRow())
  const focus = document.activeElement
  const held = focus.closest?.(".track")?.parentElement
  const at = held && [...lanes.children].indexOf(held)
  const { id: name } = focus
  drawDays()
  board.team.people.forEach((_, i) => drawRow(i))
  drawRibbon()
  drawAnswer()
  drawControls()
  if (!focus.isConnected) (id(name) ?? lanes.children[at]?.querySelector(".from"))?.focus({ preventScroll: true })
}

function settle() {
  id("notice").hidden = true
  id("spoken").textContent = `${id("when").textContent}. ${id("how").textContent}`
  try { history.replaceState(null, "", past.length || shared ? address() : location.pathname) } catch {}
}

function address() {
  const spot = Object.fromEntries(new URLSearchParams(board.spot))
  return "#" + new URLSearchParams({ week: board.first, minutes: board.minutes, ...spot, team: writeTeam({ ...board.team, people: board.team.people.map(person => ({ ...person, files: [] })) }) })
}

function act(gesture) {
  ask(gesture)
  draw()
  settle()
}

function change(edit) {
  const before = structuredClone(board)
  try {
    edit()
    ask()
  } catch (error) {
    board = before
    ask()
    draw()
    notify(error.message)
    return false
  }
  past.push(before)
  draw()
  settle()
  return true
}

async function withZone(zone, edit) {
  try {
    await needZones([zone])
  } catch (error) {
    notify(error.message)
    draw()
    return
  }
  change(edit)
}

function turn(weeks) {
  board.first = addDays(board.first, 7 * weeks)
  board.spot = ""
  act()
}

let hush
function notify(text) {
  const box = id("notice")
  box.textContent = text
  box.hidden = false
  clearTimeout(hush)
  hush = setTimeout(() => { box.hidden = true }, 5000)
}

const snap = minutes => Math.round(minutes / STEP) * STEP
const clamp = (n, low, high) => Math.min(high, Math.max(low, n))

function under(event) {
  const { left, width } = drag.track.getBoundingClientRect()
  const { start, end } = reply.screen.domain
  const at = start + clamp((event.clientX - left) / width, 0, 1) * (end - start)
  return (at + reply.offsets[drag.index]) / 60
}

function joined(items) {
  const whole = []
  for (const item of items.toSorted((a, b) => WEEK.indexOf(a.day) - WEEK.indexOf(b.day) || a.from - b.from)) {
    const last = whole.at(-1)
    if (last?.day === item.day && last.to >= item.from) last.to = Math.max(last.to, item.to)
    else whole.push({ ...item })
  }
  return whole
}

lanes.addEventListener("pointerdown", event => {
  const track = event.target.closest(".track")
  if (!track || event.button || drag || !reply) return
  const index = [...lanes.children].indexOf(track.parentElement)
  const handle = event.target.closest(".edge"), block = event.target.closest(".block")
  drag = { track, index, x: event.clientX, pointer: event.pointerId, before: structuredClone(board), moved: false }
  drag.start = under(event)
  const person = board.team.people[index]
  if (handle) Object.assign(drag, { side: handle.classList.contains("from") ? "from" : "to", held: { ...person } })
  else if (block) Object.assign(drag, { item: Number(block.dataset.item), held: { ...person.busy[block.dataset.item] } })
  else drag.fresh = visits(index, person).some(({ start, end }) => {
    const at = drag.start * 60 - reply.offsets[index]
    return at >= start && at < end
  })
  track.setPointerCapture(event.pointerId)
})

lanes.addEventListener("pointermove", event => {
  if (!drag || event.pointerId !== drag.pointer) return
  if (!drag.moved && Math.abs(event.clientX - drag.x) < 4) return
  const person = board.team.people[drag.index]
  const now = under(event)
  const by = snap(now - drag.start)
  if (!drag.moved) {
    drag.moved = true
    lanes.classList.add("dragging")
    if (drag.fresh) {
      const day = Math.floor(drag.start / DAY)
      drag.day = day
      person.busy.push({ day: WEEK[(day + 3) % 7], from: 0, to: 0 })
    }
  }
  if (drag.side) {
    const { from, to } = drag.held
    const length = (to - from + DAY) % DAY || DAY
    if (drag.side === "from") person.from = (snap(from) + clamp(by, length - DAY + STEP, length - 30) + DAY) % DAY
    else person.to = (snap(to) + clamp(by, 30 - length, DAY - length - STEP) + DAY) % DAY || DAY
  } else if (drag.held) {
    const { from, to } = drag.held
    const move = clamp(by, -from, DAY - to)
    Object.assign(person.busy[drag.item], { from: from + move, to: to + move })
  } else if (drag.fresh) {
    const from = drag.start - drag.day * DAY, to = now - drag.day * DAY
    const low = clamp(Math.floor(Math.min(from, to) / STEP) * STEP, 0, DAY - STEP)
    Object.assign(person.busy.at(-1), { from: low, to: clamp(Math.ceil(Math.max(from, to) / STEP) * STEP, low + STEP, DAY) })
  } else return
  ask()
  draw()
})

function drop(event) {
  if (!drag || event.pointerId !== drag.pointer) return
  const { index, moved, before, start, side, held, fresh } = drag
  const person = board.team.people[index]
  lanes.classList.remove("dragging")
  if (event.type === "pointercancel") {
    board = before
    drag = undefined
    ask()
    draw()
    return
  }
  const { item } = drag
  drag = undefined
  if (moved && (side || held || fresh)) {
    person.busy = joined(person.busy)
    past.push(before)
    act()
  } else if (!moved && item !== undefined) removeBlock(index, item)
  else if (!moved && side) lanes.children[index].querySelector("." + side).focus()
  else if (!moved) act("near=" + Math.round(start * 60 - reply.offsets[index]))
}
lanes.addEventListener("pointerup", drop)
lanes.addEventListener("pointercancel", drop)

function removeBlock(index, item) {
  const person = board.team.people[index]
  const { day, from, to } = person.busy[item]
  change(() => person.busy.splice(item, 1))
  notify(`${person.name} is free again on ${DAY_NAMES[WEEK.indexOf(day)]}s from ${toClock(from)} to ${toClock(to)}`)
}

lanes.addEventListener("click", event => {
  const block = event.target.closest(".block")
  if (!block || event.detail) return
  removeBlock([...lanes.children].indexOf(block.closest("li")), Number(block.dataset.item))
})

lanes.addEventListener("keydown", event => {
  const handle = event.target.closest(".edge")
  const by = { ArrowLeft: -STEP, ArrowDown: -STEP, ArrowRight: STEP, ArrowUp: STEP }[event.key]
  if (!handle || !by) return
  event.preventDefault()
  const index = [...lanes.children].indexOf(handle.closest("li"))
  const side = handle.classList.contains("from") ? "from" : "to"
  const person = board.team.people[index]
  const next = (person[side] + by + DAY) % DAY || (side === "to" ? DAY : 0)
  if ((side === "from" ? person.to - next : next - person.from + DAY) % DAY < 30) return
  change(() => { person[side] = next })
  lanes.children[index].querySelector("." + side).focus({ preventScroll: true })
})

for (const type of ["dragover", "dragleave", "drop"]) {
  lanes.addEventListener(type, event => {
    const row = event.target.closest("li")
    for (const other of lanes.children) other.classList.toggle("target", type === "dragover" && other === row)
    if (!row || type === "dragleave") return
    event.preventDefault()
    if (type === "drop") addFiles([...lanes.children].indexOf(row), event.dataTransfer.files)
  })
}

async function addFiles(index, files) {
  const person = board.team.people[index]
  const added = await Promise.all([...files].map(readCalendar))
  if (!change(() => person.files.push(...added))) return
  notify(`${names(added.map(file => file.name))} now ${added.length === 1 ? "counts" : "count"} as busy time for ${person.name}`)
  if (edited === index) fillEditor()
}

function listItem(text, label, remove) {
  const item = make("li", "", text)
  const button = make("button", "", "Remove")
  button.setAttribute("aria-label", "Remove " + label)
  button.addEventListener("click", () => {
    change(remove)
    fillEditor()
  })
  item.append(button)
  return item
}

function fillEditor() {
  const person = board.team.people[edited]
  id("name").value = person.name
  id("city").value = person.zone
  if (id("city").value !== person.zone) {
    id("city").prepend(new Option(cityOf(person.zone), person.zone))
    id("city").value = person.zone
  }
  id("from").value = toClock(person.from % DAY)
  id("to").value = toClock(person.to % DAY)
  id("optional").checked = person.role === "optional"
  for (const box of id("workdays").querySelectorAll("input")) box.checked = person.days.includes(box.value)
  id("busy").replaceChildren(...person.busy.map((item, i) => {
    const text = `${DAY_NAMES[WEEK.indexOf(item.day)]}s, ${toClock(item.from)} to ${toClock(item.to)}`
    return listItem(text, text, () => person.busy.splice(i, 1))
  }), ...person.files.map((file, i) => listItem(file.name, file.name, () => person.files.splice(i, 1))))
  id("remove").disabled = board.team.people.length === 1
}

let cities
async function fillCities() {
  cities ??= readCities()
  try {
    const chosen = board.team.people[edited]?.zone
    const options = (await cities).map(({ zone, country }) => ({ zone, text: `${cityOf(zone)}, ${country}` })).toSorted((a, b) => a.text.localeCompare(b.text))
    if (id("city").options.length < options.length) id("city").replaceChildren(...options.map(({ zone, text }) => new Option(text, zone)))
    if (edited !== undefined) id("city").value = chosen
  } catch (error) {
    cities = undefined
    notify(error.message)
  }
}

lanes.addEventListener("click", event => {
  const who = event.target.closest(".who")
  if (!who) return
  edited = [...lanes.children].indexOf(who.parentElement)
  fillEditor()
  fillCities()
}, true)

const edits = {
  name: (person, value) => { person.name = value.replace(/\s+/g, " ").trim().slice(0, 60) || person.name },
  from: (person, value) => { if (value) person.from = toMinutes(value) },
  to: (person, value) => { if (value) person.to = toMinutes(value) || DAY }
}
for (const [name, edit] of Object.entries(edits)) {
  id(name).addEventListener("change", event => {
    const person = board.team.people[edited]
    change(() => {
      edit(person, event.target.value)
      if (person.from % DAY === person.to % DAY) throw new Error("The day has to end at another time than it starts")
    })
    fillEditor()
  })
}
id("city").addEventListener("change", event => {
  const person = board.team.people[edited]
  withZone(event.target.value, () => { person.zone = event.target.value })
})
id("optional").addEventListener("change", event => {
  const person = board.team.people[edited]
  const needed = board.team.people.some(other => other !== person && other.role === "required")
  if (needed) change(() => { person.role = event.target.checked ? "optional" : "required" })
  else notify("At least one person has to be there")
  fillEditor()
})
id("workdays").addEventListener("change", () => {
  const person = board.team.people[edited]
  const days = [...id("workdays").querySelectorAll("input:checked")].map(box => box.value)
  if (days.length) change(() => { person.days = days })
  fillEditor()
})
id("mark").addEventListener("click", () => {
  const person = board.team.people[edited]
  const [from, to] = [toMinutes(id("busy-from").value), toMinutes(id("busy-to").value) || DAY]
  if (!(to > from)) return notify("The end has to be later than the start")
  change(() => { person.busy = joined([...person.busy, { day: id("busy-day").value, from, to }]) })
  fillEditor()
})
id("calendar").addEventListener("change", async event => {
  await addFiles(edited, event.target.files)
  event.target.value = ""
})
id("remove").addEventListener("click", () => {
  const { people } = board.team
  const { name } = people[edited]
  id("editor").hidePopover()
  const rest = people.filter((_, i) => i !== edited)
  if (!rest.some(person => person.role === "required")) return notify("At least one person has to be there")
  if (change(() => { board.team.people = rest })) notify(name + " is off the board")
})

id("add").addEventListener("click", async () => {
  const { people } = board.team
  if (people.length >= 12) return notify("The board holds twelve people. The command line takes 32.")
  const zone = home === "UTC" ? board.team.zone : home
  await withZone(zone, () => { people.push(newPerson("Person " + (people.length + 1), zone)) })
  lanes.lastChild.querySelector(".who")?.click()
  id("name").select()
})
id("undo").addEventListener("click", () => {
  board = past.pop()
  act()
})
id("back").addEventListener("click", () => turn(-1))
id("on").addEventListener("click", () => turn(1))
id("length").addEventListener("change", event => change(() => { board.minutes = Number(event.target.value) }))
id("clock").addEventListener("change", event => withZone(event.target.value, () => { board.team.zone = event.target.value }))

function download(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }))
  const link = Object.assign(make("a"), { href: url, download: name })
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 30000)
}

id("save").addEventListener("click", () => {
  const { meeting } = reply.screen
  download(meeting.file, meeting.hold, "text/calendar;charset=utf-8")
  notify("Saved as a tentative event. Nobody has been invited.")
})
id("save-team").addEventListener("click", () => download("five.team", writeTeam(board.team), "text/plain;charset=utf-8"))

async function copy(text, done) {
  try {
    await navigator.clipboard.writeText(text)
    notify(done)
  } catch {
    notify("The browser does not allow copying here")
  }
}

id("copy").addEventListener("click", () => {
  const { screen } = reply
  const groups = new Map()
  board.team.people.forEach((person, i) => {
    const key = `${screen.people[i].hours} ${cityOf(person.zone)}`
    groups.set(key, [...groups.get(key) ?? [], person.name + (row(i) ? "" : " (not there)")])
  })
  copy([`${screen.date} ${screen.year}`, ...[...groups].map(([when, who]) => `${when}: ${who.join(", ")}`)].join("\n"), "Copied, with the local time of each person")
})
const row = i => !lanes.children[i].classList.contains("absent")

id("share").addEventListener("click", () => {
  const files = board.team.people.some(person => person.files.length)
  copy(new URL(address(), location.href).href, files ? "Link copied, without the calendar files" : "Link copied. It holds the names, hours and busy times.")
})

function open(fragment) {
  const asked = new URLSearchParams(fragment.slice(1))
  if (!asked.has("team")) return
  const team = readTeam(asked.get("team"))
  shared = true
  const day = asked.get("week")
  const minutes = Number(asked.get("minutes"))
  board = {
    team, first: /^\d{4}-\d\d-\d\d$/.test(day) && Date.parse(day) ? addDays(day, -((new Date(day).getUTCDay() + 6) % 7)) : board.first,
    minutes: [...id("length").options].some(option => Number(option.value) === minutes) ? minutes : 45,
    spot: ["date", "at"].filter(key => /^[\d-]+$/.test(asked.get(key) ?? "")).map(key => `&${key}=${asked.get(key)}`).join("")
  }
}

async function begin() {
  const engine = openEngine()
  const original = board
  try {
    open(location.hash)
    await needZones([board.team.zone, ...board.team.people.map(person => person.zone)])
    answer = await engine
    ask()
  } catch (error) {
    if (!location.hash) throw error
    const { message } = error
    board = original
    shared = false
    await needZones([board.team.zone, ...board.team.people.map(person => person.zone)])
    answer = await engine
    ask()
    setTimeout(() => notify(message))
  }
  lanes.replaceChildren()
  draw()
  id("board").classList.add("ready")
  for (const control of document.querySelectorAll("[data-wait]")) control.disabled = false
  id("undo").disabled = true
}

begin().catch(error => {
  id("when").textContent = "The board cannot start"
  id("how").textContent = error.message
})
