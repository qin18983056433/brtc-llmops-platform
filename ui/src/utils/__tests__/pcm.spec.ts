// @vitest-environment node
import { expect, it } from 'vitest'
import { Pcm16Decoder } from '../pcm'

it('preserves signed little-endian samples across every byte boundary', () => {
  const bytes = new Uint8Array([0, 0, 255, 127, 0, 128, 0, 64])
  const base64 = (value: Uint8Array) => btoa(String.fromCharCode(...value))
  for (let split = 1; split < bytes.length; split++) {
    const decoder = new Pcm16Decoder()
    const samples = [...decoder.decode(base64(bytes.slice(0, split))), ...decoder.decode(base64(bytes.slice(split)))]
    expect(samples).toEqual([0, 32767 / 32768, -1, 0.5])
  }
})
