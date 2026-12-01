import { get, post } from '@/utils/request'
import type { BaseResponse } from '@/models/base'

export interface McpTool {
  name: string
  description: string
  inputSchema: Record<string, any>
}
export interface McpServer {
  id: string
  name: string
  description: string
  url: string
  has_url_query: boolean
  transport: 'streamable_http' | 'sse'
  timeout: number
  enabled: boolean
  needs_reconfigure: boolean
  header_names: string[]
  tool_count: number
  tools: McpTool[]
  updated_at: number
}
export interface McpConfig {
  id?: string
  name: string
  description: string
  url: string
  transport: 'streamable_http' | 'sse'
  timeout: number
  enabled: boolean
  headers: Record<string, string> | null
}
export const listMcpServers = () => get<BaseResponse<McpServer[]>>('/mcp-servers')
export const testMcpServer = (body: McpConfig) => post<BaseResponse<{ tool_count: number; tools: McpTool[] }>>('/mcp-servers/test', { body })
export const saveMcpServer = (body: McpConfig) => post<BaseResponse<McpServer>>(body.id ? `/mcp-servers/${body.id}` : '/mcp-servers', { body })
export const syncMcpServer = (id: string) => post<BaseResponse<McpServer>>(`/mcp-servers/${id}/sync`)
export const toggleMcpServer = (id: string, enabled: boolean) => post<BaseResponse<McpServer>>(`/mcp-servers/${id}/toggle`, { body: { enabled } })
export const deleteMcpServer = (id: string) => post<BaseResponse<null>>(`/mcp-servers/${id}/delete`)
