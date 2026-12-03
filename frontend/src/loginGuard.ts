/**
 * When the office server's login covers everything (STATIC_TRACE_LOGIN=everything),
 * a session can end while the Studio is open: the server then answers 401, and the
 * Studio goes to the login page, which brings you back here afterwards. On the
 * office network nothing answers 401, so nothing changes there.
 */

/** The login page, coming back to where the Studio was. */
type Where = { pathname: string; search: string }

export function loginPage(where: Where): string {
  return '/visualize/login.html?next=' + encodeURIComponent(where.pathname + where.search)
}

type Target = { fetch: typeof fetch; location: Where & { assign(url: string): void } }

/** "Who is logged in?" only asks: on the office network the answer is "nobody". */
const WHO_IS_IT = '/api/visualize/auth/me'

function addressOf(input: Parameters<typeof fetch>[0]): string {
  if (typeof input === 'string') return input
  if (input instanceof URL) return input.pathname
  return input.url
}

/** Wraps [target]'s fetch: a 401 answer sends the page to the login. */
export function guardFetch(target: Target): void {
  const real = target.fetch.bind(target)
  target.fetch = async (...args: Parameters<typeof fetch>) => {
    const response = await real(...args)
    if (response.status === 401 && !addressOf(args[0]).includes(WHO_IS_IT)) {
      target.location.assign(loginPage(target.location))
    }
    return response
  }
}
