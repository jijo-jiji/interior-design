import { useEffect, useRef, useState, type RefObject } from 'react'

export const reducedMotion = () =>
  typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches

/** True once the element has scrolled into view (and stays true): the page's
 * animations play once each, when they are seen. With reduced motion, or with
 * no IntersectionObserver, it is true from the start, so everything shows as
 * finished. With `live`, it follows the element in and out of view instead
 * (for something that repeats only while it is seen). */
export function useInView<E extends Element>(threshold = 0.35, live = false): [RefObject<E | null>, boolean] {
  const ref = useRef<E>(null)
  const [seen, setSeen] = useState(
    () => !live && (typeof window === 'undefined' || !('IntersectionObserver' in window) || reducedMotion()),
  )
  useEffect(() => {
    if ((seen && !live) || !ref.current || !('IntersectionObserver' in window)) return
    const io = new IntersectionObserver(
      (entries) => {
        const on = entries.some((e) => e.isIntersecting)
        if (live) setSeen(on)
        else if (on) {
          setSeen(true)
          io.disconnect()
        }
      },
      { threshold },
    )
    io.observe(ref.current)
    return () => io.disconnect()
  }, [seen, threshold, live])
  return [ref, seen]
}
