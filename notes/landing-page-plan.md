# Landing page plan: selling Static Trace to kitchen and interior design companies

Written 7 December 2026, on main at 9b3fb3f (after the one-app steps 1 to 5).

## Who the page is for

The buyer is the **owner or sales manager** of a kitchen cabinet maker in
Malaysia (decided: kitchen makers first), not the salesperson and not the
homeowner. They
usually open the page from a WhatsApp link, on a phone, and decide in a minute
whether to ask for a demo.

What they care about, in their words:

- "My salesperson goes to the house, measures with a tape, comes back, the
  designer draws, someone does the quote in Excel. The client waits days and
  goes to another shop."
- "The client can't picture it. We use Gemini for pictures, but separately."
- "Quotes look different from each salesperson, and mistakes cost us at the
  factory."

So the page sells one promise: **measure, design, show the picture and send the
quote in the same visit, under your own company's name.**

## What the page must not do

- No made-up numbers ("close 3x faster") or testimonials. Use real ones only,
  from the trial companies, with their permission.
- No promise about client photos until the PDPA check of the consent wording is
  done (see the client photo promise).
- No "works offline" or "App Store": it is a web app that installs on the home
  screen.
- Measuring from a photo is a helper, not a promise: typed sizes always win.

## Sections, top to bottom

| # | Section | What goes in it | Picture |
|---|---|---|---|
| 1 | Top bar | Logo, How it works, Features, Pricing, FAQ, **Sign in** (to the platform), **Book a demo** | |
| 2 | Hero | Headline + one line + two buttons: **Book a demo on WhatsApp** and **Watch the 1-minute video** | Tablet with the AI before/after, or the demo video |
| 3 | The problem | Today's way in 4 short lines: tape, sketch, office, Excel, days later | Simple timeline: days vs one visit |
| 4 | How it works | 4 steps: **Measure** (photo of the wall, corners found by themselves) → **Design** (3D, doors, benchtop, handles) → **Picture** (AI picture of the client's own kitchen) → **Quote and send** (PDF and one WhatsApp link) | One screenshot per step |
| 5 | The AI picture | Before/after slider. Look picture (the hook, before measuring) vs Design picture (follows the measured design) | Real before/after from a sample or consented kitchen |
| 6 | What the client gets | One link on their phone: 3D, price, PDF, pictures, and an **"I'd like to go ahead"** button | Phone screenshot of `/c/` page |
| 7 | For the whole team | Salesperson: tablet at the house. Office: the Studio on a big screen. Owner: price list, all quotes, invite staff, company details on every quote. Factory: cut list and DXF | Three small cards |
| 8 | Made for Malaysian companies | RM and SST on quotes, WhatsApp, English and Bahasa Melayu, your own price list, your company's name and address on every PDF | Quote PDF screenshot |
| 9 | Site details | Windows, doors, drain pipe, water pipe, gas point, socket, hood vent hole, water heater: everything the factory needs, noted on site | Measure screen screenshot |
| 10 | Privacy and your data | Each company sees only its own clients and prices; client consent before an AI picture; deleted on request. **Only after the PDPA check** | |
| 11 | Pricing | Free trial: 14 days, 20 AI pictures (what the app gives now), and "Ask us for a price". No plan prices yet | One trial card |
| 12 | FAQ | See below | |
| 13 | Last call | Same two buttons as the hero, plus "Ask for a free trial" | |
| 14 | Footer | Company name and SSM number, phone, email (placeholders for now), privacy notice, terms, language switch | |

No section for trial companies' names or quotes yet; it is added once one
agrees in writing.

### FAQ answers to write

- Do I need new tablets? (Any Android tablet, iPad or phone with a browser.)
- Is the measure accurate? (The photo gives a first guess; the salesperson
  types the tape measure, and typed sizes always win.)
- Can I use my own prices and cabinet sizes? (Yes, each company has its own
  price list.)
- What does an AI picture cost us? (Included up to the plan's monthly number.)
- Who sees my clients and prices? (Only your company.)
- What happens when a salesperson leaves? (The clients and quotes stay with the
  company, and their login is switched off. Today only the server owner can
  switch a login off; a company boss doing it themselves would need building.)
- Does it make factory drawings? (A cut list and a DXF for the CNC, from the
  Studio.)

## Calls to action

- **Main:** "Book a demo" opening WhatsApp with a ready message ("Hi, I'd like a
  demo of Static Trace for my company"). WhatsApp is how these owners talk;
  it needs no form and keeps no personal data on our side.
- **Second:** "Ask for a free trial". The owner makes the invite link from the
  Credits page, as now (14 days, 20 pictures). Self sign-up can come later.
- **For people already in:** "Sign in" in the top bar, to the platform's login page.

## Things to share on WhatsApp

The page will mostly be opened from WhatsApp, so it needs a good link preview:
a title, one line and a preview picture (the before/after works best).

## How to build it

1. **React** (decided 7 December 2026), with the same tools as the Studio in
   `frontend/`: React 19, Vite, Tailwind 4, TypeScript, lucide icons. Its code
   goes in `frontend/landing/`, sharing the Studio's packages (see "As built"),
   and builds into `backend/static/landing/`, the way the Studio builds into
   `backend/static/studio/`. Plain files, so it could still move to its own
   host later without changes. Same look as the app (warm white `#FAF7F2`, dark brown `#2C2724`, teal
   `#3D6B69`, Plus Jakarta Sans), English and Bahasa Melayu with a switch, fast
   on a phone. The title, description and preview picture are written into
   `index.html` itself, so WhatsApp's link preview works without running the
   React code.
2. The server change is small (`backend/main.py`, `backend/visualize_auth.py`):
   - `/` (now `root_redirect`): online and signed in → the front page as now;
     online and not signed in → the landing page. On the office network
     (no login) it stays as it is, the Studio.
   - The landing page's files (`/landing/…`) open without signing in: add them
     to `_OPEN_EVERYWHERE`, next to the client links and `/setup`.
   - **Sign in** goes to `/visualize/login.html?next=/`, so after signing in
     the user lands on the front page.
   - A test like the other login tests: not signed in, `/` shows the landing
     page; signed in, `/` shows the front page; the landing files open without
     a login, and nothing else does.
3. Pictures: real screenshots from the app (tablet and phone sizes), the
   48-second demo video (`plan/demo-video/`, EN and BM), one before/after from
   the sample photos. No stock photos of other companies' kitchens.
4. A simple visitor count that keeps no personal data, to see which button gets
   tapped.
5. Check it on a phone, then on WhatsApp's link preview.

## Decided (7 December 2026)

1. **Name: Static Trace**, the same as the app, the login and the quotes. The
   demo videos (now "UniPact Kabinet Visualizer") need a new title card before
   they go on the page.
2. **Who first: kitchen cabinet makers.** The words speak to them (kitchens,
   cabinets, pipes and gas point, cut list for the factory). Interior design
   firms can get their own page later.
3. **Prices: the free trial and "Ask us".** Show the trial (14 days, 20 AI
   pictures) and "Ask us for a price"; no plan prices until the plans are agreed
   with the leader.
4. **Where: on the platform itself, as its front page** (changed the same day;
   first it was its own host). Online, a visitor who isn't signed in opens the
   main address (`/`) and sees the landing page, with a **Sign in** button that
   goes to the platform's login page. A signed-in user opening `/` gets the
   platform's front page as now ("Welcome back", recent clients). One address,
   one thing to put online. It goes online with the platform, so the platform
   needs to run somewhere that is always on (the rented server), not this PC.
5. **Contact: a placeholder for now** (filled in on 8 December, see Still to do 1). The WhatsApp number, company name, SSM
   number and email are clearly marked placeholders, filled in before the page
   goes online.
6. **Trial companies: none named for now.** No names, logos or quotes; a spot is
   left for them once a trial company agrees in writing.

## As built (7 December 2026)

Built the same day, not committed yet.

- **Code:** `frontend/landing/` (React, using the Studio's packages in
  `frontend/node_modules`, so nothing was downloaded). `npm run dev:landing`
  in `frontend/` to work on it, `npm run build:landing` to update the built
  page in `backend/static/landing/`. All the words, English and Malay, are in
  `frontend/landing/src/copy.ts`; the contact placeholders in
  `frontend/landing/src/contact.ts`.
- **The button says "Log in"**, not "Sign in": the page it opens and the app's
  Log out both say "Log in", so the words match.
- **Server:** online, `/` shows a visitor the landing page and a logged-in user
  the front page; a company that is switched off or whose trial ended gets the
  landing page too. Only `/landing/assets/…` and `/landing/og.jpg` open without
  a login (not `/landing/index.html`, the page before the server puts its
  address in). With the page not built, `/` goes to the login as before. The
  office network is unchanged (`/` is the Studio). Tests in
  `backend/test_one_login.py` and `backend/test_visualize_online.py`.
- **Checked:** on the server in online mode with a throwaway login: landing page,
  Log in, then the front page. Laptop, tablet and phone widths, English and
  Malay. The link preview tags carry the server's address.
- **Pictures:** the hero is the sample kitchen (Unsplash) with the back wall
  traced and measured, then our own AI picture of it (from the demo video), see
  `frontend/landing/src/assets/SOURCES.md`. The four steps use drawings made
  in code: the wall as a shop drawing with the site points, the look and price,
  the AI picture, and the WhatsApp message the sales app really sends.

### Still to do

1. ~~Fill in `contact.ts`.~~ Done 8 December: UniPact Digital Solutions, registration
   no. 202603205508 (JR0194048-V) (its SSM certificate), +60 13-347 4009 (WhatsApp
   too), azizi.sahari@unipact.com.my.
2. ~~Real screenshots of the app in steps 2 and 4.~~ Done 8 December (below).
3. A Bahasa Melayu speaker reads the Malay words.
4. The demo video with a "Static Trace" title card, if it goes on the page.
5. The privacy part (client photos), after the PDPA check of the consent wording.
6. A visitor count that keeps no personal data, if wanted.
7. Goes online with the platform (rented server, domain), then check the link
   preview in WhatsApp itself.

## The logo, and more visuals (8 December 2026)

**Logo: option E, "Traced cabinet"** (chosen by the owner from six on the canvas
https://claude.ai/artifact/FVzYi5ktNogVWLtcnt9eWC): a cabinet in 3D with its
front traced and its corners marked, on a teal tile. Masters in `assets/brand/`
(for light, for dark, the app icon). It replaces the "ST" badge everywhere: the
landing page, the front page, the AI picture, login and join pages, the Studio,
the sales app (`lib/shared/widgets/static_trace_logo.dart`, its home and login
screens and its loading screen in `web/index.html`). Icons drawn by
`tool/make_brand_icons.py`: the browser tab, home screen and Android app icons.
The link preview picture (`og.jpg`) is now 1200 x 630 with the logo, the
headline and the AI picture.

**Visuals on the landing page:**
- Step 1: the wall drawing builds itself when it is seen: the wall, the
  cabinets, then each site point with its row in the table.
- Step 2: the sales app's real 3D design on a tablet, switching between the
  Japandi and Minimalist looks; the price changes with it (RM 8,446 and RM 8,955,
  the sample price list). The visitor's own tap stops the switching.
- Step 4: a short story on the client's phone, all real screens: the WhatsApp
  message, their page (company name, 3D, RM8,445.60 with SST), "I'd like to go
  ahead" and its confirm step, then "Needs you" on your front page. Play again.
- The last section: the logo builds itself.
- Every animation plays once when seen (the look switching only while seen);
  with reduced motion everything shows finished.

The screens were taken with a demo company ("Your Company Sdn Bhd") and a
made-up client ("Puan Aminah"), on this PC: `frontend/landing/src/assets/screens/SOURCES.md`
says how to take them again. Each is a small WebP (13 to 40 KB).

The Studio's Tailwind now skips `frontend/landing` (`@source not` in
`frontend/src/index.css`): without it the Studio's styles grew by the landing
page's.

Then, the same day:
- **Before/after slider** in step 3: drag (or the arrow keys) to compare the
  photo and the AI picture; it sweeps once when first seen. No new picture was
  needed: `tool/align_before_after.py` lined the AI picture up with the photo
  (it had come out enlarged 1.16 times), so the two match across the seam.
- **Hero:** after the trace, the width line draws while "3,260 mm" counts up,
  then the AI picture wipes in from the left with a line of light. The hero
  uses the lined-up pair too.
- **The usual way:** its three lines draw slowly one after another, then the
  short teal "One visit" line snaps in.

Not done: a screen recording of measuring (a video, not an animation; the raw
recording in `plan/demo-video/` would need checking for client data first).
