async function unpack(base64) {
  const bytes = Uint8Array.from(atob(base64), letter => letter.charCodeAt(0))
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer()
}

async function loadScreen(module, name = "daybook_screen") {
  const { instance } = await WebAssembly.instantiate(module)
  const { memory, blood_alloc, blood_free, [name]: answer } = instance.exports
  const reserve = (size, use) => {
    const at = blood_alloc(size, 16) >>> 0
    if (at === 0) throw new RangeError("The planner is out of memory")
    try {
      return use(at)
    } finally {
      blood_free(at, size)
    }
  }
  return request => {
    const bytes = new TextEncoder().encode(JSON.stringify(request))
    return reserve(bytes.length, from => {
      new Uint8Array(memory.buffer, from, bytes.length).set(bytes)
      const attempt = room => reserve(room, to => {
        const size = answer(from, bytes.length, to, room) >>> 0
        if (size > room) return attempt(size)
        const reply = JSON.parse(new TextDecoder().decode(new Uint8Array(memory.buffer, to, size)))
        if (reply.error) throw new Error(reply.error)
        return reply
      })
      return attempt(65536)
    })
  }
}
