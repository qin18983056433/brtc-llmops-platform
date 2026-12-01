/** Streaming mono signed 16-bit little-endian PCM, including split samples. */
export class Pcm16Decoder {
  private pending: number | undefined

  decode(base64: string): Float32Array {
    const raw = atob(base64)
    const bytes = new Uint8Array(raw.length + (this.pending === undefined ? 0 : 1))
    let offset = 0
    if (this.pending !== undefined) bytes[offset++] = this.pending
    for (let i = 0; i < raw.length; i++) bytes[offset + i] = raw.charCodeAt(i)
    this.pending = bytes.length % 2 ? bytes[bytes.length - 1] : undefined
    const samples = new Float32Array(Math.floor(bytes.length / 2))
    const view = new DataView(bytes.buffer)
    for (let i = 0; i < samples.length; i++) samples[i] = view.getInt16(i * 2, true) / 32768
    return samples
  }
}
