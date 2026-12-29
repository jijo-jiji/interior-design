import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { Briefcase, Check, Factory, Mail, MessageCircle, Monitor, Phone, Plus, Tablet } from 'lucide-react'
// The photo and the AI picture made from it, lined up (tool/align_before_after.py).
import before from './assets/kitchen-before-aligned.jpg'
import after from './assets/kitchen-after-aligned.jpg'
import demoVideo from './assets/demo.mp4'
import demoPoster from './assets/demo.webp'
import { COPY, saveLang, startLang, type Copy, type Lang } from './copy.ts'
import { CONTACT, LOGIN_URL, PHONE_URL, whatsappLink } from './contact.ts'
import { LogoBuild, LogoTile } from './Logo.tsx'
import { DesignScreens, SendStory } from './Screens.tsx'
import { BeforeAfter } from './BeforeAfter.tsx'
import { reducedMotion, useInView } from './useInView.ts'

type T = { t: Copy }

const wrap = 'mx-auto max-w-6xl px-5 sm:px-8'
// A section with its heading on the left and its content on the right, on a wide screen.
const split = 'grid gap-10 py-16 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)] lg:py-24'
const h2 = 'text-3xl font-extrabold leading-[1.12] tracking-[-0.02em] sm:text-[2.4rem]'
const btnPrimary =
  'inline-flex items-center justify-center gap-2 rounded-xl bg-teal px-5 py-3 text-[15px] font-bold text-white transition-colors hover:bg-teal-deep'
const btnSecondary =
  'inline-flex items-center justify-center gap-2 rounded-xl border border-line bg-white px-5 py-3 text-[15px] font-bold text-ink transition-colors hover:border-ink'

function WhatsApp({ message, className, children }: { message: string; className: string; children: ReactNode }) {
  return (
    <a href={whatsappLink(message)} target="_blank" rel="noopener noreferrer" className={className}>
      <MessageCircle className="h-[18px] w-[18px]" aria-hidden />
      {children}
    </a>
  )
}

export default function App() {
  const [lang, setLang] = useState<Lang>(startLang)
  const t = COPY[lang]

  useEffect(() => {
    document.documentElement.lang = lang
  }, [lang])

  // A link to a section (/#demo, where the emails lead): the browser looks for it
  // before React has drawn the page, so go there once it is drawn, and again when
  // the font has loaded and moved the text, unless the visitor has scrolled since.
  useEffect(() => {
    const target = document.getElementById(window.location.hash.slice(1))
    if (!target) return
    const go = () => target.scrollIntoView({ behavior: 'instant' })
    go()
    const y = window.scrollY
    let gone = false
    document.fonts?.ready.then(() => {
      if (!gone && Math.abs(window.scrollY - y) < 2) go()
    })
    return () => {
      gone = true
    }
  }, [])

  const changeLang = (next: Lang) => {
    setLang(next)
    saveLang(next) // the same key as the app, so the platform opens in this language too
  }

  return (
    <>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-ink focus:px-4 focus:py-2 focus:text-paper"
      >
        {t.skip}
      </a>
      <Header t={t} lang={lang} onLang={changeLang} />
      <main id="main">
        <Hero t={t} />
        <Demo t={t} />
        <Problem t={t} />
        <How t={t} />
        <Team t={t} />
        <Local t={t} />
        <Trial t={t} />
        <Faq t={t} />
        <Final t={t} />
      </main>
      <Footer t={t} />
      <FloatingDemo t={t} />
    </>
  )
}

/* ─── Phone: a WhatsApp button that stays in reach ────────────────────────── */

// The top bar has no room for "Book a demo" on a phone, so once the first
// screen has scrolled away a round WhatsApp button waits in the corner. It
// steps aside when the last section's own buttons come into view.
function FloatingDemo({ t }: T) {
  const [show, setShow] = useState(false)
  useEffect(() => {
    let frame = 0
    const check = () => {
      frame = 0
      const end = document.getElementById('final')?.getBoundingClientRect().top ?? Infinity
      setShow(window.scrollY > window.innerHeight * 0.8 && end > window.innerHeight)
    }
    const onScroll = () => {
      if (!frame) frame = window.requestAnimationFrame(check)
    }
    check()
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onScroll)
    return () => {
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onScroll)
      if (frame) window.cancelAnimationFrame(frame)
    }
  }, [])
  return (
    <a
      href={whatsappLink(t.wa.demo)}
      target="_blank"
      rel="noopener noreferrer"
      aria-label={t.final.demo}
      aria-hidden={!show || undefined}
      tabIndex={show ? undefined : -1}
      className={`fixed right-4 z-40 grid h-14 w-14 place-items-center rounded-full bg-teal text-white shadow-[0_10px_28px_-8px_rgba(44,39,36,.55)] transition-[opacity,transform] duration-300 hover:bg-teal-deep sm:hidden ${
        show ? 'translate-y-0 opacity-100' : 'pointer-events-none translate-y-4 opacity-0'
      }`}
      style={{ bottom: 'calc(env(safe-area-inset-bottom, 0px) + 1rem)' }}
    >
      <MessageCircle className="h-6 w-6" aria-hidden />
    </a>
  )
}

/* ─── Top bar ─────────────────────────────────────────────────────────────── */

function Header({ t, lang, onLang }: T & { lang: Lang; onLang: (l: Lang) => void }) {
  return (
    <header className="sticky top-0 z-30 border-b border-line/80 bg-paper/90 backdrop-blur-md">
      <div className={`${wrap} flex h-16 items-center gap-4`}>
        <a href="#top" className="flex items-center gap-2.5" aria-label="Static Trace">
          <LogoTile size={32} />
          <span className="hidden text-[17px] font-extrabold tracking-tight min-[400px]:inline">Static Trace</span>
        </a>
        <nav className="ml-6 hidden items-center gap-6 text-sm font-semibold text-muted lg:flex">
          <a href="#how" className="hover:text-ink">{t.nav.how}</a>
          <a href="#team" className="hover:text-ink">{t.nav.team}</a>
          <a href="#trial" className="hover:text-ink">{t.nav.trial}</a>
          <a href="#faq" className="hover:text-ink">{t.nav.faq}</a>
        </nav>
        <div className="ml-auto flex items-center gap-2 sm:gap-3">
          <LangSwitch lang={lang} onLang={onLang} label={t.nav.language} />
          <a href={LOGIN_URL} className="whitespace-nowrap rounded-lg px-3 py-2 text-sm font-bold hover:bg-sand">
            {t.nav.login}
          </a>
          <WhatsApp
            message={t.wa.demo}
            className="hidden items-center gap-2 whitespace-nowrap rounded-xl bg-teal px-4 py-2 text-sm font-bold text-white transition-colors hover:bg-teal-deep sm:inline-flex"
          >
            {t.nav.demo}
          </WhatsApp>
        </div>
      </div>
    </header>
  )
}

function LangSwitch({ lang, onLang, label }: { lang: Lang; onLang: (l: Lang) => void; label: string }) {
  const options: [Lang, string, string][] = [
    ['en', 'EN', 'English'],
    ['ms', 'BM', 'Bahasa Melayu'],
  ]
  return (
    <div role="group" aria-label={label} className="flex rounded-lg border border-line bg-white p-0.5 text-xs font-bold">
      {options.map(([code, short, full]) => (
        <button
          key={code}
          type="button"
          lang={code}
          aria-label={full}
          aria-pressed={lang === code}
          onClick={() => onLang(code)}
          className={`rounded-md px-2 py-1 transition-colors ${lang === code ? 'bg-ink text-paper' : 'text-muted hover:text-ink'}`}
        >
          {short}
        </button>
      ))}
    </div>
  )
}

/* ─── Hero: the wall traced and measured, then the AI picture ─────────────── */

function Hero({ t }: T) {
  return (
    <section id="top" className={`${wrap} grid items-center gap-10 pb-16 pt-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)] lg:gap-14 lg:pb-24 lg:pt-16`}>
      <div>
        <h1 className="max-w-[17ch] text-[2.3rem] font-extrabold leading-[1.06] tracking-[-0.03em] sm:text-5xl lg:text-[3.3rem]">
          {t.hero.title}
        </h1>
        <p className="mt-6 max-w-[52ch] text-lg leading-relaxed text-muted">{t.hero.body}</p>
        <div className="mt-8 flex flex-wrap gap-3">
          <WhatsApp message={t.wa.demo} className={btnPrimary}>
            {t.hero.demo}
          </WhatsApp>
          <a href="#how" className={btnSecondary}>
            {t.hero.how}
          </a>
        </div>
        <p className="mt-5 text-sm text-muted">{t.hero.note}</p>
      </div>
      <TracedKitchen t={t} />
    </section>
  )
}

// The back wall's corners in the photo (lined up with the AI picture, 1400 x 933),
// and where its width is drawn.
const PIC_W = 1400
const PIC_H = 933
const CORNERS: [number, number][] = [
  [297, 218],
  [939, 221],
  [939, 704],
  [297, 706],
]
const DIM_Y = 752
const WALL_MM = 3260
const pct = (v: number, of: number) => `${(v / of) * 100}%`

type Phase = 'trace' | 'measure' | 'measured'

function TracedKitchen({ t }: T) {
  const [phase, setPhase] = useState<Phase>(() => (reducedMotion() ? 'measured' : 'trace'))
  const [mm, setMm] = useState(() => (reducedMotion() ? WALL_MM : 0))
  const [showAfter, setShowAfter] = useState(false)
  const [wiping, setWiping] = useState(false)
  const touched = useRef(false)

  // Once, on arrival, one sequence: the wall is traced; then measured, its width
  // drawn while the number counts up; then the AI picture wipes in across it.
  // Each part waits for the one before to have been drawn (a page opened in the
  // background draws nothing until it is shown). With reduced motion it starts
  // measured and stays on the photo; the visitor's own tap stops it any time.
  useEffect(() => {
    if (phase !== 'measure') return
    let raf = 0
    let start = 0
    const dur = 1000
    const step = (now: number) => {
      start ||= now
      const f = Math.min((now - start) / dur, 1)
      setMm(Math.round((1 - (1 - f) ** 3) * WALL_MM))
      if (f < 1) raf = requestAnimationFrame(step)
      else setPhase('measured')
    }
    raf = requestAnimationFrame(step)
    return () => cancelAnimationFrame(raf)
  }, [phase])

  useEffect(() => {
    if (phase !== 'measured' || reducedMotion()) return
    const id = window.setTimeout(() => {
      if (!touched.current) show(true)
    }, 2200)
    return () => window.clearTimeout(id)
  }, [phase])

  const show = (v: boolean) => {
    setWiping(!reducedMotion())
    setShowAfter(v)
  }
  const pick = (v: boolean) => {
    touched.current = true
    if (phase !== 'measured') {
      setPhase('measured')
      setMm(WALL_MM)
    }
    show(v)
  }
  const points = CORNERS.map((p) => p.join(',')).join(' ')
  const [left, right] = [CORNERS[0][0], CORNERS[1][0]]
  const dim = `M${left},${DIM_Y} H${right}`
  const ticks = `M${left},${DIM_Y - 16} V${DIM_Y + 16} M${right},${DIM_Y - 16} V${DIM_Y + 16}`
  const seg = (on: boolean) =>
    `rounded-lg px-3.5 py-1.5 text-sm font-bold transition-colors ${on ? 'bg-ink text-paper' : 'text-muted hover:text-ink'}`

  return (
    <figure>
      <div
        className="hero-pic relative overflow-hidden rounded-2xl border border-line bg-sand shadow-[0_30px_60px_-34px_rgba(44,39,36,.55)]"
        style={{ aspectRatio: `${PIC_W} / ${PIC_H}` }}
        data-phase={phase}
      >
        <img
          src={before}
          alt={t.hero.altBefore}
          width={PIC_W}
          height={PIC_H}
          fetchPriority="high"
          className="absolute inset-0 h-full w-full object-cover"
        />
        {/* The AI picture, wiped in from the left (index.css, .hero-after) */}
        <img
          src={after}
          alt={showAfter ? t.hero.altAfter : ''}
          aria-hidden={!showAfter}
          width={PIC_W}
          height={PIC_H}
          className="hero-after absolute inset-0 h-full w-full object-cover"
          data-on={showAfter || undefined}
          onTransitionEnd={() => setWiping(false)}
        />
        <span
          className="hero-wipe pointer-events-none absolute inset-y-0 w-[3px] -translate-x-1/2 bg-white shadow-[0_0_14px_rgba(255,255,255,.9)]"
          data-on={showAfter || undefined}
          style={{ opacity: wiping ? 1 : 0 }}
          aria-hidden
        />
        <div className={`transition-opacity duration-500 ${showAfter ? 'opacity-0' : 'opacity-100'}`} aria-hidden>
          <svg viewBox={`0 0 ${PIC_W} ${PIC_H}`} className="absolute inset-0 h-full w-full">
            <polygon points={points} className="trace-fill" fill="rgba(61,107,105,.18)" />
            <polygon
              points={points}
              pathLength={1}
              className="trace-line"
              fill="none"
              stroke="#3D6B69"
              strokeWidth={5}
              strokeLinejoin="round"
              onAnimationEnd={() => setPhase((p) => (p === 'trace' ? 'measure' : p))}
            />
            <g className="hero-measure" strokeLinecap="round">
              <path d={ticks} stroke="#fff" strokeWidth={10} opacity={0.8} />
              <path d={ticks} stroke="#2E5250" strokeWidth={4} />
              <path className="hero-dim" pathLength={1} d={dim} stroke="#fff" strokeWidth={10} opacity={0.8} />
              <path className="hero-dim" pathLength={1} d={dim} stroke="#2E5250" strokeWidth={4} />
            </g>
            {CORNERS.map(([x, y], i) => (
              <circle
                key={i}
                cx={x}
                cy={y}
                r={13}
                fill="#fff"
                stroke="#3D6B69"
                strokeWidth={6}
                className="trace-corner"
                style={{ animationDelay: `${0.35 + i * 0.27}s` }}
              />
            ))}
          </svg>
          <span
            className="hero-measure num absolute min-w-[5.5em] -translate-x-1/2 -translate-y-1/2 rounded-full bg-teal-deep px-2.5 py-1 text-center text-[11px] font-bold text-white shadow sm:text-[13px]"
            style={{ left: pct((left + right) / 2, PIC_W), top: pct(DIM_Y, PIC_H) }}
          >
            {mm.toLocaleString('en-MY')} mm
          </span>
          <span
            className="hero-measure absolute -translate-y-[135%] rounded-md bg-white/90 px-2 py-0.5 text-[11px] font-bold text-ink shadow-sm sm:text-xs"
            style={{ left: pct(left, PIC_W), top: pct(CORNERS[0][1], PIC_H) }}
          >
            {t.hero.wall}
          </span>
        </div>
      </div>
      <figcaption className="mt-4 flex flex-col items-start gap-x-4 gap-y-2 sm:flex-row sm:items-center">
        <div role="group" aria-label={t.hero.switchLabel} className="inline-flex rounded-xl border border-line bg-white p-1">
          <button type="button" aria-pressed={!showAfter} onClick={() => pick(false)} className={seg(!showAfter)}>
            {t.hero.before}
          </button>
          <button type="button" aria-pressed={showAfter} onClick={() => pick(true)} className={seg(showAfter)}>
            {t.hero.after}
          </button>
        </div>
        <p className="min-w-0 flex-1 text-sm text-muted" aria-live="polite">
          {showAfter ? t.hero.lookCaption : t.hero.traceCaption}
        </p>
      </figcaption>
    </figure>
  )
}

/* ─── The usual way vs one visit, as a timeline ───────────────────────────── */

// It draws once the section is seen: each dot of the usual way, the line down to
// the next, then the one visit (index.css, .dotin and .drawdown). --d delay, --t length.
const draw = (delay: number, length: number) => ({ '--d': `${delay}s`, '--t': `${length}s` }) as CSSProperties

function Problem({ t }: T) {
  const [ref, on] = useInView<HTMLElement>(0.3)
  return (
    <section ref={ref} className="border-y border-line bg-sand" data-on={on || undefined}>
      <div className={`${wrap} ${split}`}>
        <h2 className={`${h2} max-w-[22ch]`}>{t.problem.title}</h2>

        {/* The usual way is a chain of three steps; Static Trace is one dot, in a box of its own. */}
        <div>
          <p className="text-sm font-bold text-muted">{t.problem.usual}</p>
          <ol className="mt-5">
            {t.problem.steps.map((s, i) => (
              <li key={s.when} className="relative pb-7 pl-9 last:pb-0">
                {i < t.problem.steps.length - 1 && (
                  <span
                    className="drawdown absolute -bottom-1 left-[7px] top-5 w-0.5 bg-muted/30"
                    style={draw(0.35 + i * 0.75, 0.6)}
                    aria-hidden
                  />
                )}
                <span
                  className="dotin absolute left-0 top-1 h-4 w-4 rounded-full border-2 border-muted/50 bg-sand"
                  style={draw(0.2 + i * 0.75, 0)}
                  aria-hidden
                />
                <p className="font-bold">{s.when}</p>
                <p className="mt-1 leading-relaxed text-muted">{s.body}</p>
              </li>
            ))}
          </ol>
          <div className="mt-9 rounded-2xl border border-teal/40 bg-white p-5 shadow-[0_12px_30px_-24px_rgba(44,39,36,.5)] sm:p-6">
            <p className="text-sm font-bold text-teal">{t.problem.withUs}</p>
            <div className="relative mt-4 pl-9">
              <span className="dotin absolute left-0 top-1 h-4 w-4 rounded-full bg-teal" style={draw(2.6, 0)} aria-hidden />
              <p className="font-bold">{t.problem.one}</p>
              <p className="mt-1 leading-relaxed text-ink">{t.problem.oneBody}</p>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}

/* ─── How a visit goes ───────────────────────────────────────────────────── */

function How({ t }: T) {
  const visuals = [<Elevation t={t} />, <DesignScreens t={t} />, <PicturePanel t={t} />, <SendStory t={t} />]
  return (
    <section id="how" className={`${wrap} py-16 lg:py-24`}>
      <h2 className={h2}>{t.how.title}</h2>
      <p className="mt-4 max-w-[60ch] text-lg leading-relaxed text-muted">{t.how.intro}</p>
      <ol className="mt-14 space-y-16 lg:space-y-24">
        {t.how.steps.map((s, i) => (
          <li key={s.title} className="grid items-center gap-8 lg:grid-cols-[minmax(0,0.85fr)_minmax(0,1.15fr)] lg:gap-14">
            <div className="flex gap-5">
              <span className="num grid h-10 w-10 shrink-0 place-items-center rounded-full border-2 border-teal text-[15px] font-extrabold text-teal">
                {i + 1}
              </span>
              <div>
                <h3 className="pt-1 text-2xl font-extrabold tracking-tight">{s.title}</h3>
                <p className="mt-3 max-w-[50ch] leading-relaxed text-muted">{s.body}</p>
                {i === 3 && (
                  <div className="mt-6 border-l-2 border-teal pl-4">
                    <p className="font-bold">{t.send.client}</p>
                    <p className="mt-1 max-w-[50ch] leading-relaxed text-muted">{t.send.clientBody}</p>
                  </div>
                )}
              </div>
            </div>
            {visuals[i]}
          </li>
        ))}
      </ol>
    </section>
  )
}

const panel = 'rounded-2xl border border-line bg-white p-4 sm:p-6'

// The back wall as a cabinet shop drawing, in mm: x from the left, y down from the ceiling (2700).
const SITE_POINTS = [
  { key: 'gas', x: 750, h: 450, r: 88 },
  { key: 'water', x: 1650, h: 520, r: 88 },
  { key: 'drain', x: 1950, h: 330, r: 88 },
  { key: 'socket', x: 2800, h: 1100, r: 80 },
  { key: 'hood', x: 600, h: 2420, r: 88 },
  { key: 'heater', x: 3075, h: 2450, r: 88 },
] as const

// The delay of one part of the drawing as it builds (index.css, .elev).
const d = (s: number) => ({ '--d': `${s}s` }) as CSSProperties
const pointDelay = (i: number) => 2 + i * 0.4

function Elevation({ t }: T) {
  const [ref, on] = useInView<HTMLElement>(0.35)
  const H = 2700
  const y = (h: number) => H - h
  const base = [0, 450, 1050, 1500, 2100, 2600, 3260]
  const uppers: [number, number][] = [
    [0, 300],
    [900, 1150],
    [2450, 2850],
    [2850, 3260],
  ]
  const label = (k: (typeof SITE_POINTS)[number]['key']) => t.elevation[k]
  const line = '#2C2724'
  return (
    <figure ref={ref} className={`${panel} elev`} data-on={on || undefined}>
      <svg viewBox="-120 -80 3500 3260" className="w-full" role="img" aria-label={t.elevation.label}>
        {/* wall, drawn first */}
        <rect x={0} y={0} width={3260} height={H} fill="#FBF9F6" />
        <rect className="el-draw" pathLength={1} x={0} y={0} width={3260} height={H} fill="none" stroke={line} strokeWidth={10} />
        {/* window */}
        <g className="el-fade" style={d(0.5)}>
          <rect x={1250} y={y(2150)} width={1100} height={1100} fill="#E4ECEA" stroke={line} strokeWidth={8} />
          <line x1={1800} y1={y(2150)} x2={1800} y2={y(1050)} stroke={line} strokeWidth={5} />
        </g>
        {/* wall cabinets and hood */}
        {uppers.map(([a, b], i) => (
          <rect key={a} className="el-fade" style={d(0.8 + i * 0.08)} x={a + 8} y={y(2200)} width={b - a - 16} height={700} fill="#F2ECE3" stroke={line} strokeWidth={6} />
        ))}
        <polygon
          className="el-fade"
          style={d(1.1)}
          points={`300,${y(1500)} 900,${y(1500)} 760,${y(1720)} 720,${y(1720)} 720,${y(2200)} 480,${y(2200)} 480,${y(1720)} 440,${y(1720)}`}
          fill="#fff"
          stroke={line}
          strokeWidth={6}
        />
        {/* base cabinets, top, plinth */}
        {base.slice(0, -1).map((a, i) => (
          <rect key={a} className="el-fade" style={d(1.1 + i * 0.07)} x={a + 8} y={y(870)} width={base[i + 1] - a - 16} height={770} fill="#F2ECE3" stroke={line} strokeWidth={6} />
        ))}
        <g className="el-fade" style={d(1.6)}>
          <rect x={0} y={y(100)} width={3260} height={100} fill="#DDD5CA" />
          <rect x={-10} y={y(900)} width={3280} height={30} fill="#E9E4DD" stroke={line} strokeWidth={6} />
          <rect x={330} y={y(918)} width={540} height={18} fill={line} />
          <rect x={1560} y={y(905)} width={480} height={10} fill={line} />
        </g>
        {/* site points, one by one */}
        {SITE_POINTS.map((p, i) =>
          p.key === 'socket' || p.key === 'heater' ? (
            <g key={p.key} className="el-pop" style={d(pointDelay(i))}>
              <rect x={p.x - p.r} y={y(p.h) - p.r} width={p.r * 2} height={p.r * 2} rx={14} fill="#3D6B69" />
              <text x={p.x} y={y(p.h) + 38} textAnchor="middle" fontSize={108} fontWeight={800} fill="#fff">{i + 1}</text>
            </g>
          ) : (
            <g key={p.key} className="el-pop" style={d(pointDelay(i))}>
              <circle cx={p.x} cy={y(p.h)} r={p.r} fill="#3D6B69" />
              <text x={p.x} y={y(p.h) + 38} textAnchor="middle" fontSize={108} fontWeight={800} fill="#fff">{i + 1}</text>
            </g>
          ),
        )}
        {/* overall width, last */}
        <g className="el-fade" style={d(pointDelay(SITE_POINTS.length) + 0.2)}>
          <path d={`M0,2930 H3260 M0,2880 V2980 M3260,2880 V2980`} stroke="#2E5250" strokeWidth={10} />
          <rect x={1380} y={2870} width={500} height={120} rx={60} fill="#2E5250" />
          <text x={1630} y={2958} textAnchor="middle" fontSize={84} fontWeight={800} fill="#fff">3,260</text>
        </g>
      </svg>
      <figcaption className="mt-4">
        <p className="text-sm font-bold">{t.elevation.label}</p>
        <table className="num mt-2 w-full text-left text-[13px]">
          <thead className="text-muted">
            <tr className="border-b border-line">
              <th className="py-1 font-semibold">{t.elevation.point}</th>
              <th className="py-1 text-right font-semibold">{t.elevation.fromLeft}</th>
              <th className="py-1 text-right font-semibold">{t.elevation.height}</th>
            </tr>
          </thead>
          <tbody>
            <tr className="el-row border-b border-line/60" style={d(0.5)}>
              <td className="py-1">
                <span className="mr-2 inline-block h-3 w-3 rounded-sm border border-ink/40 bg-teal-soft align-[-1px]" />
                {t.elevation.window}
              </td>
              <td className="py-1 text-right">1,250</td>
              <td className="py-1 text-right">1,050</td>
            </tr>
            {SITE_POINTS.map((p, i) => (
              <tr key={p.key} className="el-row border-b border-line/60 last:border-0" style={d(pointDelay(i))}>
                <td className="py-1">
                  <span className="mr-2 inline-grid h-4 w-4 place-items-center rounded-full bg-teal text-[10px] font-extrabold text-white">{i + 1}</span>
                  {label(p.key)}
                </td>
                <td className="py-1 text-right">{p.x.toLocaleString('en-MY')}</td>
                <td className="py-1 text-right">{p.h.toLocaleString('en-MY')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </figcaption>
    </figure>
  )
}

function PicturePanel({ t }: T) {
  return (
    <figure className={panel}>
      <BeforeAfter
        before={before}
        after={after}
        altBefore={t.hero.altBefore}
        altAfter={t.hero.altAfter}
        labelBefore={t.hero.before}
        labelAfter={t.hero.after}
        label={t.picture.slider}
        ratio={`${PIC_W} / ${PIC_H}`}
      />
      <figcaption className="mt-4 grid gap-4 sm:grid-cols-2">
        <div>
          <p className="font-bold">{t.picture.look}</p>
          <p className="mt-1 text-sm leading-relaxed text-muted">{t.picture.lookBody}</p>
        </div>
        <div>
          <p className="font-bold">{t.picture.design}</p>
          <p className="mt-1 text-sm leading-relaxed text-muted">{t.picture.designBody}</p>
        </div>
      </figcaption>
    </figure>
  )
}

/* ─── The whole company, made for Malaysia ───────────────────────────────── */

function Team({ t }: T) {
  const icons = [Tablet, Monitor, Briefcase, Factory]
  return (
    <section id="team" className="border-t border-line">
      <div className={`${wrap} ${split}`}>
        <h2 className={`${h2} max-w-[16ch]`}>{t.team.title}</h2>
        {/* One compact row each, the icon in a tinted square. */}
        <ul className="divide-y divide-line">
          {t.team.items.map((it, i) => {
            const Icon = icons[i]
            return (
              <li key={it.title} className="flex gap-4 py-5 first:pt-0 last:pb-0 sm:gap-5">
                <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-teal/10 sm:h-12 sm:w-12">
                  <Icon className="h-6 w-6 text-teal" aria-hidden />
                </span>
                <div>
                  <h3 className="text-lg font-extrabold">{it.title}</h3>
                  <p className="mt-1 leading-relaxed text-muted">{it.body}</p>
                </div>
              </li>
            )
          })}
        </ul>
      </div>
    </section>
  )
}

function Local({ t }: T) {
  return (
    <section className="border-y border-line bg-sand">
      <div className={`${wrap} ${split}`}>
        <h2 className={`${h2} max-w-[16ch]`}>{t.local.title}</h2>
        <ul className="divide-y divide-line border-y border-line">
          {t.local.items.map((item) => (
            <li key={item} className="flex gap-3 py-4">
              <Check className="mt-0.5 h-5 w-5 shrink-0 text-teal" strokeWidth={2.5} aria-hidden />
              <span className="leading-relaxed">{item}</span>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}

/* ─── Free trial, questions, last call ───────────────────────────────────── */

function Trial({ t }: T) {
  return (
    <section id="trial" className={`${wrap} py-16 lg:py-24`}>
      <div className="grid gap-10 rounded-3xl border border-line bg-white p-7 sm:p-12 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)] lg:gap-16">
        <div>
          <h2 className={h2}>{t.trial.title}</h2>
          <p className="mt-4 max-w-[52ch] text-lg leading-relaxed text-muted">{t.trial.body}</p>
          <div className="mt-8 flex flex-wrap gap-3">
            <WhatsApp message={t.wa.trial} className={btnPrimary}>
              {t.trial.ask}
            </WhatsApp>
            <a href={whatsappLink(t.wa.price)} target="_blank" rel="noopener noreferrer" className={btnSecondary}>
              {t.trial.price}
            </a>
          </div>
        </div>
        <dl className="self-center">
          {t.trial.facts.map((f) => (
            <div key={f.title} className="flex items-baseline justify-between gap-4 border-t border-line py-4 last:border-b">
              <dt className="num text-2xl font-extrabold tracking-tight">{f.title}</dt>
              <dd className="text-right text-sm text-muted">{f.body}</dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  )
}

/* ─── The demo video ─────────────────────────────────────────────────────── */

// The emails to cabinet companies link to unipact.my/demo/kitchen-cabinet, which
// sends people here (#demo). They promise "an 83-second demo": when the video
// changes, its length in copy.ts and in those emails has to change with it.
function Demo({ t }: T) {
  return (
    <section id="demo" className="border-t border-line">
      <div
        className={`${wrap} grid gap-y-6 py-12 md:grid-cols-[minmax(0,320px)_minmax(0,1fr)] md:grid-rows-[1fr_2fr] md:gap-x-14 md:gap-y-4 md:py-16 lg:gap-x-20 lg:py-24`}
      >
        {/* On a phone: the title, the video, then the rest. */}
        <h2 className={`${h2} md:col-start-2 md:self-end`}>{t.video.title}</h2>
        <video
          src={demoVideo}
          poster={demoPoster}
          controls
          playsInline
          preload="none"
          width={720}
          height={1280}
          aria-label={t.video.label}
          className="mx-auto block h-auto w-full max-w-[320px] rounded-2xl border border-line bg-ink shadow-[0_30px_60px_-34px_rgba(44,39,36,.55)] md:col-start-1 md:row-span-2 md:row-start-1"
        />
        <div className="md:col-start-2">
          <p className="max-w-[52ch] text-lg leading-relaxed text-muted">{t.video.body}</p>
          <p className="mt-4 max-w-[52ch] font-bold leading-relaxed">{t.video.offer}</p>
          <div className="mt-7 flex flex-wrap gap-3">
            <WhatsApp message={t.wa.trial} className={btnPrimary}>
              {t.trial.ask}
            </WhatsApp>
          </div>
          <p className="mt-5 max-w-[52ch] text-sm text-muted">{t.video.note}</p>
        </div>
      </div>
    </section>
  )
}

function Faq({ t }: T) {
  return (
    <section id="faq" className="border-t border-line">
      <div className={`${wrap} grid gap-10 py-16 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)] lg:py-24`}>
        <h2 className={h2}>{t.faq.title}</h2>
        <div className="border-t border-line">
          {t.faq.items.map((item) => (
            <details key={item.q} className="group border-b border-line">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-6 py-5 text-[17px] font-bold [&::-webkit-details-marker]:hidden">
                {item.q}
                <Plus className="h-5 w-5 shrink-0 text-teal transition-transform group-open:rotate-45" aria-hidden />
              </summary>
              <p className="max-w-[60ch] pb-5 leading-relaxed text-muted">{item.a}</p>
            </details>
          ))}
        </div>
      </div>
    </section>
  )
}

function Final({ t }: T) {
  return (
    <section id="final" className="bg-ink text-paper">
      <div className={`${wrap} flex flex-col items-center py-16 text-center sm:py-20 lg:py-24`}>
        <LogoBuild className="h-24 w-24 sm:h-32 sm:w-32" />
        <h2 className="mt-8 max-w-[20ch] text-3xl font-extrabold leading-[1.1] tracking-[-0.02em] sm:text-5xl">{t.final.title}</h2>
        <div className="mt-8 flex w-full flex-col gap-3 sm:mt-10 sm:w-auto sm:flex-row sm:flex-wrap sm:justify-center">
          <WhatsApp
            message={t.wa.demo}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-paper px-5 py-3 text-[15px] font-bold text-ink transition-colors hover:bg-white"
          >
            {t.final.demo}
          </WhatsApp>
          <a
            href={whatsappLink(t.wa.trial)}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center justify-center rounded-xl border border-paper/30 px-5 py-3 text-[15px] font-bold transition-colors hover:border-paper"
          >
            {t.final.trial}
          </a>
        </div>
      </div>
    </section>
  )
}

function Footer({ t }: T) {
  return (
    <footer className="border-t border-paper/10 bg-ink text-sm text-paper/70">
      <div className={`${wrap} grid gap-6 py-10 md:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)_auto] md:gap-10`}>
        <div className="space-y-2">
          <p className="flex items-center gap-2.5 text-paper">
            <LogoTile size={28} />
            <span className="font-extrabold">Static Trace</span>
          </p>
          <p className="max-w-[44ch]">{t.footer.madeBy(CONTACT.company, CONTACT.ssm)}</p>
        </div>
        <p className="flex flex-col gap-2 md:pt-1">
            <a href={PHONE_URL} className="inline-flex items-center gap-2 underline-offset-4 hover:text-paper hover:underline">
              <Phone className="h-4 w-4 text-paper/50" aria-hidden />
              {CONTACT.phone}
            </a>
            <a href={`mailto:${CONTACT.email}`} className="inline-flex items-center gap-2 underline-offset-4 hover:text-paper hover:underline">
              <Mail className="h-4 w-4 text-paper/50" aria-hidden />
              {CONTACT.email}
            </a>
        </p>
        <p className="border-t border-paper/10 pt-5 md:border-t-0 md:pt-1">
          {t.footer.customer}{' '}
          <a href={LOGIN_URL} className="font-bold text-paper underline underline-offset-4 hover:no-underline">
            {t.footer.login}
          </a>
        </p>
      </div>
      {/* What this page keeps about a visitor: almost nothing (Malaysia's PDPA). */}
      <div className={`${wrap} border-t border-paper/10 py-6 text-xs leading-relaxed text-paper/60`}>
        <details className="group max-w-3xl">
          <summary className="cursor-pointer list-none [&::-webkit-details-marker]:hidden">
            <span className="font-bold text-paper/80">{t.footer.privacyTitle}.</span> {t.footer.privacyShort}{' '}
            <span className="whitespace-nowrap font-bold text-paper/80 underline underline-offset-4 group-open:hidden">{t.footer.more}</span>
            <span className="hidden whitespace-nowrap font-bold text-paper/80 underline underline-offset-4 group-open:inline">{t.footer.less}</span>
          </summary>
          <p className="mt-2">
            {t.footer.privacy} {t.footer.privacyAsk}{' '}
            <a href={`mailto:${CONTACT.email}`} className="underline underline-offset-4 hover:text-paper">
              {CONTACT.email}
            </a>
            .
          </p>
        </details>
      </div>
    </footer>
  )
}
