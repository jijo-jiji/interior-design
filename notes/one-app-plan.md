# One app: the sales app with the AI picture inside it

Written 3 December 2026, on main at 86d7ba5. Updated the same day, as the steps
were built.

## Where it stands

| Step | | Pull request |
|---|---|---|
| 1. The AI picture inside the sales app | done | #7 |
| 2. One place to measure | done, but `measure.html` stays (see Step 2) | #8 |
| 3. One client list, one WhatsApp | done | #9 |
| 4. The client page, parts in any order | done | #10 |
| 5. The picture follows the measure | done, all three parts | #11 |
| 6. The AI picture screen in Flutter | later | |

The pull requests are stacked (each on the one before) and none is merged yet.
#11 also makes the sales app installable on a phone's home screen (Static Trace
icon, full screen), the step before any App Store app.

## The problem

The front page offers two apps, **Sales app** and **AI pictures**, and they
repeat each other:

| | Sales app (Flutter) | AI pictures (`backend/static/visualize`) |
|---|---|---|
| New client (name, phone) | yes | yes, again |
| Client list | yes | yes, its own |
| Measure walls | wall photo, floor plan, room size; windows and doors | typed by hand (`measure.html`); also drain pipe, water pipe, gas point, socket, hood vent hole, water heater |
| 3D | the full cabinet design | a simpler one in `measure.html` |
| Look (doors, benchtop, handles) | the Look sheet | chosen again (style, benchtop, doors, hardware) |
| Price, quote, PDF | yes | no |
| AI picture of the client's own room | no | yes |
| WhatsApp to the client | the quote message | a second message |

The server side is already joined (one login, one client file per quote, one
client link `/c/<token>`, the picture follows the quote's look and cabinet
plan). The screens are not: the sales app's "AI picture" button
(`intake_hub_screen.dart`, `_openAiPicture`) opens the visualizer in another
tab, where the salesperson sees a different app and chooses things again.

## The goal

One app, one client file, and **no fixed order**. Salespeople work both ways:

- **Picture first, as the hook**: photo of the room, pick a look, show the AI
  picture. The client is interested, then they measure, design and quote.
- **Measure first**: measure, design in 3D, quote, and show the picture to
  close.

So the client's page is a set of parts, each started from the client in any
order, each showing what it has and what it still needs:

- **Client**: name and phone, entered once, wherever the visit starts.
- **Picture**: room photo, look, AI pictures.
- **Measure**: wall photo, floor plan or room size, plus the site points.
- **Design**: 3D and Look.
- **Quote**: price, PDF.
- **Send**: one WhatsApp message, one link (3D, price, PDF, AI pictures),
  with whatever parts are done so far.

The **look is shared**, wherever it is chosen first. A look picked for the
picture becomes the design's starting look; a look changed in the design
offers a new picture ("The look changed: make a new picture?"). The **room
photo is shared** too: a photo taken for the picture can be used to measure
the wall, and a wall photo can be used for the picture.

The home screen starts a visit either way: **New client** (opens the client
page) and **Quick picture** (name, phone, photo, look, picture in one go,
then the same client page).

The front page shows one card, the sales app. The Studio stays as it is (office
work). Credits and Feedback stay in the menu.

## Steps

Each step ships on its own and leaves the app working.

### Step 1: the AI picture opens inside the sales app

- The visualizer gets an **embedded mode**, `/visualize/?p=<client>&embed=1`:
  no top bar, no client list, no client name/phone boxes, no own WhatsApp
  button. It shows the room photo (add or retake), the consent ticks, the
  picture, before/after and Save. The look comes from the quote, shown as a
  line ("Navy shaker · White quartz · Brass handles") with a "Change" that goes
  back to the sales app's Look sheet.
- The sales app opens it **inside the app**: on the web an in-page frame
  (same server, so the login cookie works), on a tablet a WebView logged in
  with the one-time code the app already makes (`browserLoginCode`).
- A **Back** button returns to the same client, and the client's card shows the
  new picture.
- It opens from two places: the client (**Picture**, any time, even before
  measuring) and the design screen (`viewer_screen.dart`, **See it in their
  room**, after Look). With no quote yet, the embedded page shows its own look
  choices, and what is picked is saved as the client's look for the design later.

Done when: a salesperson makes an AI picture first and measures after, or
designs first and makes the picture after, without a second tab, a second
login or choosing the look twice.

### Step 2: one place to measure

- The sales app's walls get the **site points** from `measure.html`: drain
  pipe, water pipe, gas point, socket, hood vent hole, water heater (each with
  floor-to and from-left in mm), next to windows and doors
  (`ObstacleType` grows from `window, door`).
- They show in the 3D, go into the quote record and the factory sheet, and
  reach the AI picture's instructions (as the visualizer's measure does now).
- ~~`measure.html` becomes read-only for old clients, then is removed.~~
  Changed: the owner found its guided steps clearer than the sales app's own
  measuring, so it stays and opens inside the sales app as "Step by step".
  Clients measured there keep their walls (a one-time conversion into the
  quote's walls).

Done when: everything Lovely Cabinet asked to note on site can be entered in
the sales app, and nobody needs `measure.html`.

### Step 3: one client list, one WhatsApp

- The visualizer's own client list and the Clients button go; its client
  pages are opened from the sales app only.
- One WhatsApp message from the sales app, in the client's language, with the
  `/c/` link. The visualizer's message and its language box for the client
  move into the sales app's send step.
- The front page's AI pictures card goes; Recent clients open the sales app at
  that client.

Done when: the front page has one way in, and a client never gets two
different messages or links.

### Step 4: the client page with parts in any order

- The client page shows Picture, Measure, Design, Quote and Send, each with
  what is done ("2 pictures", "Walls measured", "Quote RM 18,400") or
  "Not yet", and opens any of them.
- "Quick picture" next to New client on the home screen: name, phone, photo,
  look, picture, then the client page, where "Measure now" continues.
- The look and the room photo are shared between the parts (see The goal).
- Send works with whatever is done: pictures only, or pictures with a quote.

### Step 5: the picture follows the measure

Today (`plan_text` in `visualize_projects.py`) the picture gets the design only
as a sentence: the cabinet types, widths and order, upper and lower, and the
wall length. The AI usually keeps the order but does not measure, so widths
drift, and the window, pipes, gas point, socket, hood vent and water heater
are not passed at all. So there are two kinds of picture, and the app should
say which one it is:

- **Look picture** (before measuring, the hook): the new look on the client's
  own kitchen, cabinets roughly where the old ones are.
- **Design picture** (after measuring): follows the measured walls and the
  designed cabinets, so the client can trust it.

In three parts:

1. **Site points in the instructions** (quick): the windows, pipes, gas point,
   socket, hood vent and water heater from Step 2 go into the plan in words
   ("window above the sink, 1100 mm from the left; cooker hood under the vent
   hole"). As approximate as the cabinet order, but nothing is left out.
2. **A new picture when the design changes**: like a changed look, a changed
   measure or design offers "The design changed: make a picture that follows
   it?", and an older picture is marked as made before the change.
3. **The 3D design as the drawing** (the real fix): the 3D view is set to the
   room photo's own angle (the wall photo already has the wall's corners and
   size), the designed cabinets are drawn there, and that image is given to
   the AI as the shape to follow (a control image on ComfyUI, the free engine),
   with the photo for the room and the light. The AI adds the materials and the
   light; the positions and sizes come from the design. Judged on the fixed-seed
   bench like every picture change: the design picture must put each cabinet
   within a set distance of where the design has it, on the test kitchens.

Done when: a design picture of a measured kitchen shows the designed cabinets
in their places, around the real window and the gas point, and the client
page says whether a picture is a Look picture or a Design picture.

**As built (3 December 2026).** Part 3 does not need the 3D view at the photo's
angle from the sales app: on the picture page the salesperson taps the main
wall's four corners, and the server works out the camera from them and draws
each main-wall cabinet as a grey box in the photo (`visualize_drawing.py`). The
drawn photo goes to the free engine (Qwen Image Edit 2511), which is asked to
turn the boxes into real cabinets. Fixed seeds 11/22/33:

- A drawn empty room: the drawing followed the design 3 of 3, words alone 0 of 3.
- Two real Malaysian kitchens (photos not in the repo): the drawing kept the
  room 6 of 6 and put the hood and sink where designed; words alone reinvented
  one room on 2 of 3 seeds.
- Tried and left out: hiding the old cabinets first, painting them out, and
  adding the plan's words to the drawing. None stopped new wall cabinets over a
  window where the design has none; the words brought back a reinvented room.

Not yet: paid engines still get words; only the main wall is drawn; the bench
does not measure each cabinet's distance from its place yet (judged by eye).

### Step 6 (later): the AI picture screen in Flutter

- Rebuild the embedded page as a Flutter screen, using the same server API
  (`/api/visualize`, background jobs, painting mask, consent). The WebView goes.
  Only worth doing once Steps 1 to 5 have settled.

## Who does what

Dam is changing these screens every day, so split by files, not by feature:

- **Dam**: the sales app side (Flutter: `lib/features/viewer`, `intake`,
  `trace`), Steps 1 (opening and Back), 2, 3 (send step), 4.
- **Visualizer side** (`backend/static/visualize`, `backend/visualize*.py`):
  embedded mode (Step 1), the measure conversion (Step 2), removing the list
  and message (Step 3), the picture following the measure (Step 5; Dam gives
  the 3D view at the photo's angle as an image).
- Agree the embedded mode's address and what it sends back before either starts:
  `?p=<client>&embed=1`, and on Back a `postMessage({type: "viz-done", client,
  pictures})` to the sales app.

## Open questions for the owner

1. Decided 3 December: no fixed order. The picture can come first as the
   hook, or after the design.
2. Decided 3 December: Quick pictures count against the monthly picture quota
   like every other picture (each costs the same to make).
3. Still open: tablets. Is the WebView on the tablet acceptable, or must the
   tablet wait for Step 6? Nothing has been tried on the tablet yet.
4. Advised 3 December, and the owner went ahead with the home-screen app: stay
   a web app for now (installable on the home screen); build the same Flutter code as an iPhone app only when there is a
   reason (AR measuring, working offline on site, the web too slow on a phone,
   or a customer asking for the App Store).
