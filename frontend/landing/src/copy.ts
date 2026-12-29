// Every word on the landing page, in English and Bahasa Melayu. The Malay
// follows the app's own words (backend/static/visualize/i18n.js): "sebut harga",
// "gambar AI", "gambar gaya", "gambar reka bentuk", "log masuk".

export type Lang = 'en' | 'ms'

type Step = { title: string; body: string }
type QA = { q: string; a: string }

export type Copy = {
  skip: string
  nav: { how: string; team: string; trial: string; faq: string; login: string; demo: string; language: string }
  wa: { demo: string; trial: string; price: string }
  hero: {
    title: string
    body: string
    demo: string
    how: string
    note: string
    before: string
    after: string
    switchLabel: string
    wall: string
    traceCaption: string
    lookCaption: string
    altBefore: string
    altAfter: string
  }
  /** The demo video (#demo): its length is also in the emails that link to it. */
  video: { title: string; body: string; offer: string; note: string; label: string }
  problem: { title: string; usual: string; steps: { when: string; body: string }[]; withUs: string; one: string; oneBody: string }
  how: { title: string; intro: string; steps: Step[] }
  elevation: {
    label: string
    point: string
    fromLeft: string
    height: string
    window: string
    gas: string
    water: string
    drain: string
    socket: string
    hood: string
    heater: string
  }
  design: { label: string; japandi: string; minimalist: string; switchLabel: string; altJapandi: string; altMinimalist: string }
  picture: { look: string; lookBody: string; design: string; designBody: string; slider: string }
  send: {
    label: string
    greeting: string
    line1: string
    line2: string
    line3: string
    line4: string
    client: string
    clientBody: string
    chatName: string
    typing: string
    frontPage: string
    frontPageBody: string
    replay: string
    altStory: string
  }
  team: { title: string; items: Step[] }
  local: { title: string; items: string[] }
  trial: { title: string; body: string; facts: Step[]; ask: string; price: string }
  faq: { title: string; items: QA[] }
  final: { title: string; demo: string; trial: string }
  footer: {
    madeBy: (company: string, ssm: string) => string
    customer: string
    login: string
    /** The privacy note: what this page keeps (almost nothing) and who to ask. */
    privacyTitle: string
    /** Its first sentence, always shown; the rest opens with "Read more". */
    privacyShort: string
    privacy: string
    privacyAsk: string
    more: string
    less: string
  }
}

const en: Copy = {
  skip: 'Skip to the content',
  nav: {
    how: 'How it works',
    team: 'For your team',
    trial: 'Free trial',
    faq: 'Questions',
    login: 'Log in',
    demo: 'Book a demo',
    language: 'Language',
  },
  wa: {
    demo: "Hi, I'd like a demo of Static Trace for my company.",
    trial: "Hi, I'd like a free trial of Static Trace for my company.",
    price: "Hi, I'd like to know the price of Static Trace for my team.",
  },
  hero: {
    title: "Measure, design and quote the kitchen before you leave the client's house.",
    body:
      "Static Trace is the sales app for kitchen cabinet makers. Your salesperson measures the walls, designs the cabinets in 3D, shows an AI picture of the client's own kitchen and sends the quote on WhatsApp, all in one visit.",
    demo: 'Book a demo on WhatsApp',
    how: 'See how it works',
    note: 'Free for 14 days, with 20 AI pictures. No card needed.',
    before: 'Their kitchen',
    after: 'AI picture',
    switchLabel: 'Show the kitchen',
    wall: 'Back wall',
    traceCaption: 'Corners found from the photo. The tape measure has the last word.',
    lookCaption: 'Navy doors, marble-look top, brass handles',
    altBefore: "A client's old wooden kitchen, with the back wall traced and measured",
    altAfter: 'AI picture of the same kitchen with navy doors, a marble-look top and brass handles',
  },
  video: {
    title: 'See a whole visit in 83 seconds',
    body:
      "Measure the walls, design the cabinets in 3D, take a photo of the old kitchen, show the AI picture and send it to the client on WhatsApp.",
    offer: 'Want to see it live? We can show you in 15 minutes, at your showroom or on a call.',
    note: 'Recorded on an earlier version, before the app was named Static Trace. Some screens look different now.',
    label: 'Demo video of the app, 83 seconds',
  },
  problem: {
    title: "The client is keen on the day you visit. A few days later, they're comparing quotes.",
    usual: 'The usual way',
    steps: [
      { when: 'First visit', body: 'Measure with a tape and sketch on paper.' },
      { when: 'Back at the office', body: 'The designer draws it and someone prices it in Excel.' },
      { when: 'Days later', body: 'The quote and a picture go out on WhatsApp. Then you wait.' },
    ],
    withUs: 'With Static Trace',
    one: 'One visit',
    oneBody: 'Measure, design, picture and quote, while the client is still at the table.',
  },
  how: {
    title: 'How a visit goes',
    intro:
      "Four steps on a tablet or phone. Go in this order, or start with the picture to win the client's interest first.",
    steps: [
      {
        title: 'Measure',
        body:
          "Take a photo of the wall. The app finds the wall's corners by itself; your salesperson checks them and types the tape measure, which always wins. Mark the windows, doors, pipes, gas point, sockets, hood vent and water heater, so the factory doesn't have to call back.",
      },
      {
        title: 'Design',
        body:
          'Place the cabinets on the measured walls in 3D and pick the doors, top and handles. The price follows from your own price list as you go.',
      },
      {
        title: 'Picture',
        body:
          "Show an AI picture of the client's own kitchen with the new look. Before measuring, a look picture starts the conversation. After designing, a design picture is made from your design.",
      },
      {
        title: 'Quote and send',
        body:
          "The quote PDF carries your company's name, address and SST number. One WhatsApp message sends the client a link with everything.",
      },
    ],
  },
  elevation: {
    label: 'Back wall, as measured on site',
    point: 'On the wall',
    fromLeft: 'From left (mm)',
    height: 'Height (mm)',
    window: 'Window',
    gas: 'Gas point',
    water: 'Water pipe',
    drain: 'Drain',
    socket: 'Socket',
    hood: 'Hood vent hole',
    heater: 'Water heater',
  },
  design: {
    label: 'A real screen from the sales app: the price follows the look.',
    japandi: 'Japandi',
    minimalist: 'Minimalist',
    switchLabel: 'Show the look',
    altJapandi: "The sales app's 3D design screen: an L-shaped kitchen in light oak, estimate RM 8,446",
    altMinimalist: "The sales app's 3D design screen: the same kitchen in charcoal and white, estimate RM 8,955",
  },
  picture: {
    look: 'Look picture',
    lookBody: 'Before measuring: the new look on their kitchen.',
    design: 'Design picture',
    designBody: 'After designing: made from the measured walls and your cabinets.',
    slider: 'Drag to compare their kitchen and the AI picture',
  },
  send: {
    label: 'What your client sees, then what you see',
    greeting: 'Hi Puan Aminah! Here is your Japandi Natural kitchen design.',
    line1: 'Quote QT-1A2547CE30E — RM8,445.60 incl. SST',
    line2: 'This estimate holds for 30 days.',
    line3: 'View it in 3D, with the price and pictures:',
    line4: 'yourcompany.my/c/…',
    client: 'One link, not five attachments',
    clientBody:
      "The link opens a page with your company's name: the 3D design they can turn around, the price, the quote PDF and the AI pictures. When they're ready, they tap \"I'd like to go ahead\", and it shows on your front page.",
    chatName: 'Your Company Sdn Bhd',
    typing: 'typing…',
    frontPage: 'Your front page',
    frontPageBody: 'The go-ahead waits for you under "Needs you".',
    replay: 'Play again',
    altStory:
      "On the client's phone: the WhatsApp message, then their page with the 3D design and RM8,445.60. They tap \"I'd like to go ahead\", and your front page shows Puan Aminah under \"Needs you\".",
  },
  team: {
    title: 'One system for the whole company',
    items: [
      { title: 'Salesperson', body: "At the client's home, on a tablet or phone: measure, design, picture and quote." },
      { title: 'Office', body: 'The Studio on a big screen: fine-tune a design before it goes to the factory.' },
      { title: 'Owner', body: "Every client and quote in one list, your own price list, and your salespeople's logins." },
      { title: 'Factory', body: 'A cut list and a DXF drawing for the CNC, from the same design.' },
    ],
  },
  local: {
    title: 'Made for kitchen makers in Malaysia',
    items: [
      'Prices in RM, with SST on the quote.',
      "WhatsApp messages in English or Bahasa Melayu, in the client's language.",
      'Your own price list and cabinet sizes.',
      "Your company's name, address and SST number on every quote and link.",
      'Runs in the browser on Android tablets, iPads and phones, and goes on the home screen like an app.',
      'Each company sees only its own clients, quotes and prices.',
    ],
  },
  trial: {
    title: 'Try it free for 14 days',
    body:
      'Your company gets its own login, and you can invite your salespeople. No card needed. After the trial, ask us for a price for your team.',
    facts: [
      { title: '14 days', body: 'from your first login' },
      { title: '20 AI pictures', body: "of your clients' kitchens" },
      { title: 'Your team', body: 'invite your salespeople' },
    ],
    ask: 'Ask for a free trial',
    price: 'Ask us for a price',
  },
  faq: {
    title: 'Questions',
    items: [
      {
        q: 'Do we need new tablets?',
        a: 'No. It runs in the browser on Android tablets, iPads and phones, and can be added to the home screen like an app.',
      },
      {
        q: 'Is measuring from a photo accurate?',
        a: 'The photo gives a first guess of the wall. Your salesperson checks it and types the tape measure, and the typed size always wins.',
      },
      {
        q: 'Can we use our own prices and cabinet sizes?',
        a: 'Yes. Each company has its own price list, and only your admin can change it.',
      },
      {
        q: 'Who can see our clients and prices?',
        a: 'Only the people in your company. Each company has its own clients, quotes and prices.',
      },
      {
        q: 'How many AI pictures do we get?',
        a: 'The trial has 20. After that, each plan has a number of pictures a month. Ask us for the plans.',
      },
      {
        q: 'What happens when a salesperson leaves?',
        a: 'Their clients and quotes stay with your company, and their login is switched off.',
      },
      {
        q: 'Does it make drawings for the factory?',
        a: 'Yes: a cut list and a DXF file for the CNC, from the Studio.',
      },
    ],
  },
  final: {
    title: 'Show your next client their new kitchen on the first visit.',
    demo: 'Book a demo on WhatsApp',
    trial: 'Ask for a free trial',
  },
  footer: {
    madeBy: (company, ssm) => `Static Trace is made by ${company}, registration no. ${ssm}.`,
    customer: 'Already using Static Trace?',
    login: 'Log in',
    privacyTitle: 'Privacy',
    privacyShort: 'This page has no forms, no tracking and no cookies.',
    privacy:
      'It only remembers your language choice, on your own device. ' +
      'Like any website, it is sent to you by our host (Vercel) and its font by Google, who see your device\'s internet address to do so. ' +
      'If you message us on WhatsApp, we use your number and message only to reply to you.',
    privacyAsk: 'To ask what we keep about you, to correct it or to have it deleted, email',
    more: 'Read more',
    less: 'Show less',
  },
}

const ms: Copy = {
  skip: 'Langkau ke kandungan',
  nav: {
    how: 'Cara ia berfungsi',
    team: 'Untuk pasukan anda',
    trial: 'Percubaan percuma',
    faq: 'Soalan lazim',
    login: 'Log masuk',
    demo: 'Tempah demo',
    language: 'Bahasa',
  },
  wa: {
    demo: 'Hai, saya ingin demo Static Trace untuk syarikat saya.',
    trial: 'Hai, saya ingin cuba Static Trace secara percuma untuk syarikat saya.',
    price: 'Hai, saya ingin tahu harga Static Trace untuk pasukan saya.',
  },
  hero: {
    title: 'Ukur, reka dan beri sebut harga dapur sebelum anda keluar dari rumah pelanggan.',
    body:
      'Static Trace ialah aplikasi jualan untuk pembuat kabinet dapur. Jurujual anda mengukur dinding, mereka kabinet dalam 3D, menunjukkan gambar AI dapur pelanggan sendiri dan menghantar sebut harga di WhatsApp, semuanya dalam satu lawatan.',
    demo: 'Tempah demo di WhatsApp',
    how: 'Lihat cara ia berfungsi',
    note: 'Percuma selama 14 hari, dengan 20 gambar AI. Tiada kad diperlukan.',
    before: 'Dapur mereka',
    after: 'Gambar AI',
    switchLabel: 'Tunjukkan dapur',
    wall: 'Dinding belakang',
    traceCaption: 'Sudut dikesan daripada foto. Ukuran pita yang muktamad.',
    lookCaption: 'Pintu biru tua, kaunter corak marmar, pemegang loyang',
    altBefore: 'Dapur kayu lama pelanggan, dengan dinding belakang dikesan dan diukur',
    altAfter: 'Gambar AI dapur yang sama dengan pintu biru tua, kaunter corak marmar dan pemegang loyang',
  },
  video: {
    title: 'Lihat satu lawatan penuh dalam 83 saat',
    body:
      'Ukur dinding, reka kabinet dalam 3D, ambil foto dapur lama, tunjukkan gambar AI dan hantar kepada pelanggan di WhatsApp.',
    offer: 'Mahu lihat secara langsung? Kami boleh tunjukkan dalam 15 minit, di bilik pameran anda atau melalui panggilan.',
    note: 'Dirakam pada versi terdahulu, sebelum aplikasi ini dinamakan Static Trace. Beberapa skrin kini kelihatan berbeza.',
    label: 'Video demo aplikasi, 83 saat',
  },
  problem: {
    title: 'Pelanggan berminat pada hari anda datang. Beberapa hari kemudian, mereka sedang membandingkan sebut harga.',
    usual: 'Cara biasa',
    steps: [
      { when: 'Lawatan pertama', body: 'Ukur dengan pita dan lakar di atas kertas.' },
      { when: 'Kembali ke pejabat', body: 'Pereka melukisnya dan seseorang mengira harga dalam Excel.' },
      { when: 'Beberapa hari kemudian', body: 'Sebut harga dan gambar dihantar di WhatsApp. Kemudian anda menunggu.' },
    ],
    withUs: 'Dengan Static Trace',
    one: 'Satu lawatan',
    oneBody: 'Ukur, reka, gambar dan sebut harga, semasa pelanggan masih di meja.',
  },
  how: {
    title: 'Bagaimana satu lawatan berjalan',
    intro:
      'Empat langkah pada tablet atau telefon. Ikut susunan ini, atau mulakan dengan gambar untuk menarik minat pelanggan dahulu.',
    steps: [
      {
        title: 'Ukur',
        body:
          'Ambil foto dinding. Aplikasi mengesan sudut dinding dengan sendirinya; jurujual anda menyemaknya dan menaip ukuran pita, yang sentiasa diutamakan. Tandakan tingkap, pintu, paip, titik gas, soket, lubang hud dan pemanas air, supaya kilang tidak perlu menelefon semula.',
      },
      {
        title: 'Reka',
        body:
          'Letakkan kabinet pada dinding yang diukur dalam 3D dan pilih pintu, kaunter dan pemegang. Harga dikira daripada senarai harga anda sendiri semasa anda mereka.',
      },
      {
        title: 'Gambar',
        body:
          'Tunjukkan gambar AI dapur pelanggan sendiri dengan rupa baharu. Sebelum mengukur, gambar gaya memulakan perbualan. Selepas mereka, gambar reka bentuk dibuat daripada reka bentuk anda.',
      },
      {
        title: 'Sebut harga dan hantar',
        body:
          'PDF sebut harga membawa nama, alamat dan nombor SST syarikat anda. Satu mesej WhatsApp menghantar pautan dengan semuanya kepada pelanggan.',
      },
    ],
  },
  elevation: {
    label: 'Dinding belakang, seperti diukur di tapak',
    point: 'Pada dinding',
    fromLeft: 'Dari kiri (mm)',
    height: 'Tinggi (mm)',
    window: 'Tingkap',
    gas: 'Titik gas',
    water: 'Paip air',
    drain: 'Paip buangan',
    socket: 'Soket',
    hood: 'Lubang hud',
    heater: 'Pemanas air',
  },
  design: {
    label: 'Skrin sebenar daripada aplikasi jualan: harga berubah mengikut gaya.',
    japandi: 'Japandi',
    minimalist: 'Minimalist',
    switchLabel: 'Tunjukkan gaya',
    altJapandi: 'Skrin reka bentuk 3D aplikasi jualan: dapur bentuk L kayu oak cerah, anggaran RM 8,446',
    altMinimalist: 'Skrin reka bentuk 3D aplikasi jualan: dapur yang sama dalam warna arang dan putih, anggaran RM 8,955',
  },
  picture: {
    look: 'Gambar gaya',
    lookBody: 'Sebelum mengukur: rupa baharu pada dapur mereka.',
    design: 'Gambar reka bentuk',
    designBody: 'Selepas mereka: dibuat daripada dinding yang diukur dan kabinet anda.',
    slider: 'Seret untuk membandingkan dapur mereka dengan gambar AI',
  },
  send: {
    label: 'Apa yang pelanggan anda lihat, kemudian apa yang anda lihat',
    greeting: 'Hai Puan Aminah! Ini reka bentuk dapur Japandi Natural anda.',
    line1: 'Sebut harga QT-1A2547CE30E — RM8,445.60 termasuk SST',
    line2: 'Sebut harga ini sah selama 30 hari.',
    line3: 'Lihat dalam 3D, dengan harga dan gambar:',
    line4: 'syarikatanda.my/c/…',
    client: 'Satu pautan, bukan lima lampiran',
    clientBody:
      'Pautan itu membuka halaman dengan nama syarikat anda: reka bentuk 3D yang boleh dipusing, harga, PDF sebut harga dan gambar AI. Apabila mereka bersedia, mereka tekan "I\'d like to go ahead", dan ia muncul di halaman utama anda.',
    chatName: 'Your Company Sdn Bhd',
    typing: 'sedang menaip…',
    frontPage: 'Halaman utama anda',
    frontPageBody: 'Persetujuan itu menunggu anda di bawah "Needs you".',
    replay: 'Main semula',
    altStory:
      'Pada telefon pelanggan: mesej WhatsApp, kemudian halaman mereka dengan reka bentuk 3D dan RM8,445.60. Mereka tekan "I\'d like to go ahead", dan halaman utama anda menunjukkan Puan Aminah di bawah "Needs you".',
  },
  team: {
    title: 'Satu sistem untuk seluruh syarikat',
    items: [
      { title: 'Jurujual', body: 'Di rumah pelanggan, pada tablet atau telefon: ukur, reka, gambar dan sebut harga.' },
      { title: 'Pejabat', body: 'Studio pada skrin besar: perhalusi reka bentuk sebelum dihantar ke kilang.' },
      { title: 'Pemilik', body: 'Semua pelanggan dan sebut harga dalam satu senarai, senarai harga anda sendiri, dan log masuk jurujual anda.' },
      { title: 'Kilang', body: 'Senarai potongan dan lukisan DXF untuk CNC, daripada reka bentuk yang sama.' },
    ],
  },
  local: {
    title: 'Dibuat untuk pembuat dapur di Malaysia',
    items: [
      'Harga dalam RM, dengan SST pada sebut harga.',
      'Mesej WhatsApp dalam Bahasa Inggeris atau Bahasa Melayu, mengikut bahasa pelanggan.',
      'Senarai harga dan saiz kabinet anda sendiri.',
      'Nama, alamat dan nombor SST syarikat anda pada setiap sebut harga dan pautan.',
      'Berjalan dalam pelayar pada tablet Android, iPad dan telefon, dan boleh diletakkan di skrin utama seperti aplikasi.',
      'Setiap syarikat hanya melihat pelanggan, sebut harga dan harga sendiri.',
    ],
  },
  trial: {
    title: 'Cuba percuma selama 14 hari',
    body:
      'Syarikat anda mendapat log masuk sendiri, dan anda boleh menjemput jurujual anda. Tiada kad diperlukan. Selepas percubaan, tanya kami harga untuk pasukan anda.',
    facts: [
      { title: '14 hari', body: 'dari log masuk pertama anda' },
      { title: '20 gambar AI', body: 'dapur pelanggan anda' },
      { title: 'Pasukan anda', body: 'jemput jurujual anda' },
    ],
    ask: 'Minta percubaan percuma',
    price: 'Tanya harga',
  },
  faq: {
    title: 'Soalan lazim',
    items: [
      {
        q: 'Perlukah kami beli tablet baharu?',
        a: 'Tidak. Ia berjalan dalam pelayar pada tablet Android, iPad dan telefon, dan boleh ditambah ke skrin utama seperti aplikasi.',
      },
      {
        q: 'Adakah ukuran daripada foto tepat?',
        a: 'Foto memberi anggaran awal dinding. Jurujual anda menyemaknya dan menaip ukuran pita, dan saiz yang ditaip sentiasa diutamakan.',
      },
      {
        q: 'Bolehkah kami guna harga dan saiz kabinet sendiri?',
        a: 'Boleh. Setiap syarikat mempunyai senarai harga sendiri, dan hanya admin anda boleh mengubahnya.',
      },
      {
        q: 'Siapa yang boleh melihat pelanggan dan harga kami?',
        a: 'Hanya orang dalam syarikat anda. Setiap syarikat mempunyai pelanggan, sebut harga dan harga sendiri.',
      },
      {
        q: 'Berapa banyak gambar AI yang kami dapat?',
        a: 'Percubaan ada 20. Selepas itu, setiap pelan ada bilangan gambar sebulan. Tanya kami tentang pelan.',
      },
      {
        q: 'Apa berlaku apabila jurujual berhenti?',
        a: 'Pelanggan dan sebut harga mereka kekal dengan syarikat anda, dan log masuk mereka ditutup.',
      },
      {
        q: 'Adakah ia menghasilkan lukisan untuk kilang?',
        a: 'Ya: senarai potongan dan fail DXF untuk CNC, daripada Studio.',
      },
    ],
  },
  final: {
    title: 'Tunjukkan dapur baharu kepada pelanggan seterusnya pada lawatan pertama.',
    demo: 'Tempah demo di WhatsApp',
    trial: 'Minta percubaan percuma',
  },
  footer: {
    madeBy: (company, ssm) => `Static Trace dibuat oleh ${company}, no. pendaftaran ${ssm}.`,
    customer: 'Sudah menggunakan Static Trace?',
    login: 'Log masuk',
    privacyTitle: 'Privasi',
    privacyShort: 'Halaman ini tiada borang, tiada penjejakan dan tiada kuki.',
    privacy:
      'Ia hanya mengingati pilihan bahasa anda, pada peranti anda sendiri. ' +
      'Seperti mana-mana laman web, ia dihantar kepada anda oleh hos kami (Vercel) dan fonnya oleh Google, yang melihat alamat internet peranti anda untuk berbuat demikian. ' +
      'Jika anda menghantar mesej kepada kami di WhatsApp, kami menggunakan nombor dan mesej anda hanya untuk membalas anda.',
    privacyAsk: 'Untuk bertanya apa yang kami simpan tentang anda, membetulkannya atau memadamnya, e-mel',
    more: 'Baca lagi',
    less: 'Tutup',
  },
}

export const COPY: Record<Lang, Copy> = { en, ms }

/** The language the app also uses (same key as the app's own pages), else the browser's. */
export function startLang(): Lang {
  try {
    const saved = localStorage.getItem('viz-lang')
    if (saved === 'ms' || saved === 'en') return saved
  } catch {
    /* storage blocked: fall through */
  }
  return navigator.language?.toLowerCase().startsWith('ms') ? 'ms' : 'en'
}

export function saveLang(lang: Lang) {
  try {
    localStorage.setItem('viz-lang', lang)
  } catch {
    /* storage blocked: the switch still works for this visit */
  }
}
