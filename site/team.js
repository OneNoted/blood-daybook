export const WEEK = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
export const DAY = 1440

export const toMinutes = text => {
  const [hour, minute] = text.split(":").map(Number)
  return 60 * hour + minute
}

export const toClock = minutes => [Math.floor(minutes / 60), minutes % 60].map(n => String(n).padStart(2, "0")).join(":")

export const cityOf = zone => zone.split("/").pop().replaceAll("_", " ")

export const newPerson = (name, zone) => ({ name, zone, role: "required", days: WEEK.slice(0, 5), from: 540, to: 1020, busy: [], files: [] })

const span = ({ from, to }) => `${toClock(from)}-${toClock(to)}`

const label = text => text.replace(/[\p{Cc}\s]+/gu, " ").trim().slice(0, 60)

export function readTeam(text) {
  const team = { name: "", zone: "UTC", people: [] }
  for (const line of text.split("\n")) {
    const [word, first = "", ...rest] = line.trim().split(/\s+/)
    const last = team.people.at(-1)
    const shifts = () => rest.join("").split(",").map(shift => shift.split("-").map(toMinutes)).map(([from, to]) => ({ from, to }))
    if (word === "team") Object.assign(team, { zone: first, name: label(rest.join(" ")) })
    if (word === "member") team.people.push({ ...newPerson(label(rest.slice(2).join(" ")), rest[1]), role: rest[0] })
    if (word === "hours" && last) Object.assign(last, { days: first.split(","), ...shifts()[0] })
    if (word === "busy" && last) for (const day of first.split(",")) last.busy.push(...shifts().map(shift => ({ day, ...shift })))
  }
  const sound = n => Number.isInteger(n) && n >= 0 && n <= DAY
  const named = zone => /^[\w+-]+(\/[\w+-]+)*$/.test(zone)
  const valid = team.name && named(team.zone) && team.people.length && team.people.every(person =>
    person.name && named(person.zone) && [person, ...person.busy].every(({ from, to }) => sound(from) && sound(to)) &&
    [...person.days, ...person.busy.map(({ day }) => day)].every(day => WEEK.includes(day)))
  if (!valid) throw new Error("This link does not hold a team that Daybook can read")
  return team
}

export function idsOf(people) {
  const ids = []
  for (const { name } of people) {
    const plain = name.normalize("NFD").toLowerCase().replace(/[^a-z0-9]/g, "").replace(/^[0-9]+/, "").slice(0, 40) || "person"
    let id = plain
    for (let n = 2; ids.includes(id); n++) id = plain + "-" + n
    ids.push(id)
  }
  return ids
}

export function writeTeam(team, pathOf = file => file.name) {
  const ids = idsOf(team.people)
  const blocks = team.people.map((person, i) => {
    const busy = WEEK.map(day => [day, person.busy.filter(item => item.day === day).toSorted((a, b) => a.from - b.from)])
    return [
      `member ${ids[i]} ${person.role} ${person.zone} ${person.name}`,
      `hours ${person.days.join(",")} ${span(person)}`,
      ...busy.filter(([, items]) => items.length).map(([day, items]) => `busy ${day} ${items.map(span).join(",")}`),
      ...person.files.map(file => `calendar ${pathOf(file)}`)
    ].join("\n")
  })
  return [`team ${team.zone} ${team.name}`, ...blocks].join("\n\n") + "\n"
}
