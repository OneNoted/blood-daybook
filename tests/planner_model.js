const assert = require("node:assert/strict")
const fs = require("node:fs")
const vm = require("node:vm")
const { execFileSync } = require("node:child_process")

const context = { URLSearchParams }
vm.runInNewContext(fs.readFileSync("web/model.js", "utf8"), context)
function model(args) {
  const data = execFileSync("transfusion", ["run", "--", "planner", ...args, "--json"], { encoding: "utf8" })
  return context.plannerModel(JSON.parse(data))
}

function compareAll(m) {
  let total = 0
  for (const pack of m.data.slots) {
    assert(m.setDuration(pack.duration))
    for (const choice of pack.choices) {
      assert(m.choose(choice.span.start))
      const results = m.data.rows.map(row => m.detail(row, choice))
      const attended = results.filter((r, i) => r.available && m.data.rows[i].member.role !== "resource")
      assert.equal(attended.length, choice.people)
      assert.equal(Math.max(...attended.map(r => r.outside)), choice.worst)
      assert.equal(attended.reduce((sum, row) => sum + row.outside, 0), choice.total)
      assert.equal(m.selected().span.start, choice.span.start)
      assert(m.domain().start <= choice.span.start && choice.span.start < m.domain().end)
      const home = m.hash()
      m.setDay(0)
      m.reset(home)
      assert.equal(m.hash(), home)
      total++
    }
  }
  return total
}

const m = model(["2026-03-02", "2026-03-30", "examples/workshop.team"])
assert.equal(m.time(m.selected().span.start), "15:00")
const original = m.state.at
let checks = 0
for (const clock of m.data.clocks) {
  assert(m.setZone(clock.name))
  assert.equal(m.state.at, original)
  checks += compareAll(m)
  assert(m.setDuration(2700))
  assert(m.choose(original))
  assert(m.setQuorum(4))
  assert(m.ranked().every(c => c.people === 4))
  assert(m.setQuorum(2))
}
m.reset("#zone=Unknown&people=no&minutes=11&at=3&date=2026-03-08")
assert.equal(m.state.zone, m.data.zone)
assert.equal(m.selected(), null)
assert.equal(m.starts().length, 0)
assert(m.jumpBest())
assert.equal(m.currentDay().date, "2026-03-02")
m.moveWeek(1)
assert.equal(m.currentDay().date, "2026-03-09")
assert(m.week()[0].index === 7)
m.setDay(200)
assert.equal(m.currentDay().date, "2026-03-29")
assert.equal(m.currentDay().end - m.currentDay().start, 23 * 3600)
assert.equal(m.setDuration(0), false)
assert.equal(m.setQuorum(5), false)
assert.equal(m.setZone("Etc/Unknown"), false)
console.log("Planner model:", checks, "clock and slot combinations, 4 durations, 4 clocks")

const night = model(["2026-11-01", "2026-11-02", "examples/overnight.team", "--step", "30", "--durations", "30,60"])
const repeat = night.starts().filter(c => night.time(c.span.start) === "01:00")
assert.equal(repeat.length, 2)
assert.equal(repeat[1].span.start - repeat[0].span.start, 3600)
assert.equal(night.localRange(repeat[0].span)[0], "01:00 −04:00")
assert.equal(night.localRange(repeat[1].span)[0], "01:00 −05:00")
assert.equal(night.ticks(night.domain()).filter(t => t.label === "01:00").length, 2)
assert(night.setDuration(3600))
const crossing = night.starts().find(c => night.time(c.span.start) === "01:30")
assert.deepEqual([...night.localRange(crossing.span)], ["01:30 −04:00", "01:30 −05:00"])
assert(night.choose(crossing.span.start))
assert(night.setZone("UTC"))
assert.equal(night.time(night.state.at), "05:30")
assert(night.setZone("America/New_York"))
assert.equal(night.state.at, crossing.span.start)
const spring = model(["2026-03-08", "2026-03-09", "examples/overnight.team", "--step", "30", "--durations", "30,60"])
assert(!spring.starts().some(c => spring.time(c.span.start).startsWith("02:")))
console.log("Overnight model:", compareAll(night), "fall starts and", compareAll(spring), "spring starts")
