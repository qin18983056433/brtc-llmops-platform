// @vitest-environment node
import { describe, expect, it } from 'vitest'
import { readEventStream } from '../sse'

function response(chunks: Uint8Array[]) {
  return new Response(new ReadableStream({
    start(controller) {
      chunks.forEach((chunk) => controller.enqueue(chunk))
      controller.close()
    },
  }))
}

describe('SSE framing', () => {
  it('decodes every possible byte boundary without duplicating Chinese messages', async () => {
    const bytes = new TextEncoder().encode('event: agent_message\r\ndata: {"answer":"你好🌍"}\r\n\r\nevent: agent_end\ndata:{"done":true}\n\n')
    for (let split = 1; split < bytes.length; split++) {
      const events: any[] = []
      await readEventStream(response([bytes.slice(0, split), bytes.slice(split)]), (event) => events.push(event))
      expect(events).toEqual([
        { event: 'agent_message', data: { answer: '你好🌍' } },
        { event: 'agent_end', data: { done: true } },
      ])
    }
  })
  it('supports one-byte chunks, comments, multiline JSON and end-of-stream flush', async () => {
    const bytes = new TextEncoder().encode(': ping\n\ndata: {\ndata: "answer":"测试"\ndata: }')
    const events: any[] = []
    await readEventStream(response(Array.from(bytes, (byte) => new Uint8Array([byte]))), (event) => events.push(event))
    expect(events).toEqual([{ event: 'message', data: { answer: '测试' } }])
  })
  it('rejects malformed JSON instead of hanging', async () => {
    await expect(readEventStream(response([new TextEncoder().encode('data: invalid\n\n')]), () => {})).rejects.toThrow('JSON')
  })
  it('propagates network stream errors', async () => {
    const broken = new Response(new ReadableStream({ start(controller) { controller.error(new Error('connection lost')) } }))
    await expect(readEventStream(broken, () => {})).rejects.toThrow('connection lost')
  })
})
