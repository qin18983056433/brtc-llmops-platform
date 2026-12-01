// @vitest-environment node
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

const state = vi.hoisted(() => ({ credential: { access_token: 'first-token' }, clear: vi.fn() }))
const route = vi.hoisted(() => ({ replace: vi.fn(), push: vi.fn() }))
vi.mock('@arco-design/web-vue', () => ({ Message: { error: vi.fn() } }))
vi.mock('@/config', () => ({ apiPrefix: '/api', httpCode: { success: 'success', unauthorized: 'unauthorized', notFound: 'not_found', forbidden: 'forbidden' } }))
vi.mock('@/stores/credential', () => ({ useCredentialStore: () => state }))
vi.mock('@/router', () => ({ default: route }))
import { get, ssePost } from '../request'

beforeEach(() => { state.credential.access_token = 'first-token'; vi.clearAllMocks() })
afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers() })

it('does not reuse the Authorization header after logout', async () => {
  const fetch = vi.fn().mockImplementation(() => Promise.resolve(Response.json({ code: 'success', data: {} })))
  vi.stubGlobal('fetch', fetch)
  await get('/account')
  state.credential.access_token = ''
  await get('/account')
  expect(fetch.mock.calls[0][1].headers.get('Authorization')).toBe('Bearer first-token')
  expect(fetch.mock.calls[1][1].headers.has('Authorization')).toBe(false)
})

it('rejects authentication errors after navigating rather than remaining pending', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ code: 'unauthorized', message: 'expired' })))
  await expect(get('/account')).rejects.toThrow('expired')
  expect(state.clear).toHaveBeenCalledOnce()
  expect(route.replace).toHaveBeenCalledWith({ name: 'auth-login' })
})

it('surfaces JSON errors returned from a streaming endpoint', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ code: 'fail', message: 'model unavailable' })))
  await expect(ssePost('/chat', { body: { query: 'hello' } }, vi.fn())).rejects.toThrow('model unavailable')
})

it('does not silently accept JSON success in place of a stream', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ code: 'success', data: {} })))
  await expect(ssePost('/chat', { body: { query: 'hello' } }, vi.fn())).rejects.toThrow('事件流')
})

it('aborts timed out requests and clears the timer', async () => {
  vi.useFakeTimers()
  vi.stubGlobal('fetch', vi.fn((_url, options) => new Promise((_resolve, reject) => {
    options.signal.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')))
  })))
  const failure = expect(get('/slow')).rejects.toThrow('aborted')
  await vi.advanceTimersByTimeAsync(100000)
  await failure
  expect(vi.getTimerCount()).toBe(0)
})

it('reports non-JSON error pages clearly', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('<html>error</html>', { status: 502 })))
  await expect(get('/broken')).rejects.toThrow('HTTP 502')
})
