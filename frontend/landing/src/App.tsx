import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Briefcase, Check, CheckCheck, Factory, MessageCircle, Monitor, Plus, Tablet } from 'lucide-react'
import before from './assets/kitchen-before.jpg'
import after from './assets/kitchen-after.jpg'
import { COPY, saveLang, startLang, type Copy, type Lang } from './copy.ts'
import { CONTACT, LOGIN_URL, whatsappLink } from './contact.ts'

type T = { t: Copy }

const wrap = 'mx-auto max-w-6xl px-5 sm:px-8'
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
        <Problem t={t} />
        <How t={t} />
        <Team t={t} />
        <Local t={t} />
        <Trial t={t} />
        <Faq t={t} />
        <Final t={t} />
      </main>
      <Footer t={t} />
    </>
  )
}

/* ─── Top bar ─────────────────────────────────────────────────────────────── */

function Header({ t, lang, onLang }: T & { lang: Lang; onLang: (l: Lang) => void }) {
  return (
    <header className="sticky top-0 z-30 border-b border-line/80 bg-paper/90 backdrop-blur-md">
      <div className={`${wrap} flex h-16 items-center gap-4`}>
        <a href="#top" className="flex items-center gap-2.5" aria-label="Static Trace">
          <span className="grid h-8 w-8 place-items-center rounded-lg bg-ink text-[13px] font-extrabold text-paper">ST</span>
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

// The back wall's corners in the photo (1412 x 941), and where the width is drawn.
const CORNERS: [number, number][] = [
  [343, 268],
  [898, 270],
  [898, 688],
  [343, 690],
]
const DIM_Y = 732
const pct = (v: number, of: number) => `${(v / of) * 100}%`

function TracedKitchen({ t }: T) {
  const [showAfter, setShowAfter] = useState(false)
  const touched = useRef(false)
  const timer = useRef<number | undefined>(undefined)
  useEffect(() => () => window.clearTimeout(timer.current), [])

  // Once, on arrival: the wall is traced and measured, then the AI picture shows.
  // It waits for the measure to have been seen (a page opened in the background
  // draws nothing until it is shown), never runs with reduced motion (no
  // animation, so no end), and stops once the visitor uses the switch.
  const traced = () => {
    timer.current = window.setTimeout(() => {
      if (!touched.current) setShowAfter(true)
    }, 2400)
  }

  const pick = (v: boolean) => {
    touched.current = true
    setShowAfter(v)
  }
  const points = CORNERS.map((p) => p.join(',')).join(' ')
  const [left, right] = [CORNERS[0][0], CORNERS[1][0]]
  const seg = (on: boolean) =>
    `rounded-lg px-3.5 py-1.5 text-sm font-bold transition-colors ${on ? 'bg-ink text-paper' : 'text-muted hover:text-ink'}`

  return (
    <figure>
      <div
        className="relative overflow-hidden rounded-2xl border border-line bg-sand shadow-[0_30px_60px_-34px_rgba(44,39,36,.55)]"
        style={{ aspectRatio: '1412 / 941' }}
      >
        <img
          src={before}
          alt={t.hero.altBefore}
          width={1412}
          height={941}
          fetchPriority="high"
          className="absolute inset-0 h-full w-full object-cover"
        />
        <img
          src={after}
          alt={showAfter ? t.hero.altAfter : ''}
          aria-hidden={!showAfter}
          width={1412}
          height={941}
          className={`absolute inset-0 h-full w-full object-cover transition-opacity duration-700 ${showAfter ? 'opacity-100' : 'opacity-0'}`}
        />
        <div className={`transition-opacity duration-500 ${showAfter ? 'opacity-0' : 'opacity-100'}`} aria-hidden>
          <svg viewBox="0 0 1412 941" className="absolute inset-0 h-full w-full">
            <polygon points={points} className="trace-fill" fill="rgba(61,107,105,.18)" />
            <polygon
              points={points}
              pathLength={1}
              className="trace-line"
              fill="none"
              stroke="#3D6B69"
              strokeWidth={5}
              strokeLinejoin="round"
            />
            <g className="trace-label" strokeLinecap="round">
              <path
                d={`M${left},${DIM_Y} H${right} M${left},${DIM_Y - 16} V${DIM_Y + 16} M${right},${DIM_Y - 16} V${DIM_Y + 16}`}
                stroke="#fff"
                strokeWidth={10}
                opacity={0.8}
              />
              <path
                d={`M${left},${DIM_Y} H${right} M${left},${DIM_Y - 16} V${DIM_Y + 16} M${right},${DIM_Y - 16} V${DIM_Y + 16}`}
                stroke="#2E5250"
                strokeWidth={4}
              />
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
            className="trace-label num absolute -translate-x-1/2 -translate-y-1/2 rounded-full bg-teal-deep px-2.5 py-1 text-[11px] font-bold text-white shadow sm:text-[13px]"
            style={{ left: pct((left + right) / 2, 1412), top: pct(DIM_Y, 941) }}
            onAnimationEnd={traced}
          >
            3,260 mm
          </span>
          <span
            className="trace-label absolute -translate-y-[135%] rounded-md bg-white/90 px-2 py-0.5 text-[11px] font-bold text-ink shadow-sm sm:text-xs"
            style={{ left: pct(left, 1412), top: pct(CORNERS[0][1], 941) }}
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

/* ─── The usual way vs one visit, drawn as dimension lines ───────────────── */

function Problem({ t }: T) {
  return (
    <section className="border-y border-line bg-sand">
      <div className={`${wrap} py-16 lg:py-24`}>
        <h2 className={`${h2} max-w-[28ch]`}>{t.problem.title}</h2>

        <p className="mt-12 text-sm font-bold text-muted">{t.problem.usual}</p>
        <ol className="mt-4 grid gap-8 sm:grid-cols-3 sm:gap-0">
          {t.problem.steps.map((s) => (
            <li key={s.when}>
              <p className="mb-4 font-bold">{s.when}</p>
              <div className="dim text-muted/50" />
              <p className="mt-4 pr-6 leading-relaxed text-muted">{s.body}</p>
            </li>
          ))}
        </ol>

        <p className="mt-12 text-sm font-bold text-teal">{t.problem.withUs}</p>
        <div className="mt-4 grid sm:grid-cols-3">
          <div>
            <p className="mb-4 font-bold">{t.problem.one}</p>
            <div className="dim text-teal" />
            <p className="mt-4 pr-6 leading-relaxed text-ink">{t.problem.oneBody}</p>
          </div>
        </div>
      </div>
    </section>
  )
}

/* ─── How a visit goes ───────────────────────────────────────────────────── */

function How({ t }: T) {
  const visuals = [<Elevation t={t} />, <DesignPanel t={t} />, <PicturePanel t={t} />, <SendPanel t={t} />]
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

function Elevation({ t }: T) {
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
    <figure className={panel}>
      <svg viewBox="-120 -80 3500 3260" className="w-full" role="img" aria-label={t.elevation.label}>
        {/* wall, floor */}
        <rect x={0} y={0} width={3260} height={H} fill="#FBF9F6" stroke={line} strokeWidth={10} />
        {/* wall cabinets and hood */}
        {uppers.map(([a, b]) => (
          <rect key={a} x={a + 8} y={y(2200)} width={b - a - 16} height={700} fill="#F2ECE3" stroke={line} strokeWidth={6} />
        ))}
        <polygon
          points={`300,${y(1500)} 900,${y(1500)} 760,${y(1720)} 720,${y(1720)} 720,${y(2200)} 480,${y(2200)} 480,${y(1720)} 440,${y(1720)}`}
          fill="#fff"
          stroke={line}
          strokeWidth={6}
        />
        {/* window */}
        <rect x={1250} y={y(2150)} width={1100} height={1100} fill="#E4ECEA" stroke={line} strokeWidth={8} />
        <line x1={1800} y1={y(2150)} x2={1800} y2={y(1050)} stroke={line} strokeWidth={5} />
        {/* base cabinets, top, plinth */}
        {base.slice(0, -1).map((a, i) => (
          <rect key={a} x={a + 8} y={y(870)} width={base[i + 1] - a - 16} height={770} fill="#F2ECE3" stroke={line} strokeWidth={6} />
        ))}
        <rect x={0} y={y(100)} width={3260} height={100} fill="#DDD5CA" />
        <rect x={-10} y={y(900)} width={3280} height={30} fill="#E9E4DD" stroke={line} strokeWidth={6} />
        <rect x={330} y={y(918)} width={540} height={18} fill={line} />
        <rect x={1560} y={y(905)} width={480} height={10} fill={line} />
        {/* site points */}
        {SITE_POINTS.map((p, i) =>
          p.key === 'socket' || p.key === 'heater' ? (
            <g key={p.key}>
              <rect x={p.x - p.r} y={y(p.h) - p.r} width={p.r * 2} height={p.r * 2} rx={14} fill="#3D6B69" />
              <text x={p.x} y={y(p.h) + 38} textAnchor="middle" fontSize={108} fontWeight={800} fill="#fff">{i + 1}</text>
            </g>
          ) : (
            <g key={p.key}>
              <circle cx={p.x} cy={y(p.h)} r={p.r} fill="#3D6B69" />
              <text x={p.x} y={y(p.h) + 38} textAnchor="middle" fontSize={108} fontWeight={800} fill="#fff">{i + 1}</text>
            </g>
          ),
        )}
        {/* overall width */}
        <path d={`M0,2930 H3260 M0,2880 V2980 M3260,2880 V2980`} stroke="#2E5250" strokeWidth={10} />
        <rect x={1380} y={2870} width={500} height={120} rx={60} fill="#2E5250" />
        <text x={1630} y={2958} textAnchor="middle" fontSize={84} fontWeight={800} fill="#fff">3,260</text>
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
            <tr className="border-b border-line/60">
              <td className="py-1">
                <span className="mr-2 inline-block h-3 w-3 rounded-sm border border-ink/40 bg-teal-soft align-[-1px]" />
                {t.elevation.window}
              </td>
              <td className="py-1 text-right">1,250</td>
              <td className="py-1 text-right">1,050</td>
            </tr>
            {SITE_POINTS.map((p, i) => (
              <tr key={p.key} className="border-b border-line/60 last:border-0">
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

function DesignPanel({ t }: T) {
  const rows: [string, string, string][] = [
    [t.design.doors, t.design.navy, 'linear-gradient(135deg,#22325F,#1A274B)'],
    [t.design.top, t.design.marble, 'linear-gradient(135deg,#F7F6F3 30%,#D9D7D2 45%,#F4F2EE 60%,#E3E1DC)'],
    [t.design.handles, t.design.brass, 'linear-gradient(135deg,#C9A56A,#9C7A44)'],
  ]
  return (
    <figure className={panel}>
      <ul className="divide-y divide-line">
        {rows.map(([what, choice, swatch]) => (
          <li key={what} className="flex items-center gap-4 py-3.5 first:pt-0">
            <span className="h-11 w-11 shrink-0 rounded-lg border border-ink/10" style={{ background: swatch }} />
            <span className="text-sm text-muted">{what}</span>
            <span className="ml-auto text-right font-bold">{choice}</span>
          </li>
        ))}
      </ul>
      <div className="mt-2 flex items-baseline justify-between rounded-xl bg-ink px-4 py-3.5 text-paper">
        <span className="text-sm text-paper/75">{t.design.price}</span>
        <span className="num text-2xl font-extrabold tracking-tight">RM 18,400.00</span>
      </div>
      <figcaption className="mt-4 text-sm font-bold">{t.design.label}</figcaption>
    </figure>
  )
}

function PicturePanel({ t }: T) {
  return (
    <figure className={panel}>
      <div className="relative overflow-hidden rounded-xl" style={{ aspectRatio: '1412 / 941' }}>
        <img src={after} alt={t.hero.altAfter} loading="lazy" className="absolute inset-0 h-full w-full object-cover" />
        <div className="absolute bottom-3 left-3 w-[30%] overflow-hidden rounded-lg border-2 border-white shadow-lg">
          <img src={before} alt={t.hero.altBefore} loading="lazy" className="block w-full" />
        </div>
      </div>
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

function SendPanel({ t }: T) {
  return (
    <figure className={panel}>
      <div className="rounded-xl bg-[#EFEAE2] p-4 sm:p-6">
        <div className="ml-auto max-w-[36ch] rounded-xl rounded-tr-sm bg-[#D9FDD3] px-3.5 py-2.5 text-[14px] leading-snug text-[#111B21] shadow-sm">
          <p>{t.send.greeting}</p>
          <p className="mt-3 font-semibold">{t.send.line1}</p>
          <p>{t.send.line2}</p>
          <p className="mt-3">{t.send.line3}</p>
          <p className="text-[#027EB5] underline underline-offset-2">{t.send.line4}</p>
          <p className="mt-1 flex items-center justify-end gap-1 text-[11px] text-[#667781]">
            10:42 <CheckCheck className="h-3.5 w-3.5 text-[#53BDEB]" aria-hidden />
          </p>
        </div>
      </div>
      <figcaption className="mt-4 text-sm font-bold">{t.send.label}</figcaption>
    </figure>
  )
}

/* ─── The whole company, made for Malaysia ───────────────────────────────── */

function Team({ t }: T) {
  const icons = [Tablet, Monitor, Briefcase, Factory]
  return (
    <section id="team" className="border-t border-line">
      <div className={`${wrap} py-16 lg:py-24`}>
        <h2 className={`${h2} max-w-[24ch]`}>{t.team.title}</h2>
        <ul className="mt-12 grid gap-10 sm:grid-cols-2 lg:grid-cols-4 lg:gap-0">
          {t.team.items.map((it, i) => {
            const Icon = icons[i]
            return (
              <li key={it.title} className="lg:border-l lg:border-line lg:px-7 lg:first:border-l-0 lg:first:pl-0">
                <Icon className="h-6 w-6 text-teal" aria-hidden />
                <h3 className="mt-4 text-lg font-extrabold">{it.title}</h3>
                <p className="mt-2 leading-relaxed text-muted">{it.body}</p>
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
      <div className={`${wrap} grid gap-10 py-16 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)] lg:py-24`}>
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
    <section className="bg-ink text-paper">
      <div className={`${wrap} py-20 lg:py-28`}>
        <h2 className="max-w-[20ch] text-3xl font-extrabold leading-[1.1] tracking-[-0.02em] sm:text-5xl">{t.final.title}</h2>
        <div className="mt-10 flex flex-wrap gap-3">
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
      <div className={`${wrap} flex flex-col gap-6 py-10 sm:flex-row sm:items-end sm:justify-between`}>
        <div className="space-y-2">
          <p className="flex items-center gap-2.5 text-paper">
            <span className="grid h-7 w-7 place-items-center rounded-md bg-paper text-[11px] font-extrabold text-ink">ST</span>
            <span className="font-extrabold">Static Trace</span>
          </p>
          <p>{t.footer.madeBy(CONTACT.company, CONTACT.ssm)}</p>
          <p>
            {CONTACT.phone}, {CONTACT.email}
          </p>
        </div>
        <p>
          {t.footer.customer}{' '}
          <a href={LOGIN_URL} className="font-bold text-paper underline underline-offset-4 hover:no-underline">
            {t.footer.login}
          </a>
        </p>
      </div>
    </footer>
  )
}
