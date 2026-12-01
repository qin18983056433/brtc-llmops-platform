import { onBeforeUnmount, ref } from 'vue'
import { Pcm16Decoder } from '@/utils/pcm'
import { audioToText, messageToAudio } from '@/services/audio'
import { Message } from '@arco-design/web-vue'

export const useAudioToText = () => {
  // 1.定义自定义hooks所需数据
  const loading = ref(false)
  const text = ref('')

  // 2.定义语音转文本处理器
  const handleAudioToText = async (file: Blob) => {
    try {
      loading.value = true
      const resp = await audioToText(file)
      Message.success('语音转文本成功')
      text.value = resp.data.text
    } finally {
      loading.value = false
    }
  }

  return { loading, text, handleAudioToText }
}

export const useMessageToAudio = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)

  // 2.定义消息转音频处理器
  const handleMessageToAudio = async (
    message_id: string,
    onData: (event_response: Record<string, any>) => void,
    signal?: AbortSignal,
  ) => {
    try {
      loading.value = true
      await messageToAudio(message_id, onData, signal)
    } finally {
      loading.value = false
    }
  }

  return { loading, handleMessageToAudio }
}

export const useAudioPlayer = () => {
  const isAudioLoaded = ref(false)
  const isPlaying = ref(false)
  const { loading: textToAudioLoading, handleMessageToAudio } = useMessageToAudio()
  let context: AudioContext | undefined
  let controller: AbortController | undefined
  let audio: HTMLAudioElement | undefined
  let objectUrl: string | undefined
  let runId = 0
  let completed = false
  let playAt = 0
  let decoder = new Pcm16Decoder()
  let cached: Record<string, any>[] = []
  const sources = new Set<AudioBufferSourceNode>()

  const stopAudioStream = () => {
    runId++
    controller?.abort()
    controller = undefined
    sources.forEach((source) => { source.onended = null; source.stop() })
    sources.clear()
    if (context) void context.close().catch(() => undefined)
    context = undefined
    audio?.pause()
    audio = undefined
    if (objectUrl) URL.revokeObjectURL(objectUrl)
    objectUrl = undefined
    isPlaying.value = false
    if (!isAudioLoaded.value) cached = []
  }

  const appendPcm = (data: Record<string, any>) => {
    const samples = decoder.decode(data.audio)
    if (!samples.length || !context) return
    const buffer = context.createBuffer(1, samples.length, data.sample_rate || 24000)
    buffer.getChannelData(0).set(samples)
    const source = context.createBufferSource()
    source.buffer = buffer
    source.connect(context.destination)
    sources.add(source)
    source.onended = () => {
      sources.delete(source)
      if (completed && !sources.size) isPlaying.value = false
    }
    playAt = Math.max(playAt, context.currentTime + 0.02)
    source.start(playAt)
    playAt += buffer.duration
    isPlaying.value = true
  }

  const finish = async () => {
    if (!cached.length) throw new Error('服务端未返回音频数据')
    completed = true
    isAudioLoaded.value = true
    const mp3 = cached.filter((data) => data.format !== 'pcm16').map((data) => {
      const binary = atob(data.audio)
      return Uint8Array.from(binary, (character) => character.charCodeAt(0))
    })
    if (mp3.length) {
      objectUrl = URL.createObjectURL(new Blob(mp3, { type: 'audio/mpeg' }))
      audio = new Audio(objectUrl)
      audio.onended = () => { isPlaying.value = false }
      await audio.play()
      isPlaying.value = true
    } else if (!sources.size) {
      isPlaying.value = false
    }
  }

  const startAudioStream = async (messageId: string) => {
    stopAudioStream()
    const currentRun = runId
    completed = false
    playAt = 0
    decoder = new Pcm16Decoder()
    controller = new AbortController()
    const signal = controller.signal
    try {
      context = new AudioContext()
      await context.resume()
      if (currentRun !== runId) return
      if (isAudioLoaded.value) {
        cached.filter((data) => data.format === 'pcm16').forEach(appendPcm)
        await finish()
        return
      }
      await handleMessageToAudio(messageId, ({ event, data }) => {
        if (currentRun !== runId) return
        if (event === 'error') throw new Error(data.message || '语音生成失败')
        if (event === 'tts_message') {
          cached.push(data)
          if (data.format === 'pcm16') appendPcm(data)
        } else if (event === 'tts_end') {
          completed = true
        }
      }, signal)
      if (currentRun !== runId) return
      if (!completed) throw new Error('音频流提前结束，请重新尝试')
      await finish()
    } catch (error) {
      if (currentRun !== runId) return
      const cancelled = signal.aborted
      stopAudioStream()
      isAudioLoaded.value = false
      cached = []
      if (!cancelled) Message.error(error instanceof Error ? error.message : '音频播放失败')
    }
  }

  onBeforeUnmount(() => { stopAudioStream(); cached = [] })
  return { isAudioLoaded, isPlaying, textToAudioLoading, startAudioStream, stopAudioStream }
}
