export type StreamEvent = { event: string; data: Record<string, any> }

/** Decode complete SSE lines across arbitrary network/UTF-8 boundaries. */
export async function readEventStream(
  response: Response,
  onData: (event: StreamEvent) => void,
): Promise<void> {
  if (!response.ok) throw new Error(`请求失败（HTTP ${response.status}）`)
  if (!response.body) throw new Error('响应中没有可读取的数据流')
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let event = ''
  let data: string[] = []
  const dispatch = () => {
    if (data.length) {
      let parsed: Record<string, any>
      try {
        parsed = JSON.parse(data.join('\n'))
      } catch {
        throw new Error('服务端返回了无效的流式 JSON 数据')
      }
      onData({ event: event || 'message', data: parsed })
    }
    event = ''
    data = []
  }
  const line = (value: string) => {
    if (value === '') return dispatch()
    if (value.startsWith(':')) return
    const colon = value.indexOf(':')
    const name = colon < 0 ? value : value.slice(0, colon)
    let content = colon < 0 ? '' : value.slice(colon + 1)
    if (content.startsWith(' ')) content = content.slice(1)
    if (name === 'event') event = content
    if (name === 'data') data.push(content)
  }
  const drain = (final: boolean) => {
    while (true) {
      const index = buffer.search(/[\r\n]/)
      if (index < 0 || (!final && index === buffer.length - 1 && buffer[index] === '\r')) break
      const width = buffer[index] === '\r' && buffer[index + 1] === '\n' ? 2 : 1
      line(buffer.slice(0, index))
      buffer = buffer.slice(index + width)
    }
    if (final) {
      if (buffer) line(buffer)
      buffer = ''
      dispatch()
    }
  }
  try {
    while (true) {
      const { value, done } = await reader.read()
      buffer += done ? decoder.decode() : decoder.decode(value, { stream: true })
      drain(done)
      if (done) break
    }
  } catch (error) {
    await reader.cancel().catch(() => undefined)
    throw error
  } finally {
    reader.releaseLock()
  }
}
