import { loadScreen } from "./screen.js"

const near = path => new URL(path, import.meta.url)

async function read(path) {
  const response = await fetch(near(path))
  if (!response.ok) throw new Error(`${path} could not be loaded`)
  return response.arrayBuffer()
}

function toBase64(buffer) {
  const bytes = new Uint8Array(buffer)
  let text = ""
  for (let i = 0; i < bytes.length; i += 32768) text += String.fromCharCode(...bytes.subarray(i, i + 32768))
  return btoa(text)
}

const zones = new Map()

export async function needZones(names) {
  await Promise.all(names.filter(name => name !== "UTC" && !zones.has(name)).map(async name => {
    const file = await read("zones/" + name).catch(() => { throw new Error(`The clocks of ${name} could not be loaded`) })
    zones.set(name, { path: "/usr/share/zoneinfo/" + name, base64: toBase64(file) })
  }))
}

export async function readCalendar(file) {
  const data = await file.arrayBuffer()
  const named = new TextDecoder().decode(data).matchAll(/TZID[=:]"?([A-Za-z]+\/[A-Za-z_+\-/0-9]+)/g)
  await Promise.allSettled([...new Set([...named].map(match => match[1]))].map(zone => needZones([zone])))
  return { name: file.name.replace(/[\p{Cc}/\\]/gu, "-"), base64: toBase64(data) }
}

export async function openEngine() {
  const answer = await loadScreen(await read("board.wasm"), "daybook_board")
  return request => {
    try {
      return answer({ ...request, files: [...zones.values(), ...request.files] })
    } catch (error) {
      throw new Error(error.message.replace(/^\/board\/(\d+\/)?/, ""))
    }
  }
}

export async function readCities() {
  const country = new Intl.DisplayNames("en", { type: "region" })
  const lines = new TextDecoder().decode(await read("zones/cities.txt")).trim().split("\n").map(line => line.split("\t"))
  return lines.map(([code, zone]) => ({ zone, country: country.of(code) }))
}
