import { useInView } from './useInView.ts'

// Static Trace's logo (assets/brand/): a cabinet in 3D with its front traced and
// its corners marked. Drawn in a 64 x 64 box.
const OUTLINE = 'M32 8 L54 20 V44 L32 56 L10 44 V20 Z'
const INNER = 'M10 20 L32 32 L54 20 M32 32 V56'
const FRONT = 'M32 32 L54 20 V44 L32 56 Z'
const CORNERS: [number, number][] = [
  [32, 32],
  [54, 20],
  [54, 44],
  [32, 56],
]
const PAPER = '#FAF7F2'

/** The app icon: the mark on the teal tile, as in every top bar of the platform. */
export function LogoTile({ size = 32 }: { size?: number }) {
  return (
    <span
      className="grid shrink-0 place-items-center bg-teal"
      style={{ width: size, height: size, borderRadius: size * 0.28 }}
      role="img"
      aria-label="Static Trace"
    >
      <svg viewBox="0 0 64 64" width={size * 0.67} height={size * 0.67} aria-hidden>
        <path d={FRONT} fill={PAPER} fillOpacity={0.22} />
        <path d={`${OUTLINE} ${INNER}`} fill="none" stroke={PAPER} strokeWidth={4.2} strokeLinejoin="round" strokeLinecap="round" />
        {CORNERS.map(([cx, cy]) => (
          <circle key={`${cx}-${cy}`} cx={cx} cy={cy} r={5} fill={PAPER} />
        ))}
      </svg>
    </span>
  )
}

/** The mark building itself once, when it scrolls into view: the box edge by
 * edge, then its front fills in and the corners are marked. For dark grounds. */
export function LogoBuild({ className = '' }: { className?: string }) {
  const [ref, on] = useInView<SVGSVGElement>(0.5)
  return (
    <svg ref={ref} viewBox="0 0 64 64" className={`logo-build ${className}`} data-on={on || undefined} aria-hidden>
      <path className="lb-front" d={FRONT} fill={PAPER} fillOpacity={0.22} />
      <path className="lb-edge" pathLength={1} d={OUTLINE} fill="none" stroke={PAPER} strokeWidth={2.6} strokeLinejoin="round" />
      <path className="lb-edge lb-inner" pathLength={1} d={INNER} fill="none" stroke={PAPER} strokeWidth={2.6} strokeLinejoin="round" strokeLinecap="round" />
      {CORNERS.map(([cx, cy], i) => (
        <circle
          key={`${cx}-${cy}`}
          className="lb-dot"
          cx={cx}
          cy={cy}
          r={3.6}
          fill="#8CC0BA"
          stroke={PAPER}
          strokeWidth={1.6}
          style={{ transitionDelay: `${1.25 + i * 0.12}s` }}
        />
      ))}
    </svg>
  )
}
