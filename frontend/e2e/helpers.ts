import { expect, type APIRequestContext } from '@playwright/test'

let counter = 0

export async function createProject(
  request: APIRequestContext,
  name: string,
  objective = 'German basics for everyday conversation',
): Promise<{ id: number; name: string }> {
  counter += 1
  const uniqueName = `${name} ${Date.now().toString(36)}-${counter}`
  const response = await request.post('/api/projects', { data: { name: uniqueName, objective } })
  expect(response.ok(), await response.text()).toBeTruthy()
  const payload = await response.json()
  return payload.project
}

export function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}
