# Putting the visualizer online

Both ways below put **only the visualizer** online (`backend/visualize_app.py`).
The office's quotes, prices and Studio stay in `backend/main.py`, which belongs on
the office network and never online.

## Free, from this PC (for demos and the first companies)

This PC does everything: your graphics card makes the pictures for free, and a
Cloudflare quick tunnel gives the app a public `https://….trycloudflare.com`
address. You need no account and no payment.

**Limits:**
- The PC must stay on and awake, so turn off sleep while it's online.
- The address changes every time the tunnel or the PC restarts, and client links
  sent before a restart stop working.
- Cloudflare offers quick tunnels for trying things out, with no uptime promise.
- When a company signs up, move to a fixed address: a free Cloudflare account and
  your own domain, or the rented server below.

**What's needed:**
- `cloudflared` at `C:\Users\User\cloudflared\cloudflared.exe`. This is
  Cloudflare's signed release 2026.11.2, already downloaded.
- ComfyUI at `C:\Users\User\ComfyUI`.
- Accounts and client data go in `C:\Users\User\StaticTraceData`, kept apart
  from the code.

**1. Try it on this PC first** (nobody else can open it). The first time, it asks for
your company, email, name and a password (at least 10 characters, typed twice and
never shown), and makes you the owner of this server:

```powershell
powershell -ExecutionPolicy Bypass -File deploy\start_from_pc.ps1 -LocalOnly -AllowPaidEngines
```

**2. Set the limits.** Log in at <http://127.0.0.1:8013/visualize/> and open
**Credits**. Type the credit you have at OpenAI or Google, tick that engine for your
company, choose what its salespeople use, and save. Then make a picture.

**3. Add salespeople.** For a cabinet company, make a company for them first:

```powershell
powershell -ExecutionPolicy Bypass -File deploy\admin_from_pc.ps1 add-company lovely "Lovely Cabinet" --quota 50
```

```powershell
powershell -ExecutionPolicy Bypass -File deploy\admin_from_pc.ps1 add-user lovely ali@example.com --name "Ali"
```

Their boss gets `--admin` too. A company that should use a paid engine is ticked on
the Credits page.

**4. Go online.** This starts ComfyUI, the app (logins on) and the tunnel, then
prints the public address and copies it:

```powershell
powershell -ExecutionPolicy Bypass -File deploy\start_from_pc.ps1
```

Paid engines stay off. Add `-AllowPaidEngines` only if you want OpenAI or Gemini.
Their keys come from `openai.key` and `gemini.key` in the data folder, saved by you
and locked to your Windows account (the script's first lines show how). What they may
spend is in [Your credit and its limits](#paid-engines-your-credit-and-its-limits).

Running it again while it's online changes nothing and shows the address.

After pulling new code, install what it needs and restart just the app. The
address stays the same:

```powershell
python -m pip install -r backend\requirements.txt
```

```powershell
powershell -ExecutionPolicy Bypass -File deploy\start_from_pc.ps1 -AppOnly
```

**5. Go offline:**

```powershell
powershell -ExecutionPolicy Bypass -File deploy\stop_from_pc.ps1
```

It says "Offline" only when the app and every tunnel to it have really stopped.

Logs are in `C:\Users\User\StaticTraceData\logs`.

## Rented cloud server

These steps put the AI Room Visualizer on a rented Linux server with HTTPS,
logins and a nightly backup. You do the account sign-up and payment yourself;
everything after that is copy and paste.

## Before you rent: how pictures get made on a cloud server

A normal cloud server has **no graphics card**, so the free **Local GPU (ComfyUI)**
engine that runs on your PC will **not** work there. On the server, pictures come from:

- **OpenAI**: charged per picture. Check their current image prices before you
  turn it on. OpenAI may ask you to verify your organisation first.
- **Gemini**: charged per picture. It needs Google billing with credit on it.

The monthly picture limit per company (`--quota`) caps how many pictures each
company can make, which also caps what you pay the engine.

## 1. Pick a server

Choose **Ubuntu 24.04** in the **Singapore** region, the closest to Malaysia.

| Size | Rough price | Notes |
|---|---|---|
| 2 vCPU, **4 GB** memory | about US$20–24 a month (DigitalOcean, Vultr) | Recommended. The automatic cabinet outline needs about 2 GB at its peak. |
| 1 vCPU, 2 GB memory | about US$12 a month | Fine for a small trial. The setup adds swap so it won't crash, but outlines are slower when two people use it at once. |

Hetzner's cheapest plans aren't sold in Singapore any more, and its Singapore
plans now cost more than the two above. Prices change, so check the provider's
own page before paying.

When the provider asks how to log in, choose **SSH key**. To make one on this PC:

```powershell
ssh-keygen -t ed25519
```

Press Enter at each question. Then paste the contents of
`C:\Users\User\.ssh\id_ed25519.pub` (the **.pub** file only) into the provider's
"SSH key" box. Keep the file without .pub private.

## 2. Pack the app on this PC

From the repo folder:

```powershell
powershell -ExecutionPolicy Bypass -File deploy\make_bundle.ps1
```

This makes `visualizer-bundle.tgz` (about 175 MB). It contains the committed code
plus the AI model files. It never includes client photos or accounts.

## 3. Copy it to the server and set it up

Replace `SERVER_IP` with the address the provider shows:

```powershell
scp visualizer-bundle.tgz root@SERVER_IP:/root/
```

```powershell
ssh root@SERVER_IP
```

Then, on the server:

```bash
mkdir -p viz && tar -xzf visualizer-bundle.tgz -C viz && cd viz
bash deploy/setup.sh
```

The setup takes about 5 minutes. It prints the web address, for example
`https://203-0-113-5.sslip.io`. That is a free name pointing at your server, so
HTTPS works without buying a domain. If you buy a domain later, point it at the
server and run `bash deploy/setup.sh yourdomain.com`.

## 4. Make the first company and login

```bash
sudo viz-admin add-company lovely "Lovely Cabinet" --quota 100
sudo viz-admin add-user lovely boss@example.com --name "Boss" --admin
```

It asks you to type a password (at least 10 characters). Use `sudo viz-admin list`
to see everyone. Use `sudo viz-admin password <email>` to reset a password.

### Paid engines: your credit and its limits

The credit at OpenAI or Google is yours and everyone's pictures use it, so the app
stops a picture **before** it's made when it would go past a limit:

| Limit | Starts at |
|---|---|
| Credit left on the engine | you type it in; until then no paid pictures are made |
| Stop when this much credit is left | US$0.25 |
| Most to spend a day, all companies together | US$1 (about RM4.50) |
| Pictures per person a day | 5, one at a time (and 15 tries, counting the ones that fail) |
| Best quality | Medium |
| Pictures per company a month | its `quota` |

Set them on the **Credits** page, where you also see what each company spends and can
pause all paid pictures. Only the owner of the server sees it. Make yourself one:

```bash
sudo viz-admin make-owner boss@example.com
```

(On your own PC the first login is the owner already. For another:
`deploy\admin_from_pc.ps1 make-owner you@example.com`.)

After a top-up, type the new balance on that page. Every paid picture is also a line
in `pictures.jsonl` in the data folder, to check against the engine's own bill. Keep
auto-reload **off** at OpenAI and Google: then the credit you bought is the most that
can ever be spent. Only this server should use the key: what another program spends
with it isn't counted here.

The limits hold on `main.py` too, also with `VIZ_AUTH=off` (then whoever uses it is
taken as the owner).

### Paid engines: who may use them

Every company may use the free local GPU. A paid engine (OpenAI, Gemini) is
charged to **you**, so it works for a company only when both are true:

- you switched it on for that company, and
- the company has a monthly limit (`--quota`, or `viz-admin quota`).

A picture counts when it's started, so pictures started together can't go past
the limit. One that fails is given back, unless the engine may have charged for it:
it refused the photo, the connection dropped after it was sent, or the server was
stopped meanwhile. Those count, at what was held for them.

Salespeople get the engine chosen for their company. It starts as the local GPU,
which a cloud server doesn't have, so on the server choose a paid one once its
key is set (step 5). This also switches it on for the company:

```bash
sudo viz-admin engine lovely gemini
```

To only let the company's own admin choose it, under Engine settings on the page,
use `sudo viz-admin allow lovely gemini`. Take it away again with `disallow`.

## 5. Turn on a picture engine

```bash
sudo nano /etc/visualizer.env
```

Paste your key after `OPENAI_API_KEY=` or `GEMINI_API_KEY=` on the server yourself
(one or both). Never send it in a chat. Save with Ctrl+O and Enter, exit with
Ctrl+X, then restart:

```bash
sudo systemctl restart visualizer
```

Without a key, the app runs in demo mode and makes no real pictures.

OpenAI's pictures are made with `gpt-image-2.6-sunburst`. To use another of their
models, add a line `OPENAI_IMAGE_MODEL=` with its name. OpenAI retires models now and
then; the page says so when the model is gone.

## Updating after code changes

On this PC, commit and then run the make_bundle step again. Copy the new bundle
over and run setup again. It keeps accounts, client projects, keys, and anything
the app saved in its own folder; the old version stays in
`/opt/visualizer/backend.previous` until the next update:

```bash
rm -rf viz && mkdir viz && tar -xzf visualizer-bundle.tgz -C viz && cd viz && bash deploy/setup.sh
```

## Useful checks

- **App log:** `sudo journalctl -u visualizer -n 50`
- **Is it running:** `systemctl status visualizer caddy`
- **Backups:** made every night in `/var/backups/visualizer/` and kept for 14 days.
  These sit on the same server, so also turn on the provider's own backup option
  (about 20% of the server price) or copy one down now and then:

```powershell
scp root@SERVER_IP:/var/backups/visualizer/data-*.tgz .
```

## What the setup does

- Installs Python and Caddy, the web server that handles HTTPS.
- Runs the app as its own locked-down user `viz` on 127.0.0.1:8000, behind Caddy.
- Stores data in `/var/lib/visualizer` (accounts and client projects) and settings in `/etc/visualizer.env`.
- Opens only SSH and web in the firewall, and turns on automatic security updates.
