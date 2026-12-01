<script setup lang="ts">
import { ref, watch } from 'vue'

const props = withDefaults(defineProps<{
  src?: string
  name: string
  kind?: 'app' | 'tool'
  background?: string
  size?: number
}>(), { kind: 'app', background: '#eff6ff', size: 44 })
const failed = ref(false)
watch(() => props.src, () => { failed.value = false })
</script>

<template>
  <div class="store-icon" :style="{ width: `${size}px`, height: `${size}px`, backgroundColor: background }">
    <img v-if="src && !failed" :src="src" :alt="name" @error="failed = true" />
    <icon-tool v-else-if="kind === 'tool'" :size="22" />
    <icon-apps v-else :size="22" />
  </div>
</template>

<style scoped>
.store-icon { display: flex; align-items: center; justify-content: center; flex-shrink: 0; border-radius: 12px; overflow: hidden; color: #2563eb; }
.store-icon img { display: block; width: 100%; height: 100%; object-fit: contain; }
</style>
