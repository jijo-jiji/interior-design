import { useEffect, useState } from 'react'

/** Who is logged in (the same login as the rest of Static Trace). Null on the office
 *  network, where the Studio has no login, or until the server answers. */
export type Me = {
  auth?: boolean
  owner?: boolean
  everywhere?: boolean
  name?: string
  email?: string
  company_name?: string
}

export function useMe(): Me | null {
  const [me, setMe] = useState<Me | null>(null)
  useEffect(() => {
    let cancelled = false
    fetch('/api/visualize/auth/me')
      .then((r) => (r.ok ? r.json() : null))
      .then((m: Me | null) => {
        if (!cancelled) setMe(m)
      })
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [])
  return me
}
