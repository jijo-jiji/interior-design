# Sales app walkthrough as a cabinet salesperson (5 December 2026)

Tried on main at 9b3fb3f, in the browser at tablet size (768×1024), with the
server started the way it runs online (`STATIC_TRACE_LOGIN=everything`) and a
test company, "UX Test Cabinets". One visit, start to finish, the "picture
first" way: Quick picture (Puan Aminah, an old wooden kitchen) → AI picture
on the PC's ComfyUI → Measure step by step (L-shape: Wall A 3600 with a
window, gas point and water pipe; Wall B 2400) → 3D design → price → Quote →
PDF → WhatsApp → the client's `/c/` link on a phone. Then the client list,
the menu and Photo of the wall.

**Overall:** the flow holds together. The client page (Picture / Measure /
Design / Quote / Send, each saying what is done) is the strongest part: I
always knew where I was and what came next. The AI picture of the client's
own kitchen looked convincing (about 3 minutes). The fixes below are about
trust: what the client sees in one place should match what they see in
another.

## Fix first (bugs a client or salesperson will hit)

**All four are fixed (5 December 2026), each checked again in the app.** Also
fixed while checking:

- Reopening a saved quote lost its look (doors, colour, backsplash), its
  pipes and points, and its wall finish. Saving it again lost them for good.
- The app's price left out Wall A's windows, but the server takes RM 50 off
  per window, so the app said RM 8,739 and the quote RM 8,685.

How:

- WhatsApp: a local `0…` number gets `60` in front, the same rule the
  visualizer uses.
- Wall A's windows and doors are kept as `wall: 1` (from that wall's left
  end, as measured). The layout keeps cabinets clear of them, the 3D draws
  them in the side wall, and its tiles stop around them. Wall A's pipes and
  points stay on Wall A.
- The design's Look sheet has **Cabinet colour** and **Handles**, the same
  choices as the picture page. A look picked for a picture carries over;
  the design's look goes back to the picture; the PDF and the client page's
  3D show it too. Tapping a style chip goes back to that style's own colours.
- The PDF, the client page and the client card give both walls of an L.

1. **WhatsApp does not open the chat for a number typed the normal way.**
   I typed `0123456789`; the link was `wa.me/0123456789`. WhatsApp needs the
   country code (`60123456789`), so the salesperson gets "invalid number"
   or an empty chat. `proposal_delivery.dart` `sendViaWhatsApp` only strips
   non-digits. Fix: a leading `0` becomes `60` (Malaysia), and a `+` number
   stays as it is. This affects every send.
2. **A window measured on Wall A disappears with no warning.** With two
   walls, `design_from_measure` (`backend/visualize_projects.py`) makes Wall B
   the main wall and takes windows only from it. Wall A's window was
   dropped: the quote has `obstacles: []`, and the 3D puts wall cabinets
   where the window is. The notes only cover a window with a missing size.
   The salesperson measured it, so it should be in the design, or at least
   flagged ("Wall A's window isn't in the 3D yet").
3. **The look picked for the picture doesn't reach the design.** I picked
   Shaker, Pure white, White quartz and Brushed brass. The 3D opened as
   "Minimalist" (charcoal base, white uppers, Calacatta). Only "Shaker"
   carried over. So the client now has a **white** kitchen in the AI picture
   and a **charcoal** one in the 3D, the PDF and their link, side by side
   on the same page. The plan says "the look is shared"; the two screens
   still use two vocabularies (Pure white / Sage / Navy… vs Japandi /
   Minimalist / Nordic / Industrial). Pick one, and have the first look
   chosen set the other.
4. **The PDF and the client page say "Wall: 2400mm" for an L-shaped
   3600 + 2400 kitchen.** The client page says "Wall: 2,400mm · Layout:
   L-Shape" and the client card says "main wall 2400 mm". A client who
   measures their own wall will think we got it wrong. Show both legs
   ("3600 + 2400 mm, L-shape").

## Smoother on site (what slows the salesperson down)

**Done (5 December 2026), checked in the app at tablet size**, except the
"left or right corner?" choice in 8: the 3D design only builds an L with
its return on the left, so offering the choice would draw the wrong
kitchen. That needs the 3D first.

- 5: "Making the picture, about 3 min… 0:12" with a bar in the button,
  from the chosen quality's time; "Taking longer than usual" past 1.5×
  (the first picture after a pause loads the AI and took over 5 minutes).
  The scroll to the picture was already there.
- 6: one-line paint help, the prompt hidden in the app, "Make 3 versions
  to choose from (about 9 min)". Bahasa Melayu updated.
- 7: "Full screen" on the before/after; inside the app's frame it fills
  the frame.
- 8: a new wall starts with the last wall's height and says so; pipes,
  gas, sockets and switches have a ring in the 3D.
- 9: the 3D shrinks to a strip while a size is typed. It grows back after
  a short wait: at once, the page jumped and the tap on "+ Next wall"
  missed.
- 10: zooming out stops at about three kitchen-lengths (a floor plan view
  allows more); a **Fit** button beside the styles.
- 11: a sent quote can be measured again, after "Revise the sent quote?".
  Saving keeps the number and the client's link. Deposit paid: locked.
- 12: "Save quote"; in "Quote saved", **Send to WhatsApp** is the main
  button, then Done.
- 13: a name or phone already in the list offers "Open their page".
- 14: the camera message floats above the buttons, and stays on the
  screen in place of the spinner.

5. **"Rendering on your GPU… 1:12".** The salesperson has no GPU, and it
   doesn't say how long. Say "Making the picture, usually about 3 minutes"
   with a progress bar. When the picture is ready, scroll to it. It appears
   far down the page, under the options.
6. **The picture page talks like an engineer.** "The local engine also
   hides the painted parts from its AI…", "Prompt sent to the AI", "Make 3
   versions at Best (~9 min)". Keep one line ("Paint the old cabinets, or
   leave it and the AI changes the whole kitchen"). Hide the prompt from
   salespeople. "Suggest cabinets" is described, but there is no button
   for it on screen.
7. **Show the picture big.** The before/after slider is the selling moment
   and the client is standing beside you. Add a full-screen button.
8. **Wall B doesn't copy Wall A's height.** It's nearly always the same
   ceiling: prefill it. Also, Wall B always turns the same way, with no
   "left or right corner?" choice, and the wall marks (gas, pipe) are tiny
   dots in the 3D.
9. **Measuring: the 3D preview takes 40% of a portrait tablet** and stays
   on screen while you type. Let it shrink to a strip while typing, or
   open it on demand.
10. **In the 3D, zooming out goes far too far** (the kitchen became a
    stamp in the middle). There is no "fit" button. Add one, and limit the
    zoom.
11. **Once the quote is sent, Measure can't be opened** ("The quote is
    sent: its sizes stay as they are"). A salesperson who typed a wrong
    size has no way out. Offer "Revise: makes a new version of the quote".
12. **After "Save & send quote", the main button is "New client".** The
    salesperson was just told "sent", but nothing has gone to the client
    yet ("Saved and sent to the office"). Rename the button "Save quote",
    and make **Send to WhatsApp** the main button in the dialog.
13. **New client always starts a new client.** If Puan Aminah calls back
    and the salesperson taps Quick picture again, they get a duplicate.
    When the name or phone matches someone in the list, offer "Already a
    client: Puan Aminah, 012-345 6789. Open?"
14. **Photo of the wall:** the red "camera not allowed" bar covers the
    shutter and gallery buttons. Raise it, or put it at the top.

## Follow-up and closing (what would make it sell more)

15. **The client list doesn't tell me who to call.** (Correction: a "Wants
    to go ahead" tag already exists; it didn't show because no test client
    had tapped it.) Show "Link opened 2×,
    last yesterday" and "Wants to go ahead" (the button on their page
    already exists), sorted so those come first, with the date sent. The
    filters (Drafts / Quotes sent / Deposit paid) are good. Add "Wants to go
    ahead".
16. **The AI picture isn't in the PDF.** It's the most persuasive thing we
    have, and the PDF is what gets forwarded to the husband or wife. Put
    the chosen picture on page 1 (the "illustration" note is already
    there).
17. **The client's 3D on their phone is much plainer** than the one on
    the tablet: grey blocks, cropped. On the client's page it sits above
    the realistic AI picture, so the plain 3D is what they judge first.
    Put the AI picture first on the client page when there is one, and
    the 3D after it.
18. **The PDF has no validity date, payment terms or company contact.**
    (Correction: these exist in the company's details; the test company
    had none filled in. Worth prompting the company admin to fill them.)
    WhatsApp says "holds for 30 days", but the PDF doesn't. Page 2 is
    almost empty (only the signature lines). Add the company's address and
    phone, the validity date and the deposit terms, and fit everything on
    one page when it fits.
19. Small: the app shows RM 9,860 and the PDF RM 9,859.97. The picture
    page title shows the quote number (`QT-1A241D5462F`) where the phone
    number would help more. "Studio" in a salesperson's menu leads to an
    office tool. "Back" is written two ways ("< Back" and "← Back").

## Seen working well

- The client page with five parts, each saying what's done. "The look
  changed since" on the picture is just right.
- "Step by step" measuring is clear: numbered sections, plain words ("Floor
  to the bottom of the window"), and the 3D grows as you type.
- The price breakdown is honest and readable, and the quote dialog is
  short (name and phone already filled in, signature optional).
- The WhatsApp message is short, in the client's language, with one link.
- The client's link: Save on each picture, other finishes to try, and "I'd
  like to go ahead", which says plainly that nothing is paid on the page.

## Not tested

The camera itself (http only, no tablet), automatic wall corners (corner
model not fetched in this checkout), Floor plan, the camera and sparkle
buttons on the 3D, the paid picture engines, a deposit, and Bahasa Melayu.

## Note for building

`flutter build web` fails on this machine's Flutter SDK with
`camera_web 0.3.5+3` (pinned in `pubspec.lock`): "The '@JS' annotation on
an extension type constructor has no effect". `camera_web 0.3.6` builds.
Done in the same change (`pubspec.lock`).
