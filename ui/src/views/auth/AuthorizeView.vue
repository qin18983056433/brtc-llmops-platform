<script setup lang="ts">
import { onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthorize } from '@/hooks/use-oauth'
import { useCredentialStore } from '@/stores/credential'
import { Message } from '@arco-design/web-vue'

// 1.定义页面所需的数据
const route = useRoute()
const router = useRouter()
const credentialStore = useCredentialStore()
const { authorization, handleAuthorize } = useAuthorize()

onMounted(async () => {
  try {
    // 1.调用authorize接口进行登录
    const provider = String(route.params?.provider_name)
    const state = String(route.query?.state ?? '')
    const expected = sessionStorage.getItem(`oauth_state:${provider}`)
    sessionStorage.removeItem(`oauth_state:${provider}`)
    if (route.query.error || !state || state !== expected) {
      Message.error('登录授权已取消、过期或校验失败，请重新登录')
      await router.replace({ path: '/auth/login' })
      return
    }
    await handleAuthorize(provider, String(route.query?.code ?? ''), state)

    // 2.更新用户授权数据并跳转到首页
    credentialStore.update(authorization.value)
    await router.replace({ path: '/home' })
  } catch {
    // 3.出现错误则重定向到登录页面
    await router.replace({ path: '/auth/login' })
  }
})
</script>

<template>
  <div class="w-full min-h-screen flex items-center justify-center bg-white">
    <a-spin tip="第三方授权登录中..."></a-spin>
  </div>
</template>

<style scoped></style>
