// Bahasa Melayu for the salesperson's pages (visualizer and site measure).
// The pages are written in English; this swaps what is shown on screen, so the
// saved data (wall names, options) stays the same. The choice is kept on the
// phone. I18N.t() is for messages built in code, with {0}, {1} for values.
(function (root) {
  const BM = {
    // ─── Visualizer page ───
    '(optional). Paint the old cabinet doors and countertop, not the appliances: only the painted parts change. Leave it, and the AI changes the whole kitchen.':
      '(pilihan). Warnakan pintu kabinet lama dan kaunter, bukan perkakas: hanya bahagian yang diwarna akan berubah. Jika dibiarkan, AI akan ubah seluruh dapur.',
    '⛶ Full screen': '⛶ Skrin penuh', '✕ Close': '✕ Tutup',
    '(owner only)': '(pemilik sahaja)',
    '(admins only)': '(admin sahaja)',
    '+ New client': '+ Pelanggan baharu',
    'Studio': 'Studio',
    'Sales app': 'Aplikasi jualan',
    'Open in Studio': 'Buka dalam Studio',
    'Menu': 'Menu', 'Front page': 'Halaman utama', 'Language': 'Bahasa',
    'Your company on quotes': 'Syarikat anda pada sebut harga',
    "Shown on every quote PDF and on your clients' links, so they know who the quote is from and how to reach you.":
      'Dipaparkan pada setiap PDF sebut harga dan pautan pelanggan, supaya mereka tahu sebut harga daripada siapa dan cara menghubungi anda.',
    'Company name, as on quotes': 'Nama syarikat, seperti pada sebut harga',
    'Address': 'Alamat', 'Phone': 'Telefon', 'Website': 'Laman web', 'Quote valid (days)': 'Sah selama (hari)',
    'Company reg. no.': 'No. pendaftaran syarikat', 'SST no.': 'No. SST',
    'Your terms, e.g. deposit and payment (optional)': 'Terma anda, cth. deposit dan bayaran (pilihan)',
    'Save': 'Simpan',
    "Saved. New quotes and your clients' links show it.": 'Disimpan. Sebut harga baharu dan pautan pelanggan akan memaparkannya.',
    'The client would like to go ahead ({0}). Get in touch to confirm and arrange the deposit.':
      'Pelanggan mahu teruskan ({0}). Hubungi mereka untuk sahkan dan atur deposit.',
    'Saved photo · tap to change': 'Gambar disimpan · ketik untuk tukar',
    'Measure, design, quote and picture kitchens': 'Ukur, reka, sebut harga dan gambar dapur',
    // Inside the sales app (?embed=1)
    'See it in their room': 'Lihat di ruang mereka', 'Back': 'Kembali', 'Back to the client': 'Kembali ke pelanggan',
    'The look from the design': 'Rupa daripada reka bentuk',
    'Try another look for this picture': 'Cuba rupa lain untuk gambar ini',
    'Back takes you to the client, where you send it with the design and the quote.':
      'Kembali ke pelanggan, untuk hantar bersama reka bentuk dan sebut harga.',
    'The picture is still being made. It is saved with the client when it is ready. Go back?':
      'Gambar masih dibuat. Ia disimpan bersama pelanggan apabila siap. Kembali?',
    'Open the AI picture from a client in the sales app.': 'Buka gambar AI daripada pelanggan dalam aplikasi jualan.',
    'Design picture': 'Gambar reka bentuk',
    'Look picture': 'Gambar gaya',
    'Before the design changed': 'Sebelum reka bentuk berubah',
    // ─── Front page (/) ───
    'Welcome back': 'Selamat kembali', 'Good morning': 'Selamat pagi', 'Good afternoon': 'Selamat petang',
    'Good evening': 'Selamat malam', 'Good morning, {0}': 'Selamat pagi, {0}', 'Good afternoon, {0}': 'Selamat petang, {0}',
    'Good evening, {0}': 'Selamat malam, {0}', 'Quotes sent': 'Sebut harga dihantar', 'Trial pictures left': 'Baki gambar percubaan',
    'AI pictures this month': 'Gambar AI bulan ini', 'AI pictures left': 'Baki gambar AI',
    "Put your company's details on your quotes": 'Letak butiran syarikat anda pada sebut harga',
    'Your address, phone and SST number go on every PDF and client link, so clients know who the quote is from.':
      'Alamat, telefon dan nombor SST anda dipaparkan pada setiap PDF dan pautan pelanggan, supaya pelanggan tahu sebut harga daripada siapa.',
    'Add them now': 'Tambah sekarang', 'Needs you': 'Perlu tindakan anda', 'Open': 'Buka',
    'Open the sales app': 'Buka aplikasi jualan', 'Open AI pictures': 'Buka gambar AI', 'Open the Studio': 'Buka Studio',
    'Measure': 'Ukur', 'Design and quote': 'Reka dan sebut harga', 'AI picture of their room': 'Gambar AI dapur mereka',
    'One link for the client': 'Satu pautan untuk pelanggan', 'Recent clients': 'Pelanggan terkini', 'All clients': 'Semua pelanggan',
    'today': 'hari ini', 'yesterday': 'semalam', '{0} days ago': '{0} hari lalu', 'Unnamed client': 'Pelanggan tanpa nama',
    'Would like to go ahead · {0}': 'Mahu teruskan · {0}', 'Call {0}': 'Telefon {0}', 'Open the quote': 'Buka sebut harga',
    'No clients yet': 'Belum ada pelanggan',
    'Start one in the sales app: measure the kitchen, then send the quote.':
      'Mulakan dalam aplikasi jualan: ukur dapur, kemudian hantar sebut harga.',
    'No quote yet': 'Belum ada sebut harga', '1 picture': '1 gambar', '{0} pictures': '{0} gambar', 'Pictures': 'Gambar',
    'Quote': 'Sebut harga', 'Open {0}': 'Buka {0}', 'Trial pictures': 'Gambar percubaan',
    'Pictures this month': 'Gambar bulan ini', 'Pictures left': 'Baki gambar', 'Wants to go ahead': 'Mahu teruskan',
    'What would you like to do?': 'Apa yang anda mahu buat?',
    'Every client is in one list: their measure, 3D design, quote and AI pictures.':
      'Semua pelanggan dalam satu senarai: ukuran, reka bentuk 3D, sebut harga dan gambar AI mereka.',
    "At the client's home": 'Di rumah pelanggan',
    'Clients and pictures': 'Pelanggan dan gambar',
    'At the office': 'Di pejabat',
    'AI pictures': 'Gambar AI',
    'Measure the kitchen, design it in 3D and send the quote on WhatsApp.':
      'Ukur dapur, reka dalam 3D dan hantar sebut harga melalui WhatsApp.',
    "See the new cabinets in the client's own room, following their quote.":
      'Lihat kabinet baharu dalam dapur pelanggan sendiri, ikut sebut harga mereka.',
    'Fine-tune a design on a big screen, and keep your price list.':
      'Kemaskan reka bentuk pada skrin besar, dan urus senarai harga anda.',
    'On a tablet, open the sales app from its icon, or add this page to the home screen.':
      'Di tablet, buka aplikasi jualan dari ikonnya, atau tambah halaman ini ke skrin utama.',
    'Draw the design on the photo': 'Lukis reka bentuk pada gambar',
    'The AI follows a drawing far better than words. Tap the 4 corners of the main wall, where the cabinets go: ceiling left, ceiling right, floor right, floor left.':
      'AI ikut lukisan jauh lebih baik daripada kata-kata. Ketik 4 penjuru dinding utama, tempat kabinet dipasang: siling kiri, siling kanan, lantai kanan, lantai kiri.',
    'Mark the corners': 'Tanda penjuru', 'Mark again': 'Tanda semula',
    'The design is drawn in. Design pictures follow this drawing (on the free engine).':
      'Reka bentuk sudah dilukis. Gambar reka bentuk ikut lukisan ini (pada enjin percuma).',
    'Not marked yet: design pictures follow the words above.': 'Belum ditanda: gambar reka bentuk ikut kata-kata di atas.',
    'Tap the {0} corner.': 'Ketik penjuru {0}.',
    'ceiling left': 'siling kiri', 'ceiling right': 'siling kanan', 'floor right': 'lantai kanan', 'floor left': 'lantai kiri',
    'Drawing the design…': 'Melukis reka bentuk…',
    'Is this picture good?': 'Gambar ini bagus?', '👍 Good': '👍 Bagus', '👎 Bad': '👎 Tak bagus',
    'What is wrong? Tick all that fit.': 'Apa yang salah? Tanda semua yang berkenaan.',
    'Cabinets in the wrong place': 'Kabinet di tempat salah', 'The room changed': 'Bilik berubah',
    'Looks fake': 'Nampak palsu', 'Old cabinets still there': 'Kabinet lama masih ada',
    'Wrong colour or style': 'Warna atau gaya salah', 'Something else': 'Lain-lain',
    'Anything else? (optional)': 'Ada lagi? (pilihan)', 'Thanks, saved.': 'Terima kasih, disimpan.',
    'Design picture: it follows the measured design:': 'Gambar reka bentuk: ikut reka bentuk yang diukur:',
    'Quote {0} · RM {1}': 'Sebut harga {0} · RM {1}',
    'Delete the photo and all {0} pictures of {1}? The client and quote {2} stay. This cannot be undone.':
      'Padam gambar dapur dan kesemua {0} gambar {1}? Pelanggan dan sebut harga {2} kekal. Ini tidak boleh dibatalkan.',
    ' It shows the design, the price and the pictures.': ' Ia tunjuk reka bentuk, harga dan gambar.',
    '1 · Room photo': '1 · Gambar dapur',
    '2 · Door style': '2 · Jenis pintu',
    '3 · Colour / finish': '3 · Warna / kemasan',
    '4 · Countertop': '4 · Kaunter (table top)',
    '5 · Handles': '5 · Pemegang',
    'AI Visualizer': 'Visualizer AI',
    'AI engine': 'Enjin AI',
    'AI visual is for illustration. Final sizes and door layout follow the approved 3D design and quote.':
      'Gambar AI ini sebagai gambaran sahaja. Saiz sebenar dan susunan pintu ikut reka bentuk 3D dan sebut harga yang diluluskan.',
    'Add a new kitchen': 'Pasang dapur baharu',
    'Add a room photo first': 'Tambah gambar dapur dahulu',
    'After': 'Selepas', 'Before': 'Sebelum', 'Before → After': 'Sebelum → Selepas',
    'Brush': 'Berus', 'Clear': 'Kosongkan', 'Client': 'Pelanggan', 'Clients': 'Pelanggan',
    'Cloud · paid · fast': 'Awan · berbayar · laju',
    'Copy client link': 'Salin pautan pelanggan',
    'Delete this client': 'Padam pelanggan ini',
    'Demo mode': 'Mod demo',
    'Demo mode: set OPENAI_API_KEY on the server to generate real images.': 'Mod demo: ini bukan gambar sebenar. Pemilik perlu pasang enjin gambar dahulu.',
    'Download after only': 'Muat turun gambar selepas sahaja',
    'Drag the slider to compare the room before and after.': 'Seret garisan untuk banding sebelum dan selepas.',
    'Each version is a different try. They appear one by one; tap one to show it.': 'Setiap versi ialah cubaan berbeza. Ia muncul satu demi satu; ketik untuk tunjuk.',
    'Empty room': 'Bilik kosong',
    'Room with furniture': 'Bilik ada perabot',
    'Clear it, add a kitchen': 'Kosongkan, pasang dapur',
    'Engine settings': 'Tetapan enjin',
    'Tap': 'Ketik',
    'Tap each door, drawer, side panel and countertop. Wrong piece? Undo takes back the last tap. Use Paint and Erase for small fixes.':
      'Ketik setiap pintu, laci, panel sisi dan kaunter. Tersalah? Buat asal membatalkan ketikan terakhir. Guna Warna dan Padam untuk pembetulan kecil.',
    'Finding the cabinet…': 'Mencari kabinet…',
    'Could not find the cabinet.': 'Kabinet tidak dijumpai.',
    'Nothing new there. Tap another piece, or use Paint.': 'Tiada yang baharu di situ. Ketik bahagian lain, atau guna Warna.',
    'Tapping is not set up on this server. Paint the cabinets instead.': 'Ketik belum disediakan pada pelayan ini. Warnakan kabinet sahaja.',
    'Erase': 'Padam', 'Undo': 'Buat asal',
    'One finger paints. Use two fingers to scroll, or to zoom in on small parts. A slip? Undo takes back the last stroke.':
      'Satu jari untuk mewarna. Guna dua jari untuk skrol, atau zum untuk bahagian kecil. Tersilap? "Buat asal" padam lorekan terakhir.',
    'Every picture is saved under this client. Open old clients from': 'Setiap gambar disimpan di bawah pelanggan ini. Buka pelanggan lama dari',
    'Every picture is saved under this client. Find them in the sales app, under Clients.': 'Setiap gambar disimpan di bawah pelanggan ini. Cari mereka dalam aplikasi jualan, di bawah Pelanggan.',
    'Send it from the sales app: open this client under': 'Hantar dari aplikasi jualan: buka pelanggan ini di bawah',
    '. The client gets one message, with the pictures, and the design and quote when there are any.': '. Pelanggan dapat satu mesej, dengan gambar, serta reka bentuk dan sebut harga jika ada.',
    'at the top.': 'di atas.',
    'Extra notes (optional)': 'Nota tambahan (pilihan)',
    'FLUX Kontext (non-commercial)': 'FLUX Kontext (bukan komersial)',
    'Qwen Image Edit (commercial OK)': 'Qwen Image Edit (boleh komersial)',
    'Generate visual': 'Buat gambar',
    'Google Gemini (paid per picture)': 'Google Gemini (bayar setiap gambar)',
    'OpenAI (paid per picture)': 'OpenAI (bayar setiap gambar)',
    'Local GPU (free, the PC must be on)': 'GPU sendiri (percuma, PC mesti hidup)',
    'High (best for closing)': 'Tinggi (terbaik untuk tutup jualan)',
    'Low (fast, cheapest)': 'Rendah (laju, paling murah)',
    'Medium': 'Sederhana', 'Quality': 'Kualiti', 'Local model': 'Model tempatan',
    'Log out': 'Log keluar',
    'Make 3 versions to choose from (about 9 min)': 'Buat 3 versi untuk dipilih (kira-kira 9 min)',
    'Measure walls (3D)': 'Ukur dinding (3D)',
    'Measured every wall? The app lays out the cabinets from these sizes.': 'Sudah ukur semua dinding? Aplikasi akan susun kabinet daripada saiz ini.',
    'Done · see the 3D design': 'Siap · lihat reka bentuk 3D',
    'Measure the length of {0} first.': 'Ukur panjang {0} dahulu.',
    'Nothing painted: the AI will edit the whole photo.': 'Tiada yang diwarna: AI akan ubah seluruh gambar.',
    'Old kitchen': 'Dapur lama',
    'Open WhatsApp chat': 'Buka chat WhatsApp',
    'Send on WhatsApp': 'Hantar di WhatsApp',
    'Paint': 'Warna',
    'Paint over the cabinets and countertop': 'Warnakan atas kabinet dan kaunter',
    'Prompt sent to the AI': 'Arahan yang dihantar ke AI',
    'Replace existing cabinets': 'Ganti kabinet sedia ada',
    'See new cabinets in your own room': 'Lihat kabinet baharu di dapur sendiri',
    'Send to the client': 'Hantar kepada pelanggan',
    'Share before / after': 'Kongsi gambar sebelum / selepas',
    'Suggest cabinets': 'Cadang kabinet',
    'Tall photo: landscape photos give the most faithful result.': 'Gambar menegak: gambar melintang beri hasil paling tepat.',
    "Tap to upload or drop a photo of the client's kitchen": 'Ketik untuk muat naik gambar dapur pelanggan',
    'This is the one I chose': 'Ini yang saya pilih',
    'Try another variation': 'Cuba versi lain',
    'Upload a room photo, pick the options, and generate.': 'Muat naik gambar dapur, pilih pilihan, dan buat gambar.',
    "What's in the photo?": 'Apa dalam gambar?',
    'Your GPU · free · slow': 'GPU anda · percuma · perlahan',
    'Your company name on the picture': 'Nama syarikat anda pada gambar',
    'Company name (the client sees it)': 'Nama syarikat (pelanggan nampak)',
    "Client's language": 'Bahasa pelanggan',
    "Your salespeople's pictures are made with": 'Gambar jurujual anda dibuat dengan',
    'More': 'Lagi',
    // engine status (the ● / ○ in front is kept as it is)
    'No key (demo)': 'Tiada kunci (demo)', 'Not running': 'Tidak berjalan', 'Key set': 'Kunci dipasang',
    'Running': 'Berjalan', 'No key': 'Tiada kunci',
    'Not switched on for your company': 'Belum dibuka untuk syarikat anda',
    "This engine isn't switched on for your company. Ask the owner of this server.":
      'Enjin ini belum dibuka untuk syarikat anda. Tanya pemilik pelayan ini.',
    'Paid pictures need a monthly limit first. Ask the owner of this server to set one.':
      'Gambar berbayar perlu had bulanan dahulu. Minta pemilik pelayan ini tetapkan.',
    // box hints
    'Client name': 'Nama pelanggan', 'Phone (WhatsApp)': 'Telefon (WhatsApp)', 'Search name or phone': 'Cari nama atau telefon',
    'e.g. tall pantry on the left, open shelf above the sink': 'cth. pantri tinggi di kiri, rak terbuka atas sinki',
    'e.g. aircond pipe': 'cth. paip aircond',
    'Pictures are off · ask your boss': 'Gambar ditutup · tanya bos anda',
    'Walls measured · tap to add the room photo': 'Dinding sudah diukur · ketik untuk tambah gambar dapur',
    'Saved photo · tap to change (starts a new project)': 'Gambar disimpan · ketik untuk tukar (mula projek baharu)',
    'Mask ready: only the painted parts will change.': 'Siap: hanya bahagian yang diwarna akan berubah.',
    'Credits': 'Kredit',
    'Feedback': 'Maklum balas',
    'Tell us what you think': 'Beritahu kami pendapat anda',
    "What works, what doesn't, what you'd want. It goes straight to us.": 'Apa yang berjalan baik, apa yang tidak, apa yang anda mahu. Terus sampai kepada kami.',
    'Close': 'Tutup', 'Send': 'Hantar',
    'Thank you, it reached us.': 'Terima kasih, sudah sampai kepada kami.',
    'Write something first.': 'Tulis sesuatu dahulu.',
    'No photo at hand? Try one of ours:': 'Tiada gambar? Cuba gambar kami:',
    'Ask the client first': 'Tanya pelanggan dahulu',
    'The client agreed their photo may be sent to {0} to make the picture.': 'Pelanggan setuju gambar mereka dihantar kepada {0} untuk membuat gambaran.',
    "Optional: they also agreed we may use it to train our own AI. It stays on our server, is never sold or shared, and is removed if they ask.":
      'Pilihan: mereka juga setuju kami guna gambar ini untuk melatih AI kami sendiri. Ia kekal di pelayan kami, tidak dijual atau dikongsi, dan dipadam jika mereka minta.',
    'This is our sample photo, so no client needs to agree.': 'Ini gambar contoh kami, jadi tiada pelanggan perlu bersetuju.',
    'Tick that the client agreed first': 'Tanda dahulu bahawa pelanggan setuju',
    'First tick that the client agreed to their photo being sent to OpenAI.': 'Tanda dahulu bahawa pelanggan setuju gambar mereka dihantar kepada OpenAI.',
    'First tick that the client agreed to their photo being sent to Google.': 'Tanda dahulu bahawa pelanggan setuju gambar mereka dihantar kepada Google.',
    'Invite a salesperson': 'Jemput jurujual',
    'They get a link to choose their own password. It works once, for 7 days.': 'Mereka dapat pautan untuk memilih kata laluan sendiri. Ia boleh digunakan sekali, selama 7 hari.',
    'Their email': 'E-mel mereka', 'Their name': 'Nama mereka', 'Make the link': 'Buat pautan',
    'Link copied. Send it to them: {0}': 'Pautan disalin. Hantar kepada mereka: {0}',
    'Send this link to them: {0}': 'Hantar pautan ini kepada mereka: {0}',
    "That email doesn't look right.": 'E-mel itu tidak betul.',
    'That email has a login already.': 'E-mel itu sudah ada log masuk.',
    'Only the company\'s admin can invite people.': 'Hanya admin syarikat boleh menjemput orang.',
    'Switch off client link': 'Matikan pautan pelanggan',
    'The client link is off. Sending again makes a new one.': 'Pautan pelanggan dimatikan. Menghantar semula akan membuat pautan baharu.',
    'It works until {0}.': 'Ia berfungsi sehingga {0}.',
    'Trial · {0} of {1} pictures left · until {2}': 'Percubaan · {0} daripada {1} gambar lagi · sehingga {2}',
    'Trial · {0} of {1} pictures left': 'Percubaan · {0} daripada {1} gambar lagi',
    'Trial · all {0} pictures are used. Ask the person who invited you for more.': 'Percubaan · semua {0} gambar sudah digunakan. Minta orang yang menjemput anda untuk tambah.',
    'This trial has ended.': 'Percubaan ini sudah tamat.',
    // join page
    'Opening your invitation…': 'Membuka jemputan anda…',
    'Welcome': 'Selamat datang', 'Welcome, {0}': 'Selamat datang, {0}',
    'Choose a password to log in with from now on.': 'Pilih kata laluan untuk log masuk mulai sekarang.',
    'Password (at least 10 characters)': 'Kata laluan (sekurang-kurangnya 10 aksara)',
    'Type it again': 'Taip sekali lagi', 'Start': 'Mula',
    'Your trial: {0} pictures, until {1}.': 'Percubaan anda: {0} gambar, sehingga {1}.',
    'Your trial: {0} pictures over {1} days, from today.': 'Percubaan anda: {0} gambar dalam {1} hari, mulai hari ini.',
    "The two passwords aren't the same.": 'Dua kata laluan itu tidak sama.',
    'The password needs at least 10 characters.': 'Kata laluan perlu sekurang-kurangnya 10 aksara.',
    'This link has expired or was used already. Ask for a new one.': 'Pautan ini sudah tamat atau sudah digunakan. Minta pautan baharu.',
    'That email has a login already. Log in instead.': 'E-mel itu sudah ada log masuk. Sila log masuk.',
    'That did not work. Try again.': 'Tidak berjaya. Cuba lagi.',
    'Log in': 'Log masuk',
    'if you have a password already.': 'jika anda sudah ada kata laluan.',
    ' · {0}/{1} pictures': ' · {0}/{1} gambar', ' · {0} left today': ' · {0} lagi hari ini',
    '{0} of your {1} pictures left today': '{0} daripada {1} gambar anda masih ada hari ini',
    'No pictures for now': 'Tiada gambar buat masa ini',
    'AI pictures are paused by the owner of this server.': 'Gambar AI dihentikan sementara oleh pemilik pelayan ini.',
    "AI pictures aren't set up yet. Ask the owner of this server.": 'Gambar AI belum disediakan. Tanya pemilik pelayan ini.',
    'Wait for your picture to finish first.': 'Tunggu gambar anda siap dahulu.',
    'The AI credit is almost used up. Ask the owner of this server to top up.': 'Kredit AI hampir habis. Minta pemilik pelayan ini tambah nilai.',
    "Today's AI budget is used up. You can make more tomorrow.": 'Bajet AI hari ini sudah habis. Boleh buat lagi esok.',
    "Type this engine's credit on the Credits page first.": 'Taip kredit enjin ini di halaman Kredit dahulu.',
    "There isn't enough credit left for this picture. Top up, then type the new balance on the Credits page.": 'Kredit tidak cukup untuk gambar ini. Tambah nilai, kemudian taip baki baharu di halaman Kredit.',
    'Too many tries failed today. Ask the owner of this server, or try again tomorrow.': 'Terlalu banyak cubaan gagal hari ini. Tanya pemilik pelayan ini, atau cuba lagi esok.',
    'The Google account has no credit left. Ask the owner of this server.': 'Akaun Google kehabisan kredit. Tanya pemilik pelayan ini.',
    "OpenAI didn't accept the key on the server. Ask the owner of this server.": 'OpenAI tidak terima kunci di pelayan. Tanya pemilik pelayan ini.',
    'The OpenAI account has no credit left. Ask the owner of this server.': 'Akaun OpenAI kehabisan kredit. Tanya pemilik pelayan ini.',
    'OpenAI is busy. Try again in a minute.': 'OpenAI sibuk. Cuba lagi sebentar.',
    'OpenAI refused this photo or note. Try another photo or other words.': 'OpenAI menolak gambar atau nota ini. Cuba gambar atau ayat lain.',
    "OpenAI can't be reached. Try again.": 'OpenAI tidak dapat dihubungi. Cuba lagi.',
    'OpenAI answered without a picture.': 'OpenAI menjawab tanpa gambar.',
    'Gemini answered without a picture (it may have refused the photo).': 'Gemini menjawab tanpa gambar (mungkin ia menolak gambar ini).',
    "Painting doesn't work on this server yet (numpy and scipy aren't installed). Clear the painting, or ask the owner of this server.": 'Warna belum boleh digunakan di pelayan ini (numpy dan scipy belum dipasang). Padam warna, atau tanya pemilik pelayan ini.',
    'This photo is too long and narrow for OpenAI. Crop it first.': 'Gambar ini terlalu panjang untuk OpenAI. Potong dahulu.',
    'Finding the cabinets…': 'Mencari kabinet…',
    'No cabinets found: paint them yourself, or leave it blank to edit the whole photo.': 'Tiada kabinet dijumpai: warnakan sendiri, atau biarkan kosong untuk ubah seluruh gambar.',
    'Shared.': 'Dikongsi.',
    'Make a picture first.': 'Buat gambar dahulu.',
    'Saving…': 'Menyimpan…', 'Saved': 'Disimpan', 'Not saved': 'Tidak disimpan',
    'Could not reach the server.': 'Tidak dapat sambung ke pelayan.',
    'The connection timed out. Try again.': 'Sambungan tamat masa. Cuba lagi.',
    'The server could not be reached. Check the connection and try again.': 'Tidak dapat sambung ke pelayan. Semak sambungan dan cuba lagi.',
    'Generation failed.': 'Gambar gagal dibuat.',
    'The picture could not be made. Try again.': 'Gambar tidak dapat dibuat. Cuba lagi.',
    'This picture job is not known (the server may have restarted).': 'Gambar ini tidak dijumpai (pelayan mungkin dimulakan semula).',
    'Wait for the picture being made to finish first.': 'Tunggu gambar yang sedang dibuat siap dahulu.',
    'Add your company name above, so the client knows who sent it.': 'Tambah nama syarikat anda di atas, supaya pelanggan tahu siapa yang hantar.',
    'Make a picture first. The link would show the client an empty page.': 'Buat gambar dahulu. Pautan ini akan tunjuk halaman kosong kepada pelanggan.',
    'This demo picture is not saved, so it cannot be sent. The owner needs to turn on a picture engine.': 'Gambar demo ini tidak disimpan, jadi tidak boleh dihantar. Pemilik perlu pasang enjin gambar.',
    // option names (shared with the measure page)
    'Shaker': 'Shaker', 'Flat modern': 'Rata moden', 'Fluted timber': 'Kayu beralur', 'Fluted': 'Beralur',
    'Glass display': 'Pintu kaca', 'Glass uppers': 'Kaca di atas',
    'Pure white': 'Putih bersih', 'Sage green': 'Hijau sage', 'Navy blue': 'Biru navy', 'Light oak': 'Oak cerah',
    'Walnut': 'Walnut', 'Charcoal': 'Kelabu arang',
    'White quartz': 'Kuarza putih', 'Black granite': 'Granit hitam', 'Oak block': 'Blok oak', 'Concrete': 'Konkrit',
    'Brushed brass': 'Loyang berus', 'Matte black': 'Hitam matte', 'Stainless': 'Keluli tahan karat', 'Handleless': 'Tanpa pemegang',

    // ─── Site measure page ───
    '← Back': '← Kembali', 'All sizes in mm': 'Semua saiz dalam mm',
    '+ Add window': '+ Tambah tingkap', '+ Next wall': '+ Dinding seterusnya',
    '+ Water pipe': '+ Paip air', '+ Drain pipe': '+ Paip buangan', '+ Socket': '+ Soket', '+ Switch': '+ Suis',
    '+ Gas point': '+ Titik gas', '+ Hood vent hole': '+ Lubang ekzos hud', '+ Water heater': '+ Pemanas air',
    '+ Beam': '+ Rasuk', '+ Column / pillar': '+ Tiang', '+ Door': '+ Pintu', '+ Other': '+ Lain-lain',
    '1 · Wall length': '1 · Panjang dinding', '2 · Wall height': '2 · Tinggi dinding', '3 · Windows': '3 · Tingkap',
    '4 · Other things on the wall': '4 · Benda lain di dinding',
    'Corner to corner, along the floor.': 'Bucu ke bucu, sepanjang lantai.',
    'Floor to ceiling.': 'Lantai ke siling.',
    'Floor to the bottom of the window, then its size.': 'Lantai ke bawah tingkap, kemudian saiznya.',
    'Pipes, sockets, gas, anything the cabinets must go around.': 'Paip, soket, gas, apa saja yang kabinet perlu elak.',
    'Measure the walls in order going around the kitchen. Each new wall starts at the corner where the last one ends.':
      'Ukur dinding ikut turutan keliling dapur. Setiap dinding baharu bermula di bucu tempat dinding sebelumnya berakhir.',
    'Facing Wall A, Wall B is at its': 'Menghadap Dinding A, Dinding B berada di',
    '← left end': '← hujung kiri', 'right end →': 'hujung kanan →',
    'Length': 'Panjang', 'Height': 'Tinggi', 'Width': 'Lebar', 'Remove': 'Buang', 'Window': 'Tingkap',
    'Floor to window bottom': 'Lantai ke bawah tingkap', 'From left corner': 'Dari bucu kiri',
    'Window width': 'Lebar tingkap', 'Window height': 'Tinggi tingkap',
    'Water pipe': 'Paip air', 'Drain pipe': 'Paip buangan', 'Socket': 'Soket', 'Switch': 'Suis', 'Gas point': 'Titik gas',
    'Hood vent hole': 'Lubang ekzos hud', 'Water heater': 'Pemanas air', 'Beam': 'Rasuk', 'Column / pillar': 'Tiang',
    'Door': 'Pintu', 'Other': 'Lain-lain',
    'Floor to pipe': 'Lantai ke paip', 'Pipe size (Ø)': 'Saiz paip (Ø)', 'Floor to drain': 'Lantai ke paip buangan',
    'Drain size (Ø)': 'Saiz paip buangan (Ø)', 'Floor to socket (centre)': 'Lantai ke soket (tengah)',
    'From left corner (centre)': 'Dari bucu kiri (tengah)', 'Floor to switch (centre)': 'Lantai ke suis (tengah)',
    'Floor to gas point': 'Lantai ke titik gas', 'Floor to vent hole (centre)': 'Lantai ke lubang ekzos (tengah)',
    'Hole size (Ø)': 'Saiz lubang (Ø)', 'Floor to heater bottom': 'Lantai ke bawah pemanas',
    'From left corner to heater': 'Dari bucu kiri ke pemanas', 'Sticks out from wall': 'Terkeluar dari dinding',
    'Floor to beam bottom': 'Lantai ke bawah rasuk', 'Beam depth (drop)': 'Dalam rasuk (turun dari siling)',
    'From left corner (empty = whole wall)': 'Dari bucu kiri (kosong = seluruh dinding)',
    'Length (empty = whole wall)': 'Panjang (kosong = seluruh dinding)',
    'From left corner to column': 'Dari bucu kiri ke tiang', 'Column width': 'Lebar tiang',
    'From left corner to door': 'Dari bucu kiri ke pintu', 'Door width': 'Lebar pintu', 'Door height': 'Tinggi pintu',
    'Floor to it (bottom)': 'Lantai ke bawahnya', 'What is it?': 'Apakah itu?',
    '3D view': 'Pandangan 3D', 'Front view': 'Pandangan depan', 'Hide': 'Sorok', 'Show 3D': 'Tunjuk 3D',
    'Cabinets on the walls': 'Kabinet di dinding', 'Show in 3D': 'Tunjuk dalam 3D',
    'Placed for you from the measurements: the sink goes on the drain, the hob under the hood vent, and nothing goes over doors, low windows or columns.':
      'Diletak untuk anda dari ukuran: sinki di atas paip buangan, hob di bawah lubang ekzos hud, dan tiada kabinet di depan pintu, tingkap rendah atau tiang.',
    'Worktop height': 'Tinggi kaunter', 'Wall cabinets from floor': 'Kabinet atas dari lantai',
    'Wall cabinet height': 'Tinggi kabinet atas',
    'Doors': 'Pintu', 'Colour': 'Warna', 'Worktop': 'Kaunter', 'Handles': 'Pemegang',
    'Base': 'Bawah', 'Base:': 'Bawah:', 'Upper': 'Atas', 'Upper:': 'Atas:', 'Fridge': 'Peti sejuk',
    'none': 'tiada', 'left end': 'hujung kiri', 'right end': 'hujung kanan',
    'Measure the length first.': 'Ukur panjang dahulu.',
    'sink': 'sinki', 'hob': 'hob', 'corner': 'sudut', 'filler': 'pengisi', 'fridge': 'peti sejuk', 'hood': 'hud',
    'No drain or water pipe measured, so no sink cabinet was placed.': 'Tiada paip buangan atau paip air diukur, jadi kabinet sinki tidak diletak.',

    // ─── Messages built in code ───
    'Saved as {0} · {1} picture': 'Disimpan sebagai {0} · {1} gambar',
    'Saved as {0} · {1} pictures': 'Disimpan sebagai {0} · {1} gambar',
    'Link copied: {0}': 'Pautan disalin: {0}',
    'Client link: {0}': 'Pautan pelanggan: {0}',
    ' (It shows every picture until you tick "This is the one I chose".)': ' (Ia tunjuk semua gambar sehingga anda tanda "Ini yang saya pilih".)',
    'Saved {0}. Open the WhatsApp chat and attach it.': 'Disimpan {0}. Buka chat WhatsApp dan lampirkan.',
    'Saved {0}. Attach it in WhatsApp.': 'Disimpan {0}. Lampirkan di WhatsApp.',
    'Could not make the picture: {0}': 'Tidak dapat buat gambar: {0}',
    'Delete {0} and all {1} pictures? This cannot be undone.': 'Padam {0} dan semua {1} gambar? Ini tidak boleh dibatalkan.',
    'Delete {0} and everything measured on it?': 'Padam {0} dan semua ukuran padanya?',
    '{0} base and {1} wall cabinets · worktop {2} m': '{0} kabinet bawah dan {1} kabinet atas · kaunter {2} m',
    ' · {0} filler panel': ' · {0} panel pengisi', ' · {0} filler panels': ' · {0} panel pengisi',
    'Open a client in the visualizer first, then tap "Measure walls".': 'Buka pelanggan di visualizer dahulu, kemudian ketik "Ukur dinding".',
  };

  // Texts with names or numbers in them. Each gives the Malay for a match.
  const W = s => toMs(s);  // wall names and item labels inside a sentence
  const LR = s => ({ left: 'kiri', right: 'kanan' })[s] || s;
  const PATTERNS = [
    [/^Wall ([A-H])$/, m => `Dinding ${m[1]}`],
    [/^Wall ([A-H]) · (\d+)$/, m => `Dinding ${m[1]} · ${m[2]}`],
    [/^Delete Wall ([A-H])$/, m => `Padam Dinding ${m[1]}`],
    [/^Window (\d+)$/, m => `Tingkap ${m[1]}`],
    [/^Version (\d+)$/, m => `Versi ${m[1]}`],
    [/^Site measure · (.+)$/, m => `Ukuran tapak · ${m[1]}`],
    [/^(.+) · tap to change$/, m => `${m[1]} · ketik untuk tukar`],
    [/^(.*?)(\d+) pictures? · (today|yesterday|(\d+) days ago)$/,
      m => `${m[1]}${m[2]} gambar · ${m[3] === 'today' ? 'hari ini' : m[3] === 'yesterday' ? 'semalam' : m[4] + ' hari lalu'}`],
    [/^Generating… (\d+:\d+)$/, m => `Sedang buat… ${m[1]}`],
    [/^Making the picture, about ([\d.]+) min… (\d+:\d+)$/, m => `Sedang buat gambar, kira-kira ${m[1]} min… ${m[2]}`],
    [/^Floor to ceiling\. Same as (.+): change it if this wall is different\.$/, m => `Lantai ke siling. Sama seperti ${W(m[1])}: tukar jika dinding ini berbeza.`],
    [/^Taking longer than usual… (\d+:\d+)$/, m => `Lebih lama daripada biasa… ${m[1]}`],
    [/^Making the picture… (\d+:\d+)$/, m => `Sedang buat gambar… ${m[1]}`],
    [/^Version (\d+) of (\d+)… (\d+:\d+)$/, m => `Versi ${m[1]} daripada ${m[2]}… ${m[3]}`],
    [/^You've made your (\d+) pictures for today\. You can make more tomorrow\.$/,
      m => `Anda sudah buat ${m[1]} gambar hari ini. Boleh buat lagi esok.`],
    [/^This trial's (\d+) pictures are used up\. Ask the person who invited you for more\.$/,
      m => `${m[1]} gambar percubaan ini sudah habis. Minta orang yang menjemput anda untuk tambah.`],
    [/^This trial ended on (.+)\. Ask the person who invited you to extend it\.$/,
      m => `Percubaan ini tamat pada ${m[1]}. Minta orang yang menjemput anda untuk melanjutkannya.`],
    [/^This month's (\d+) pictures are used up\. Ask your admin to add more\.$/,
      m => `Had ${m[1]} gambar bulan ini sudah habis. Minta admin anda tambah.`],
    [/^((?:\d+(?: \w+)? · )*\d+(?: \w+)?)$/, m => m[1].replace(/[a-z]+/g, w => BM[w] || w)],  // "900 sink · 700"
    // site measure checks
    [/^(.+): window (\d+) goes past the end of the wall\.$/, m => `${W(m[1])}: tingkap ${m[2]} melepasi hujung dinding.`],
    [/^(.+): window (\d+) goes above the ceiling\.$/, m => `${W(m[1])}: tingkap ${m[2]} lebih tinggi dari siling.`],
    [/^(.+): (.+) is further than the wall length\.$/, m => `${W(m[1])}: ${W(m[2])} lebih jauh dari panjang dinding.`],
    [/^(.+): (.+) is higher than the ceiling\.$/, m => `${W(m[1])}: ${W(m[2])} lebih tinggi dari siling.`],
    // cabinet layout warnings (layout.js)
    [/^(.+): window (\d+) comes down below the worktop, so there are no base cabinets under it\.$/,
      m => `${W(m[1])}: tingkap ${m[2]} lebih rendah dari kaunter, jadi tiada kabinet bawah di situ.`],
    [/^(.+): no clear (\d+) mm for the fridge at the (left|right) end\.$/,
      m => `${W(m[1])}: tiada ruang ${m[2]} mm untuk peti sejuk di hujung ${LR(m[3])}.`],
    [/^(.+): the (drain|water pipe) at (\d+) mm from the left has no room for a sink cabinet\.$/,
      m => `${W(m[1])}: ${m[2] === 'drain' ? 'paip buangan' : 'paip air'} pada ${m[3]} mm dari kiri tiada ruang untuk kabinet sinki.`],
    [/^(.+): no room for the hob cabinet at the (hood vent|gas point) \((\d+) mm from the left\)\.$/,
      m => `${W(m[1])}: tiada ruang untuk kabinet hob di ${m[2] === 'hood vent' ? 'lubang ekzos hud' : 'titik gas'} (${m[3]} mm dari kiri).`],
    [/^(.+): the hob had to sit (\d+) mm off the hood vent to fit, so the hood duct needs a bend\.$/,
      m => `${W(m[1])}: hob terpaksa dialih ${m[2]} mm dari lubang ekzos supaya muat, jadi saluran hud perlu dibengkokkan.`],
    [/^(.+): the ceiling is too low for wall cabinets above (\d+) mm\.$/,
      m => `${W(m[1])}: siling terlalu rendah untuk kabinet atas melebihi ${m[2]} mm.`],
    [/^(.+): a beam is too low for wall cabinets in places, so those are left out\.$/,
      m => `${W(m[1])}: rasuk terlalu rendah untuk kabinet atas di beberapa tempat, jadi kabinet itu tidak diletak.`],
    [/^(.+): (.+) at (\d+) mm from the left, (\d+) mm high, ends up behind a (base|wall) cabinet\. Move it, or cut a hole in the cabinet back\.$/,
      m => `${W(m[1])}: ${W(m[2])} pada ${m[3]} mm dari kiri, ${m[4]} mm tinggi, akan berada di belakang kabinet ${m[5] === 'base' ? 'bawah' : 'atas'}. Alihkan, atau tebuk lubang di belakang kabinet.`],
    [/^(.+): the water pipe at (\d+) mm from the left is far from the sink; the plumber will need to extend it\.$/,
      m => `${W(m[1])}: paip air pada ${m[2]} mm dari kiri jauh dari sinki; tukang paip perlu sambungkan.`],
    [/^(.+): the gas point at (\d+) mm from the left is far from the hob\.$/,
      m => `${W(m[1])}: titik gas pada ${m[2]} mm dari kiri jauh dari hob.`],
  ];

  let lang = 'en';
  try { lang = localStorage.getItem('viz-lang') === 'ms' ? 'ms' : 'en'; } catch {}

  // The Malay for an English text (or the text itself when there is none).
  function toMs(text) {
    if (!text) return text;
    const lead = text.match(/^\s*([⚠★●○]\s*)?/)[0], body = text.slice(lead.length), tail = body.match(/\s*$/)[0];
    const core = body.slice(0, body.length - tail.length);
    if (!core) return text;
    if (BM[core] !== undefined) return lead + BM[core] + tail;
    for (const [re, fn] of PATTERNS) { const m = core.match(re); if (m) return lead + fn(m) + tail; }
    return text;
  }
  const tr = text => lang === 'ms' ? toMs(text) : text;
  // For messages built in code: t('Link copied: {0}', url)
  function t(key, ...args) {
    const s = (lang === 'ms' && BM[key] !== undefined) ? BM[key] : key;
    return s.replace(/\{(\d)\}/g, (_, i) => args[i] ?? '');
  }

  // ─── Swapping what is on screen ───
  const ORIG = new WeakMap();  // node → its English, so switching back works
  const SKIP = 'SCRIPT,STYLE,[data-no-i18n],[data-no-i18n] *';
  const OWN_TEXT = 'TEXTAREA';  // what the salesperson typed is never translated, only the hint
  function doNode(n) {
    if (n.nodeType === 3) {
      const p = n.parentElement;
      if (!p || p.matches(SKIP) || p.matches(OWN_TEXT)) return;
      const cur = n.textContent;
      let en = ORIG.get(n);
      if (en === undefined || (cur !== en && cur !== toMs(en))) { en = cur; ORIG.set(n, en); }  // the page changed it
      const want = lang === 'ms' ? tr(en) : en;
      if (cur !== want) n.textContent = want;
    } else if (n.nodeType === 1) {
      if (n.matches(SKIP)) return;
      for (const a of ['placeholder', 'title', 'aria-label', 'alt']) {
        if (!n.hasAttribute(a)) continue;
        const key = 'en' + a.replace(/-./, s => s[1].toUpperCase()).replace(/^./, s => s.toUpperCase());
        const cur = n.getAttribute(a);
        if (n.dataset[key] === undefined || (cur !== n.dataset[key] && cur !== toMs(n.dataset[key]))) n.dataset[key] = cur;
        const want = lang === 'ms' ? tr(n.dataset[key]) : n.dataset[key];
        if (cur !== want) n.setAttribute(a, want);
      }
      n.childNodes.forEach(doNode);
    }
  }
  function apply(rootNode = document.body) { if (rootNode) doNode(rootNode); }
  let busy = false;
  const obs = new MutationObserver(list => {
    if (busy) return; busy = true;
    try { list.forEach(m => { if (m.type === 'characterData') doNode(m.target); else if (m.type === 'attributes') doNode(m.target); else m.addedNodes.forEach(doNode); }); }
    finally { busy = false; }
  });
  function start() {
    document.documentElement.lang = lang === 'ms' ? 'ms' : 'en';
    apply();
    obs.observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['placeholder', 'title', 'aria-label', 'alt'] });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();

  function set(l) {
    lang = l === 'ms' ? 'ms' : 'en';
    try { localStorage.setItem('viz-lang', lang); } catch {}
    document.documentElement.lang = lang;
    busy = true; try { apply(); } finally { busy = false; }
    (root.onLangChange || (() => {}))(lang);
  }
  // A small "BM / EN" switch for the page header.
  function toggle() {
    const b = document.createElement('button');
    b.type = 'button'; b.setAttribute('data-no-i18n', '');
    b.className = 'text-xs font-bold border border-[#DDD5CA] rounded-lg px-2.5 py-1.5 bg-white';
    const show = () => { b.textContent = lang === 'ms' ? 'EN' : 'BM'; b.title = lang === 'ms' ? 'Switch to English' : 'Tukar ke Bahasa Melayu'; };
    b.onclick = () => { set(lang === 'ms' ? 'en' : 'ms'); show(); };
    show();
    return b;
  }
  root.I18N = { t, tr, set, toggle, apply, get lang() { return lang; }, BM };
})(window);
