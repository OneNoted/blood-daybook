import { spawn } from "node:child_process"
import { mkdtempSync, readFileSync, rmSync } from "node:fs"
import { createServer } from "node:http"
import { homedir } from "node:os"
import { extname, join } from "node:path"

const site = process.argv[2] ?? "build/site"
const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".wasm": "application/wasm", ".svg": "image/svg+xml" }
const server = createServer((request, response) => {
  const path = new URL(request.url, "http://local").pathname.replace(/^\/blood-daybook/, "").replace(/\/$/, "/index.html")
  try {
    const body = readFileSync(join(site, path))
    response.writeHead(200, { "content-type": types[extname(path)] ?? "application/octet-stream" }).end(body)
  } catch {
    response.writeHead(404).end()
  }
})
await new Promise(done => server.listen(0, "127.0.0.1", done))
const home = `http://127.0.0.1:${server.address().port}/blood-daybook/`

const profile = mkdtempSync(join(homedir(), ".cache/daybook-"))
const browser = spawn(process.env.CHROMIUM ?? "chromium", ["--headless=new", "--disable-extensions", "--disable-background-networking", "--disable-gpu",
  "--no-first-run", "--user-data-dir=" + profile, "--remote-debugging-port=0", "about:blank"], { env: { ...process.env, TMPDIR: profile }, stdio: ["ignore", "ignore", "pipe"] })
const address = await new Promise((found, missing) => {
  let text = ""
  browser.stderr.on("data", part => {
    text += part
    const match = text.match(/ws:\S+/)
    if (match) found(match[0])
  })
  browser.on("exit", () => missing(new Error(text)))
})
const socket = new WebSocket(address)
await new Promise(open => { socket.onopen = open })
const waiting = new Map()
const events = []
let calls = 0
socket.onmessage = ({ data }) => {
  const { id, result, error, method, params } = JSON.parse(data)
  if (!id) return events.push({ method, params })
  const { done, failed } = waiting.get(id)
  waiting.delete(id)
  if (error) failed(new Error(error.message))
  else done(result)
}
const call = (method, params = {}, sessionId) => new Promise((done, failed) => {
  waiting.set(++calls, { done, failed })
  socket.send(JSON.stringify({ id: calls, method, params, sessionId }))
})
const pause = time => new Promise(done => setTimeout(done, time))

let checks = 0
function check(ok, what) {
  if (!ok) throw new Error(what)
  checks++
}

async function open(width, height, fragment = "", timezoneId = "Asia/Tokyo") {
  const { targetId } = await call("Target.createTarget", { url: "about:blank" })
  const { sessionId } = await call("Target.attachToTarget", { targetId, flatten: true })
  const tab = (method, params) => call(method, params, sessionId)
  const run = async expression => {
    const { result, exceptionDetails } = await tab("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true, userGesture: true })
    if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text)
    return result.value
  }
  for (const part of ["Runtime", "Log", "Network", "Page"]) await tab(part + ".enable")
  await tab("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: width < 600 })
  await tab("Emulation.setTimezoneOverride", { timezoneId })
  await tab("Page.navigate", { url: home + fragment })
  for (let i = 0; i < 200 && !await run(`!!document.querySelector("#board.ready")`); i++) await pause(50)
  const row = (person, part) => `document.querySelectorAll("#lanes li")[${person}].querySelector("${part}")`
  const box = target => run(`(() => { const { x, y, width, height } = ${target}.getBoundingClientRect(); return { x, y, width, height } })()`)
  const mouse = (type, x, y) => tab("Input.dispatchMouseEvent", { type, x, y, button: "left", buttons: type === "mouseReleased" ? 0 : 1, clickCount: 1 })
  const drag = async (x, y, by) => {
    await mouse("mousePressed", x, y)
    for (let i = 1; i <= 8 && by; i++) await mouse("mouseMoved", x + by * i / 8, y)
    await mouse("mouseReleased", x + by, y)
    await pause(60)
  }
  const click = async target => {
    await run(`${target}.scrollIntoView({ block: "center", behavior: "instant" })`)
    const { x, y, width, height } = await box(target)
    await drag(x + width / 2, y + height / 2, 0)
  }
  const press = async (key, code) => {
    for (const type of ["keyDown", "keyUp"]) await tab("Input.dispatchKeyEvent", { type, key, code: key, windowsVirtualKeyCode: code })
  }
  const text = name => run(`document.getElementById("${name}").textContent`)
  return { run, row, box, drag, click, press, text }
}

async function edit(width) {
  const example = readFileSync("examples/five.team", "utf8")
  const page = await open(width, 900, "#" + new URLSearchParams({ week: "2027-01-13", team: example }))
  const { run, row, box, drag, click, press, text } = page
  check(await run("document.documentElement.scrollWidth <= innerWidth"), "page wider than the window")
  check((await text("week")) === "11 Jan to 17 Jan 2027", "week of the link")
  check((await text("when")) === "Tuesday, 12 January at 15:30", "first time for all")
  check((await text("how")).endsWith("All five can make it. Your own clock will say 23:30."), "clock of the visitor")
  check((await text("team-file")) === example, "the board writes the file it has read")

  await run(`document.getElementById("lanes").scrollIntoView({ block: "center" })`)
  const track = await box(row(2, ".track"))
  const hour = track.width / 24
  const end = await box(row(2, ".edge.to"))
  await drag(end.x + 11, end.y + end.height / 2, 3 * hour)
  check((await run(row(2, ".edge.to") + ".textContent")) === "00:00", "pull the end of a day")
  await drag(track.x + 13 * hour, track.y + track.height / 2, 3.4 * hour)
  check((await text("team-file")).includes("busy TU 16:00-17:00,17:30-21:00"), "draw a busy time")
  check((await text("when")).endsWith("at 16:30") || (await text("when")).startsWith("No time"), "the ribbon gives way")
  await click(row(2, ".blocks").replace(/$/, ".lastChild"))
  check(!(await text("team-file")).includes("17:30-21:00"), "remove a busy time")
  for (let i = 0; i < 3; i++) await click(`document.getElementById("undo")`)
  check((await text("team-file")) === example && await run("undo.disabled"), "undo everything")

  await click(`document.getElementById("day-Mon")`)
  check((await text("how")) === "Everyone but Emil can make 14:30 in Stockholm.", "nearest miss")
  await click(`document.querySelectorAll(".choice")[1]`)
  check((await text("how")).includes("Everyone but Emil can make it."), "meet without one")
  await run(row(0, ".edge.from") + ".focus()")
  await press("ArrowLeft", 37)
  check((await text("team-file")).includes("TH,FR 07:45-17:00"), "arrow keys move the start")

  await click(row(4, ".who"))
  await pause(300)
  check(await run("city.value === 'America/New_York' && city.options.length > 300"), "cities")
  await run(`city.value = "Pacific/Auckland"; city.dispatchEvent(new Event("change", { bubbles: true }))`)
  await pause(300)
  check((await run(row(4, ".city") + ".textContent")) === "Auckland", "another city")
  await press("Escape", 27)

  const files = `(name, body) => { const files = new DataTransfer(); files.items.add(new File([body], name)); ${row(1, ".track")}.dispatchEvent(new DragEvent("drop", { bubbles: true, cancelable: true, dataTransfer: files })) }`
  await run(`(${files})("proofs.ics", ${JSON.stringify(readFileSync("examples/proofs.ics", "utf8"))})`)
  await pause(200)
  check((await text("team-file")).includes("calendar proofs.ics"), "drop a calendar")
  for (const name of ["google.ics", "apple.ics", "microsoft.ics"]) {
    await run(`(${files})("${name}", ${JSON.stringify(readFileSync("tests/exports/" + name, "utf8"))})`)
    await pause(200)
    check((await text("notice")) === `${name} now counts as busy time for Emil`, "read " + name)
  }
  await run(`(${files})("broken.ics", "BEGIN:VCALENDAR\\nnonsense")`)
  await pause(200)
  check((await text("notice")) === "broken.ics:2: expected NAME:VALUE, found 'nonsense'", "refuse a broken calendar")

  const again = await open(width, 900, new URL(await run("location.href")).hash)
  check((await again.text("team-file")) === (await text("team-file")).replace(/calendar .*\n/g, ""), "the link keeps the board")
}

async function refuse() {
  const team = lines => "#" + new URLSearchParams({ team: lines.join("\n") })
  const wrong = "This link does not hold a team that Daybook can read"
  for (const [lines, message] of [
    [["nonsense"], wrong],
    [["team UTC A", "hours MO 09:00-10:00"], wrong],
    [["team ../../secret A", "member a required UTC A", "hours MO 09:00-10:00"], wrong],
    [["team UTC A", "member a required Mars/Base A", "hours MO 09:00-10:00"], "The clocks of Mars/Base could not be loaded"],
    [["team UTC A", "member a required UTC A", "hours MO 09:00-09:00"], "team:4: the shift '09:00-09:00' has no length, write 00:00-24:00 for a whole day"]
  ]) {
    const { text } = await open(1280, 900, team(lines))
    check((await text("notice")) === message, `refuse ${lines[1] ?? lines[0]}: ${await text("notice")}`)
    check((await text("how")).includes("All five can make it."), "show the example instead")
  }
  const markup = await open(1280, 900, team(["team UTC <img src=x onerror=window.hurt=1>", "member a required UTC <img src=x onerror=window.hurt=1>", "hours MO 09:00-10:00"]))
  check((await markup.run("window.hurt")) === undefined && (await markup.run(markup.row(0, "b") + ".textContent")).startsWith("<img"), "names are text")
}

async function visit(timezoneId, city) {
  const { run, row, click } = await open(1280, 900, "", timezoneId)
  check((await run("[...clock.options].map(option => option.text).join()")).includes(city + " (yours)"), `${timezoneId} is ${city}`)
  await click(`document.getElementById("add")`)
  await pause(200)
  check((await run(row(5, ".city") + ".textContent")) === city, "a new person lives where the visitor does")
}

try {
  for (const width of [1280, 768, 390]) {
    try {
      await edit(width)
    } catch (error) {
      throw new Error(`${error.message} at ${width} pixels`)
    }
  }
  await visit("Asia/Calcutta", "Kolkata")
  await visit("Europe/Kiev", "Kyiv")
  const logged = events.filter(({ method }) => method === "Runtime.exceptionThrown" || method === "Log.entryAdded")
  check(!logged.length, "clean console: " + JSON.stringify(logged))
  await refuse()
  const asked = events.filter(({ method }) => method === "Network.requestWillBeSent").map(({ params }) => params.request.url)
  check(asked.every(url => url.startsWith(home) || url.startsWith("data:")), "requests to other hosts")
  console.log(`${checks} checks`)
} catch (error) {
  console.error("failed: " + error.message)
  process.exitCode = 1
} finally {
  await call("Browser.close").catch(() => {})
  server.close()
  await pause(300)
  rmSync(profile, { recursive: true, force: true })
}
