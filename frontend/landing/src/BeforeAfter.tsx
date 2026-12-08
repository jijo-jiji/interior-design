import { useEffect, useRef, useState } from 'react'
import { ChevronsLeftRight } from 'lucide-react'
import { reducedMotion, useInView } from './useInView.ts'

/** A before/after slider: the photo on the left of the handle, the AI picture on
 * the right. Drag anywhere on it, or use the arrow keys (it is a range input
 * under the pictures). Seen for the first time, the handle sweeps once to show
 * that it moves. The two pictures must be lined up (tool/align_before_after.py). */
export function BeforeAfter({
  before,
  after,
  altBefore,
  altAfter,
  labelBefore,
  labelAfter,
  label,
  ratio,
}: {
  before: string
  after: string
  altBefore: string
  altAfter: string
  labelBefore: string
  labelAfter: string
  label: string
  ratio: string
}) {
  const [ref, seen] = useInView<HTMLDivElement>(0.5)
  const [pos, setPos] = useState(50)
  const touched = useRef(false)

  // The hint: 50 -> 22 -> 78 -> 50 over 2.4 s, once, unless the visitor is already dragging.
  useEffect(() => {
    if (!seen || reducedMotion()) return
    const keys = [50, 22, 78, 50]
    const each = 800
    let raf = 0
    let start = 0
    const ease = (x: number) => (x < 0.5 ? 2 * x * x : 1 - (-2 * x + 2) ** 2 / 2)
    const step = (now: number) => {
      if (touched.current) return
      start ||= now
      const t = (now - start) / each
      const i = Math.min(Math.floor(t), keys.length - 2)
      const f = Math.min(t - i, 1)
      setPos(keys[i] + (keys[i + 1] - keys[i]) * ease(f))
      if (t < keys.length - 1) raf = requestAnimationFrame(step)
    }
    const delay = window.setTimeout(() => (raf = requestAnimationFrame(step)), 400)
    return () => {
      window.clearTimeout(delay)
      cancelAnimationFrame(raf)
    }
  }, [seen])

  return (
    <div
      ref={ref}
      className="relative select-none overflow-hidden rounded-xl outline-offset-4 has-[input:focus-visible]:outline-2 has-[input:focus-visible]:outline-ink"
      style={{ aspectRatio: ratio }}
    >
      {/* Each label sits on its own picture, so the handle trims it at the seam. */}
      <div className="absolute inset-0">
        <img src={after} alt={altAfter} loading="lazy" draggable={false} className="absolute inset-0 h-full w-full object-cover" />
        <span className="absolute right-3 top-3 rounded-md bg-ink/85 px-2 py-0.5 text-xs font-bold text-paper shadow-sm" aria-hidden>
          {labelAfter}
        </span>
      </div>
      <div className="absolute inset-0" style={{ clipPath: `inset(0 ${100 - pos}% 0 0)` }}>
        <img src={before} alt={altBefore} loading="lazy" draggable={false} className="absolute inset-0 h-full w-full object-cover" />
        <span className="absolute left-3 top-3 rounded-md bg-white/90 px-2 py-0.5 text-xs font-bold text-ink shadow-sm" aria-hidden>
          {labelBefore}
        </span>
      </div>
      {/* the handle */}
      <div className="pointer-events-none absolute inset-y-0 w-[3px] -translate-x-1/2 bg-white shadow-[0_0_0_1px_rgba(44,39,36,.15)]" style={{ left: `${pos}%` }} aria-hidden>
        <span className="absolute left-1/2 top-1/2 grid h-10 w-10 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full bg-white text-ink shadow-lg">
          <ChevronsLeftRight className="h-5 w-5" />
        </span>
      </div>
      <input
        type="range"
        min={0}
        max={100}
        step={0.5}
        value={pos}
        aria-label={label}
        aria-valuetext={`${Math.round(pos)}%`}
        onChange={(e) => {
          touched.current = true
          setPos(Number(e.target.value))
        }}
        className="absolute inset-0 z-10 m-0 h-full w-full cursor-ew-resize appearance-none bg-transparent opacity-0"
        style={{ touchAction: 'pan-y' }}
      />
    </div>
  )
}
