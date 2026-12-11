import { useEffect, useRef, useState } from 'react'
import { CheckCheck, RotateCcw } from 'lucide-react'
import type { Copy } from './copy.ts'
import { reducedMotion, useInView } from './useInView.ts'
import designJapandi from './assets/screens/design-japandi.webp'
import designMinimalist from './assets/screens/design-minimalist.webp'
import client0 from './assets/screens/client-0.webp'
import client1 from './assets/screens/client-1.webp'
import client2 from './assets/screens/client-2.webp'
import client3 from './assets/screens/client-3.webp'
import needsYou from './assets/screens/needs-you.webp'

// Real screens of Static Trace, taken with a demo company ("Your Company Sdn
// Bhd") and a made-up client, never a real one: see assets/screens/SOURCES.md.

type T = { t: Copy }
const panel = 'rounded-2xl border border-line bg-white p-4 sm:p-6'

/* ─── Step 2: the sales app's 3D design on a tablet, the look switching ───── */

export function DesignScreens({ t }: T) {
  const [ref, onScreen] = useInView<HTMLElement>(0.4, true)
  const [look, setLook] = useState<'japandi' | 'minimalist'>('japandi')
  const touched = useRef(false)

  // While it is on screen the look switches every few seconds, as a salesperson
  // would tap it: the price changes with it. The visitor's own tap stops that.
  useEffect(() => {
    if (!onScreen || reducedMotion()) return
    const id = window.setInterval(() => {
      if (!touched.current) setLook((l) => (l === 'japandi' ? 'minimalist' : 'japandi'))
    }, 3400)
    return () => window.clearInterval(id)
  }, [onScreen])

  const pick = (l: typeof look) => {
    touched.current = true
    setLook(l)
  }
  const seg = (on: boolean) =>
    `rounded-lg px-3.5 py-1.5 text-sm font-bold transition-colors ${on ? 'bg-ink text-paper' : 'text-muted hover:text-ink'}`

  return (
    <figure ref={ref} className={panel}>
      <div className="rounded-[22px] bg-ink p-2.5 shadow-[0_24px_50px_-30px_rgba(44,39,36,.6)] sm:p-3">
        <div className="relative overflow-hidden rounded-[14px] bg-sand" style={{ aspectRatio: '1180 / 820' }}>
          <img
            src={designJapandi}
            alt={look === 'japandi' ? t.design.altJapandi : ''}
            aria-hidden={look !== 'japandi'}
            loading="lazy"
            className="absolute inset-0 h-full w-full object-cover"
          />
          <img
            src={designMinimalist}
            alt={look === 'minimalist' ? t.design.altMinimalist : ''}
            aria-hidden={look !== 'minimalist'}
            loading="lazy"
            className={`absolute inset-0 h-full w-full object-cover transition-opacity duration-700 ${look === 'minimalist' ? 'opacity-100' : 'opacity-0'}`}
          />
        </div>
      </div>
      <figcaption className="mt-4 flex flex-col items-start gap-x-4 gap-y-2 sm:flex-row sm:items-center">
        <div role="group" aria-label={t.design.switchLabel} className="inline-flex rounded-xl border border-line bg-white p-1">
          <button type="button" aria-pressed={look === 'japandi'} onClick={() => pick('japandi')} className={seg(look === 'japandi')}>
            {t.design.japandi}
          </button>
          <button type="button" aria-pressed={look === 'minimalist'} onClick={() => pick('minimalist')} className={seg(look === 'minimalist')}>
            {t.design.minimalist}
          </button>
        </div>
        <p className="min-w-0 flex-1 text-sm text-muted">{t.design.label}</p>
      </figcaption>
    </figure>
  )
}

/* ─── Step 4: the message, the client's page, the go-ahead, your front page ─ */

// Where the client page's buttons are on the phone screens (share of width, height).
const TAP_GO_AHEAD = { left: '50%', top: '87.3%' }
const TAP_YES = { left: '39%', top: '87.3%' }

// The story's moments: [seconds from the start, stage]. Stage 8 is the end.
const TIMELINE: [number, number][] = [
  [0, 0], // typing
  [1.3, 1], // the message
  [3.4, 2], // the client opens the link: their page
  [5.2, 3], // ...scrolls to the go-ahead
  [6.6, 4], // taps "I'd like to go ahead"
  [7.1, 5], // asked to confirm
  [8.3, 6], // taps "Yes, tell ..."
  [8.8, 7], // done
  [9.6, 8], // your front page: Needs you
]
const END = 8
// On a phone the front page sits under the client's phone: it shows from the
// start, so there is no empty space while the story plays, and its border
// turns teal when the client's "go ahead" reaches it.
const shownOnPhone = 'max-sm:translate-y-0 max-sm:opacity-100'

export function SendStory({ t }: T) {
  const [ref, seen] = useInView<HTMLElement>(0.45)
  const [stage, setStage] = useState(() => (reducedMotion() ? END : -1))
  const [run, setRun] = useState(0)

  useEffect(() => {
    if (!seen || reducedMotion()) return
    const ids = TIMELINE.map(([s, n]) => window.setTimeout(() => setStage(n), s * 1000))
    return () => ids.forEach((id) => window.clearTimeout(id))
  }, [seen, run])

  const replay = () => {
    setStage(-1)
    setRun((r) => r + 1)
  }

  const page = stage <= 2 ? client0 : stage <= 4 ? client1 : stage <= 6 ? client2 : client3
  const tap = stage === 4 ? TAP_GO_AHEAD : stage === 6 ? TAP_YES : null

  return (
    <figure ref={ref} className={panel} aria-label={t.send.altStory}>
      <div className="flex flex-col items-center gap-6 sm:flex-row sm:items-end sm:justify-center">
        {/* The client's phone */}
        <div className="w-[236px] shrink-0 rounded-[38px] bg-ink p-2 shadow-[0_24px_50px_-28px_rgba(44,39,36,.65)] sm:w-[250px]">
          <div className="relative overflow-hidden rounded-[31px] bg-[#EFEAE2]" style={{ aspectRatio: '390 / 844' }} aria-hidden>
            {/* WhatsApp */}
            <div className="absolute inset-x-0 top-0 flex items-center gap-2 bg-[#F0F2F5] px-3 pb-2 pt-5">
              <span className="grid h-7 w-7 place-items-center rounded-full bg-[#DFE5E7] text-[10px] font-bold text-[#54656F]">YC</span>
              <span className="min-w-0">
                <span className="block truncate text-[11px] font-semibold text-[#111B21]">{t.send.chatName}</span>
                <span className={`block text-[9px] text-[#667781] transition-opacity ${stage === 0 ? 'opacity-100' : 'opacity-0'}`}>{t.send.typing}</span>
              </span>
            </div>
            <div className="absolute inset-x-0 top-[64px] px-2.5">
              {stage === 0 && (
                <div className="story-typing inline-flex gap-1 rounded-lg rounded-tl-sm bg-white px-3 py-2.5 shadow-sm">
                  <i /> <i /> <i />
                </div>
              )}
              <div
                className={`max-w-[92%] rounded-lg rounded-tl-sm bg-white px-2.5 py-2 text-[10.5px] leading-snug text-[#111B21] shadow-sm transition-all duration-300 ${stage >= 1 ? 'translate-y-0 opacity-100' : 'translate-y-2 opacity-0'}`}
              >
                <p>{t.send.greeting}</p>
                <p className="mt-2 font-semibold">{t.send.line1}</p>
                <p>{t.send.line2}</p>
                <p className="mt-2">{t.send.line3}</p>
                <p className="text-[#027EB5] underline underline-offset-2">{t.send.line4}</p>
                <p className="mt-0.5 text-right text-[8.5px] text-[#667781]">10:42</p>
              </div>
            </div>
            {/* Their page, opened from the link */}
            <div
              className={`absolute inset-0 bg-paper transition-transform duration-700 ease-[cubic-bezier(.2,.8,.2,1)] ${stage >= 2 ? 'translate-y-0' : 'translate-y-full'}`}
            >
              <img src={page} alt="" loading="lazy" className="h-full w-full object-cover" />
              {tap && <span key={stage} className="story-tap" style={tap} />}
            </div>
          </div>
        </div>

        {/* Your side: the front page */}
        <div className="w-full max-w-[300px] sm:pb-6">
          <div
            className={`rounded-2xl border bg-paper p-3 transition-all duration-500 ${stage >= END ? 'translate-y-0 opacity-100 max-sm:border-teal' : `translate-y-3 opacity-0 ${shownOnPhone}`} border-line`}
          >
            <img src={needsYou} alt="" loading="lazy" className="block w-full rounded-lg" />
          </div>
          <p className={`mt-3 text-sm font-bold transition-opacity duration-500 ${stage >= END ? 'opacity-100' : `opacity-0 ${shownOnPhone}`}`}>{t.send.frontPage}</p>
          <p className={`text-sm text-muted transition-opacity duration-500 ${stage >= END ? 'opacity-100' : `opacity-0 ${shownOnPhone}`}`}>{t.send.frontPageBody}</p>
          <button
            type="button"
            onClick={replay}
            className={`mt-3 inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-sm font-bold text-teal hover:bg-sand ${stage >= END && !reducedMotion() ? 'visible' : 'invisible'}`}
          >
            <RotateCcw className="h-4 w-4" aria-hidden />
            {t.send.replay}
          </button>
        </div>
      </div>
      <figcaption className="mt-4 flex items-center gap-1.5 text-sm font-bold">
        <CheckCheck className="h-4 w-4 text-[#53BDEB]" aria-hidden />
        {t.send.label}
      </figcaption>
    </figure>
  )
}
