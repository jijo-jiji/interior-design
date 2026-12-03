import { describe, expect, it, vi } from 'vitest'
import { guardFetch, loginPage } from './loginGuard.ts'

function page(status: number) {
  const assign = vi.fn()
  const target = {
    fetch: vi.fn(async () => new Response('{}', { status })) as unknown as typeof fetch,
    location: { pathname: '/studio/', search: '?project=QT-1', assign },
  }
  guardFetch(target)
  return { target, assign }
}

describe('the login guard', () => {
  it('sends you to the login and back when the session has ended', async () => {
    const { target, assign } = page(401)
    const response = await target.fetch('/api/projects')
    expect(response.status).toBe(401)
    expect(assign).toHaveBeenCalledWith('/visualize/login.html?next=%2Fstudio%2F%3Fproject%3DQT-1')
  })

  it('leaves every other answer alone', async () => {
    for (const status of [200, 404, 409, 500]) {
      const { target, assign } = page(status)
      expect((await target.fetch('/api/projects')).status).toBe(status)
      expect(assign).not.toHaveBeenCalled()
    }
  })

  it("doesn't go to the login when it only asks who is logged in", async () => {
    const { target, assign } = page(401)
    expect((await target.fetch('/api/visualize/auth/me')).status).toBe(401)
    expect(assign).not.toHaveBeenCalled()
  })

  it('builds the way back from where you are', () => {
    expect(loginPage({ pathname: '/studio/', search: '' })).toBe('/visualize/login.html?next=%2Fstudio%2F')
  })
})
