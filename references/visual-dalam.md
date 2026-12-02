# Visual Dalam — definisi metrik & ambang (Lapis V1 + V2)

Acuan angka untuk `scripts/ukur_visual.py`. Semua ambang di berkas ini
berstatus **[T]** — heuristik awal yang belum terkalibrasi terhadap
penilaian manusia; kalibrasi terjadi lewat uji penerimaan per paket
(catat hasilnya di berkas `uji-<paket>.md` folder riset). Bila ambang
diubah, ubah di sini DAN di kode, dan catat tanggal + alasannya.

Donor metode: klasifikasi transisi dari profil frame-diff adalah
saduran metode **watchutube** (mercyofel247-prog/ab, tanpa berkas
lisensi — DISADUR atas izin user 2026-12-02, metode ditulis ulang
dengan kode sendiri). Palet k-means dan metrik tekstur adalah metode
CV klasik umum. `signalstats` adalah filter bawaan ffmpeg.

## Taksonomi jenis transisi

| Nilai | Arti |
|---|---|
| `hard_cut` | Potongan seketika: lonjakan frame-diff terkonsentrasi ≤ 0,25 dtk |
| `fade_dari_ke_hitam` | Luminans jatuh ke nyaris hitam (< 10/255) di sekitar batas lalu pulih (atau sebaliknya di tepi jendela) |
| `fade_dari_ke_putih` | Luminans naik ke nyaris putih (> 245/255) di sekitar batas lalu pulih |
| `dissolve` | Perubahan gradual: frame-diff meninggi berkelanjutan ≥ 0,3 dtk tanpa tenggelam ke hitam/putih |
| `kandidat_wipe` | Perubahan gradual yang wilayah berubahnya menyapu frame (sentroid diff bergerak monoton ≥ 30% lebar) — selalu kandidat, wajib cek mata |

Setiap klasifikasi membawa `keyakinan` (0–1, heuristik di bawah) dan
`detail` berisi angka pendukungnya. Klasifikasi dengan
`detail.sinyal_lemah = true` (puncak diff < 0,05) tidak boleh dikutip
sebagai vonis — itu batas yang sinyalnya tidak cukup.

Bidang `j_l_cut` per batas: `kandidat_j_cut` (lompatan RMS audio
> 0,12 dtk SEBELUM batas visual), `kandidat_l_cut` (lompatan
> 0,12 dtk SESUDAH batas), atau `null` (selaras / tidak ada sinyal /
tidak ada trek audio). Selalu kandidat — heuristik lompatan RMS
bingkai 50 ms, bukan model perubahan adegan audio.

Batas shot punya dua sumber (`detail.sumber`): `scenes.csv` (daftar
dari `ukur_video.py`) dan `sapuan` (kandidat gradual tambahan dari
sapuan profil diff 2 fps — lihat Risiko kalibrasi di rencana
penerapan; dissolve still-ke-still berprofil landai bisa luput dari
detektor adegan tetapi tertangkap sapuan).

## Ambang klasifikasi (jendela ±0,5 dtk, sampling 10 fps, 160×90)

- Garis dasar (baseline) = median frame-diff pada 2 frame pertama dan
  2 frame terakhir jendela.
- Ambang meninggi: **relatif terhadap puncak** —
  `baseline + 0,35 × (puncak − baseline)`. (Kalibrasi uji V1,
  2026-12-02: ambang absolut `max(0,035; 3 × baseline + 0,01)` yang
  dipakai draf pertama memotong bahu crossfade pada still ber-zoom —
  baseline diff tidak nol karena zoom — sehingga dissolve 0,5 dtk
  terbaca sebagai lonjakan 1 frame dan salah kelas menjadi hard cut.
  Ambang relatif menangkap lebar bump-nya.)
- Sapuan kandidat gradual berbasis **puncak lokal**: puncak diff
  2 fps yang menonjol ≥ 0,02 di atas median diff ±2 dtk sekitarnya
  dan puncak mentahnya > 0,04, dengan jarak minimum 1,5 dtk antar
  kandidat. (Kalibrasi yang sama: wilayah-di-atas-ambang-tetap
  menyatu antar batas karena diff dasar still ber-zoom tidak pernah
  turun — 29 wilayah menyatu menutupi hanya 33/55 batas produksi
  Tambora; pendekatan puncak memisahkannya per batas.)
- Fade hitam: luminans minimum di 40% tengah jendela < 10 dan
  luminans tepi jendela > 45. Fade putih: luminans maksimum tengah
  > 245 dan tepi < 210.
- Hard cut: rentang meninggi ≤ 0,25 dtk dan puncak diff ≥ 0,22.
- Dissolve: rentang meninggi ≥ 0,3 dtk.
- Wipe: selama rentang meninggi, sentroid-x peta diff bergerak
  ≥ 0,30 lebar frame dengan korelasi waktu > 0,8.
- `keyakinan`: hard cut = min(0,95; 0,55 + puncak); fade =
  0,6 + 0,35 × kedalaman tenggelam relatif; dissolve =
  min(0,9; 0,5 + rentang/2); wipe = 0,45 tetap (kandidat);
  sinyal lemah ≤ 0,4.

## Metrik per shot

Frame contoh disimpan di `visual_frames/` (lebar kerja 640 px).
Metrik tekstur dihitung pada frame tengah shot (skala abu-abu,
resolusi kerja):

- **Palet**: k-means k=5 (scikit-learn, `n_init=4`, `random_state=0`)
  atas piksel semua frame contoh shot yang di-downsample ke 128×72;
  keluaran 5 warna `{hex, porsi}` terurut menurun.
- **sat_rata / cerah_rata**: rata-rata `SATAVG` / `YAVG` filter
  `signalstats` ffmpeg atas semua frame sumber di rentang shot
  (skala mentah 0–255).
- **tajam**: varian Laplacian (cv2 `Laplacian`, kernel 3) — makin
  tinggi makin tajam.
- **noise_sigma**: taksiran Immerkær — kernel Laplacian
  `[[1,-2,1],[-2,4,-2],[1,-2,1]]`, σ = √(π/2) · Σ|L| / (6·(W−2)·(H−2)).
- **blok_datar_pct**: persen blok 16×16 dengan simpangan baku
  luminans < 2,0.
- **entropi**: entropi Shannon (bit) histogram luminans 256 bin.
- **kepadatan_tepi**: fraksi piksel tepi Canny (50/150) — dipakai
  penanda diagram dan lapis berikutnya.

**Penanda `diagram`** (pemicu ubin STANDAR dan kandidat blok
karakter diagram V4): `blok_datar_pct ≥ 25` DAN
`kepadatan_tepi ≥ 0,03` pada frame tengah shot.

## Peta tingkat kedalaman (Doktrin Sampel & Ubin)

| Tingkat | Frame contoh per shot | Ubin |
|---|---|---|
| CEPAT | 1 (tengah shot, fraksi 0,5) | 0 |
| STANDAR | 3 (fraksi 0,15 / 0,5 / 0,85) | 3×3 hanya shot berpenanda `diagram` |
| DALAM | 3 per shot + contoh per detik pada shot ≥ 30 dtk (tambahannya dibatasi 300 frame per video) | 3×3 pada semua frame contoh |

`--frame-per-shot N` menimpa jumlah frame (fraksi merata
(2i+1)/2N). `--ubin 0|2|3` menimpa aturan ubin (0 = tanpa ubin;
2/3 = grid N×N pada SEMUA frame contoh). Ubin disimpan di
`visual_frames/tiles/` untuk lapis berikutnya (V2/V3/V4) — V1 tidak
menghitung metrik per ubin.

## Agregat video

- `palet`: k-means k=5 atas piksel gabungan semua frame contoh.
- `kurva_tone_per_menit`: rata-rata YAVG/SATAVG per ember 60 dtk
  dari lintasan `signalstats` yang sama.
- `distribusi_transisi`: cacah per jenis dari semua batas yang
  dilaporkan (kedua sumber).

---

# Lapis V2 — komposisi terukur + cahaya terukur

Donor metode: empat metrik komposisi adalah saduran metode
**cvflix CompositionAnalyzer** (cesarsm24/cvflix_backend — metode
ditulis ulang dengan kode sendiri); metrik cahaya adalah saduran
metode **rea-video** (rasio kontras, kelembutan tepi bayangan, suhu
warna pada wilayah subjek — ditulis ulang). Kosakata label teknik
mengikuti taksonomi cinematic-composition, dibatasi pada kelas yang
punya jalur piksel di lapis ini; teknik lain dari taksonomi itu
tetap wilayah protokol baca (V4), tidak ditebak dari angka.
Semua ambang V2 berstatus **[T]**.

V2 menumpang frame contoh + ubin dari jalan V1 (Doktrin Sampel &
Ubin — parameter kedalaman yang sama, tidak ada sampling baru).
Masukan per frame: berkas di `visual_frames/` sesuai daftar
`frame_contoh` seksi `v1`. Bila seksi `v1` belum ada, skrip gagal
di awal. Keluaran: seksi `visual_dalam.v2` — per frame contoh
(`frame[]`), per shot (`shot[]`: skor median, teknik dominan,
kontras median, suhu/kelembutan dominan), agregat video
(`agregat`: skor median, distribusi teknik per frame dan per shot),
dan `catatan[]` (setiap frame/shot yang terlewat WAJIB tercatat
alasannya di sini — tidak ada shot kosong tanpa alasan).

## Metrik komposisi (per frame contoh, resolusi kerja 640 px)

- **Sudut fitur**: Shi-Tomasi (`goodFeaturesToTrack`, maks 200
  sudut, qualityLevel 0,01, minDistance 8) sebagai proksi fitur
  visual; bobot tiap sudut = respons `cornerMinEigenVal` di titiknya.
- **`thirds`**: kedekatan terbobot sudut ke titik sepertiga terdekat
  (4 titik di perpotongan garis 1/3). Kedekatan satu sudut =
  `max(0, 1 − jarak/0,18)` dengan jarak ternormalisasi diagonal
  frame; radius pengaruh titik = 0,18 × diagonal. Rentang 0–1.
  Skor yang sama ke titik pusat disimpan sebagai `detail.pusat`
  (bahan kelas `center`).
- **`simetri`**: kemiripan cermin kiri–kanan pada skala 160 px:
  `1 − min(1, MAD/64)` dari selisih absolut rata-rata (MAD) antara
  separuh kiri dan separuh kanan yang dibalik. Nilai atas–bawah dan
  kedua MAD mentah disimpan di `detail` (`simetri_atas_bawah`,
  `simetri_mad`). Frame datar/nyaris kosong trivially simetris —
  simetri tinggi pada frame ber-`sudut` kecil harus dibaca dengan
  catatan itu.
- **Garis pemandu**: Canny (50/150) + `HoughLinesP` (ambang 40,
  panjang minimum 15% lebar, celah maks 10). Tiap segmen
  diklasifikasikan dari sudutnya terhadap horizontal: `horizontal`
  (|sudut| ≤ 15°), `vertikal` (≥ 75°), `diagonal_naik` (sudut
  negatif pada koordinat layar), `diagonal_turun` (sudut positif).
  `detail.garis.porsi` = porsi panjang per kelas; `kekuatan` =
  `min(1, panjang total / (2,5 × diagonal))`. `garis_dominan` =
  kelas berporsi ≥ 0,30 (hanya bila segmen ≥ 3).
- **`keseimbangan`**: jumlah intensitas luminans per separuh —
  `kiri_kanan = (Kiri − Kanan)/(Kiri + Kanan)`,
  `atas_bawah = (Atas − Bawah)/(Atas + Bawah)`, rentang −1..1;
  porsi kuadran disimpan di `detail.kuadran`.
- **`skor_komposisi` (0–100)** =
  `100 × (0,35·thirds + 0,25·simetri + 0,20·kekuatan garis +
  0,20·(1 − (|kiri_kanan| + |atas_bawah|)/2))`. Skor mentah semua
  komponen selalu disimpan di samping label kelasnya.

### Pemetaan skor → `teknik_terdekat` (urutan prioritas, semua [T])

| # | Syarat | Label |
|---|---|---|
| 1 | `simetri` ≥ 0,80 | `symmetric` |
| 2 | porsi diagonal (naik+turun) ≥ 0,40, segmen ≥ 3 | `diagonal_dominance` |
| 3 | `thirds` ≥ 0,55 | `rule_of_thirds` |
| 4 | `detail.pusat` ≥ 0,55 | `center` |
| 5 | porsi `horizontal` ≥ 0,50, segmen ≥ 3 | `horizontal_layers` |
| 6 | porsi `vertikal` ≥ 0,50, segmen ≥ 3 | `vertical_dominance` |
| 7 | `blok_datar_pct` (V1) ≥ 60 dan sudut ≤ 10 | `negative_space` |
| 8 | selain itu | `campuran` |

Batas yang dikenal dari uji V2 (2026-12-02, lihat berkas uji
paket V2): kelas `center` kalah pada subjek besar yang terpusat —
sudut fitur menempel di tepi subjek membentuk cincin, jauh dari
titik pusat maupun titik sepertiga, sehingga `pusat` dan `thirds`
sama-sama rendah (kasus close-up wajah pilot-A: pusat 0,112).
Label pada frame semacam itu cenderung jatuh ke kelas garis.
Ini utang kalibrasi [T]: kandidat perbaikan = kedekatan ke
WILAYAH tengah (bukan titik) atau porsi sudut dalam sepertiga
tengah frame. Label ruang kontrol Fern juga tidak stabil antar
frame sekeluarga (simetri 0,75–0,82 mengapit ambang 0,80 →
`symmetric`/`horizontal_layers`/`campuran` bergantian).

## Metrik cahaya (per frame contoh, pada `wilayah_ukur`)

**`wilayah_ukur`** — wilayah piksel tempat cahaya diukur, dipilih
dengan aturan tetap dan SELALU dicatat per frame:

1. `wajah_yunet`: bila pemanggil menyebut `--model-yunet <path>`
   dan model termuat, wajah terbesar dari `cv2.FaceDetectorYN`
   diperluas 1,6× di sekitar pusatnya. **Status: jalur ini BELUM
   teruji di paket V2** — satu-satunya salinan model YuNet lokal
   berada di pemasangan clipper yang tersentuh pemeriksaan
   keamanan pada sesi pembangunan, jadi model tidak disalin,
   tidak dimuat, dan path-nya tidak dicatat di sini. Jalur aktif
   hanya dengan berkas model yang diverifikasi pemanggil sendiri.
2. `wilayah_tertajam` (bawaan, selalu aktif tanpa model): blok
   3×3 dengan varian Laplacian tertinggi = taksiran wilayah subjek.
   Kotaknya dicatat di `cahaya.wilayah_kotak`.

Konsekuensi yang harus dibaca bersama angka: wilayah tertajam
memilih blok bergradien tertinggi, jadi `kelembutan` pada wilayah
ini bias ke "keras" (uji V2: 257 dari 261 frame terbaca keras,
termasuk frame lukisan bertepi lembut) — kelembutan hanya bermakna
penuh pada wilayah wajah/subjek. Vonis ukur vs kesan mata ditulis
berdampingan di berkas uji (pola rea-video).

- **`rasio_kontras`** = `(P95 + 12,75)/(P5 + 12,75)` dari persentil
  luminans wilayah ukur. Kelas: < 1,8 `rendah`; 1,8–3,5 `sedang`;
  > 3,5 `tinggi`. P5/P95 mentah disimpan di `cahaya.persentil`.
- **`kelembutan`** (tepi bayangan): rata-rata magnitudo gradien
  Sobel (diskala /4) pada piksel tepi Canny di dalam wilayah.
  Kelas: < 10 `lembut`; 10–25 `sedang`; > 25 `keras`. Nilai mentah
  di `cahaya.gradien_tepi`. Proksi kasar — tepi subjek dan tekstur
  ikut terhitung, bukan hanya tepi bayangan.
- **`suhu_warna`**: indeks `(R − B)/(R + B)` dari rata-rata kanal
  wilayah ukur (R/B mentah di `cahaya.rata_rgb`). Indeks > 0,05
  `hangat`; < −0,05 `dingin`; di antaranya `netral`.
- **`arah_cahaya_kandidat`**: perbandingan luminans sepertiga
  kiri/kanan (lalu atas/bawah) wilayah ukur; selisih relatif
  > 15% menghasilkan kandidat sisi yang lebih terang sebagai arah
  datang cahaya. Selalu berlabel `kandidat_[T]` — heuristik kasar,
  bukan pengukuran arah cahaya yang meyakinkan; pembacaan
  meyakinkannya wilayah protokol (V4).

## GLCM

Keputusan paket V2: **scikit-image TIDAK dipasang.** Tidak ada
metrik V2 yang membutuhkan GLCM — tekstur V1 (Laplacian, σ noise,
blok datar, entropi) sudah mencukupi kebutuhan lapis ini, dan
komposisi/cahaya murni cv2 + numpy yang sudah ada di venv.
GLCM dinilai ulang hanya bila ada kebutuhan tekstur arah yang
terbukti di paket berikutnya.

---

# Lapis K — Keputusan Sumber (minimal, dari v1+v2)

Peran (keputusan user 2026-12-02): analyzer yang menentukan cara
memilih footage atau perlu create. Lapis K tidak mengukur apa pun —
ia menurunkan **spesifikasi keputusan sumber per shot** dari keluaran
V1+V2 (+ catatan protokol V4 bila diberikan): ciri terukur pola acuan
→ rekomendasi jalur → ambang kecocokan untuk calon footage → brief
create bila jalur create. Konsumen: **footage-finder** (spesifikasi
ini dasar vonis G-FOOTAGE; kandidat di luar ambang ditolak dengan
ciri yang meleset, bukan alasan bebas) dan **video-creator**
(`brief_create` menjadi brief produksi shot). Mesinnya:
`scripts/keputusan_sumber.py`. Status toleransi bawaan: **baku
kerja — diratifikasi user 2026-12-02** (titik keputusan D3
ditutup lewat perintah eksekusi menyeluruh; angkanya tidak
berubah dari bawaan [T] semula dan status ini tetap dapat
direvisi). Tabel aturan keputusan tetap berstatus kalibrasi
berjalan — dikalibrasi dari produksi nyata pertama yang
melewati G-FOOTAGE dengan spesifikasi ini.

## CLI

```
keputusan_sumber.py <visual.json acuan> --out <spesifikasi-sumber.json>
    [--shot <daftar-shot-produksi.csv>] [--protokol <catatan.json>]
    [--toleransi <berkas.json>] [--judul <label acuan>]
keputusan_sumber.py --spec <spesifikasi.json> --cek <visual.json kandidat>
    --untuk <id shot> [--out <hasil-cek.json>]
```

- Tanpa `--shot` (**mode acuan**): satu entri per shot acuan itu
  sendiri (`shot_produksi` = `S<nn>`).
- Dengan `--shot` (**mode produksi**): CSV kolom `id, deskripsi,
  niat_visual, pola_acuan`. `pola_acuan` (nomor shot) disebut
  eksplisit menang; selain itu pola dipilih dengan pencocokan kata
  kunci [T] dari deskripsi/niat (aturan skor di bawah). Niat naskah
  yang meminta gerak parametrik (kata animasi/bergerak/tumbuh/
  parametrik) menaikkan jalur `BUAT prosedural` → `ANIMATE kode`,
  tercatat di `aturan` sebagai `+niat-animasi`.
- Keluaran JSON + tabel baca `.md` di sampingnya (ringkasan untuk
  G-FOOTAGE). Format entri mengikuti contoh rencana penerapan §7b,
  diperluas: `shot_produksi, pola_acuan, ciri_spesifikasi{},
  jalur_rekomendasi, alasan, aturan, toleransi{}, brief_create,
  status`. `ciri_spesifikasi` memuat transisi masuk, palet target
  (3 hex teratas + porsi), sat/cerah rata-rata, kelas komposisi +
  sumbernya, skor komposisi + lantai minimumnya, kelas cahaya
  (`kontras_<rendah|sedang|tinggi>_<kelembutan>` dari ambang V2),
  suhu warna, tekstur mentah, penanda diagram, kelas frame protokol,
  durasi/rentang. **`skala_shot`, `objek_wajib`, `latar` selalu
  `null` di K-minimal** — menunggu V3 (K-penuh); tidak dikarang.
- Gagal di awal (pola skrip analyzer): visual.json hilang/bukan
  keluaran ukur_visual/seksi `v1` atau `v2` belum ada, CSV tanpa
  `id`, `pola_acuan` bukan nomor/di luar daftar, kelas komposisi
  protokol di luar kosakata v2 → pesan jelas, kode keluar 2.

## Catatan protokol (masukan `--protokol`)

JSON `{"sumber": "...", "shot": {"<nomor>": {kelas_frame,
kelas_komposisi, vonis_diagram, jenis_diagram}}}` — diekstrak dari
catatan protokol V4 (format baku `protokol-visual-dalam.md` §3).
Yang dipakai lapis ini: `kelas_komposisi` mengalahkan label v2
(koreksi protokol adalah vonis bacaan di atas ukur);
`vonis_diagram = bukan_diagram` mematikan penanda v1 (positif palsu
yang dikenal dari uji V4), `diagram`/`diagram_diegetik`
menghidupkannya; `kelas_frame` menggerakkan aturan A0;
`jenis_diagram` menjadi bonus pencocokan mode produksi. Tanpa
berkas protokol, lapis berjalan dari angka mentah — dengan salah
kenal penanda/label yang sudah dikenal (uji V2/V4), dan itu
tertulis di `catatan[]` keluaran.

## Tabel aturan keputusan (urutan = prioritas; pertama yang cocok menang)

| # | Syarat (ciri pemicu) | Jalur |
|---|---|---|
| A0-dokumen | kelas frame protokol mengandung "dokumen" | **ARSIP-STILL** |
| A0-ui | kelas frame protokol = tangkapan UI | **GENERATE AI** |
| A0-diegetik | kelas frame "diagram diegetik" / vonis `diagram_diegetik` | **GENERATE AI** |
| A0-kartu | kelas frame protokol mengandung "kartu" | **BUAT prosedural** |
| A1-kosong | ketajaman = 0 dan entropi ≤ 0,1 (frame nyaris kosong/transisi) | **BUAT prosedural** |
| A2-adegan | penanda diagram aktif, entropi ≥ 6,0 dan blok datar < 50% | **GENERATE AI** (adegan render dengan layar diegetik) |
| A2-animate | penanda diagram, durasi 8–30 dtk, blok datar ≥ 40%, entropi < 6,0, label frame v2 bervariasi ≥ 2 kelas | **ANIMATE kode** |
| A2-diagram | penanda diagram aktif (sesudah koreksi protokol) | **BUAT prosedural** |
| A3-render | sat ≤ 10 dan entropi ≥ 5,5 dan (blok datar ≥ 20% atau ketajaman ≤ 1000) | **GENERATE AI** (rekonstruksi/render spesifik) |
| A4-kartu-datar | blok datar ≥ 60%, entropi < 3,0, kepadatan tepi < 0,02 | **BUAT prosedural** (kartu/grafik datar, penanda luput) |
| A5-arsip | kepadatan tepi ≥ 0,05 (fotografis) dan durasi ≥ 20 dtk | **ARSIP-STILL** |
| A5-cari | kepadatan tepi ≥ 0,05 | **CARI** |
| A6-bawaan | tidak ada ciri di atas yang menonjol | **CARI** (kegagalan pencarian diputuskan G-FOOTAGE, bukan di sini) |

Setiap entri membawa `alasan` satu baris yang menyebut angka ciri
pemicunya + `aturan` (id tabel ini) — keputusan tanpa ciri yang
bisa ditunjuk tidak sah di lapis ini.

**Kalibrasi A2-animate (uji K-minimal, 2026-12-02):** draf pertama
aturan ini (diagram + durasi ≥ 8 + label frame bervariasi) menembak
pada bundel shot detektor Tambora berisi rangkaian kartu statis
(S1 131,8 dtk, S3 38,8 dtk) — variasi label antar frame contoh pada
bundel panjang berarti bundelnya berisi kartu berbeda-beda, bukan
satu grafik yang terbangun. Syarat diperketat: durasi ≤ 30 dtk +
blok datar ≥ 40% (satu bidang grafik). Bundel > 30 dtk diperlakukan
sebagai rangkaian grafik statis → A2-diagram. Sempitnya proksi ini
dinyatakan: gerak parametrik yang sesungguhnya adalah wilayah
niat naskah (mode produksi) dan V3/V5, bukan angka v1/v2.

**Pencocokan pola mode produksi [T]:** skor per shot acuan —
kata diagram + penanda aktif = 3 (+2 bila `jenis_diagram` protokol
menyebut kata yang sama); kata foto/dokumen + tekstur fotografis
(tepi ≥ 0,05, atau entropi ≥ 7 dan ketajaman ≥ 3000) = 3 + tepi;
kata dokumen + kelas frame protokol dokumen = 4. Skor tertinggi
menang, seri → nomor shot terkecil. Tanpa kata kunci cocok: pola
generik = shot dengan skor komposisi median. Heuristik kasar yang
disengaja transparan; `pola_acuan` eksplisit selalu lebih sah.

## Toleransi & cek kandidat

Bawaan hidup di `references/toleransi-sumber-bawaan.json`
(ditimpa per produksi lewat `--toleransi`) — **baku kerja,
diratifikasi user 2026-12-02** (keputusan D3; angka sama dengan
bawaan [T] semula, tetap dapat direvisi): `jarak_palet_maks`
12,0 (ΔE76 CIELAB antara warna dominan kandidat dan warna target
terdekat), `sat_toleransi_pct` 20, `cerah_toleransi_pct` 20
(keduanya ±% relatif, skala signalstats — kandidat WAJIB diukur
dengan lintasan ukur yang sama: still dibungkus jadi video pendek
lalu `ukur_visual.py`), `komposisi_harus` = `sama_atau_setara`,
`skor_komposisi_min_delta` 15.

Kesetaraan kelas komposisi untuk cek (definisi `sama_atau_setara`
pada toleransi baku kerja di atas): sama persis = setara;
`symmetric` ↔ `center` setara; `horizontal_layers` ↔ `campuran`
setara; target `campuran` menerima kelas apa pun.

Mode `--cek` menilai kandidat terhadap satu entri spesifikasi:
empat pemeriksaan (jarak palet, sat, cerah, kelas komposisi) →
vonis `LOLOS`/`GAGAL` + daftar `alasan_gagal` yang menunjuk ciri
melesetnya. Untuk entri berjalur create, vonisnya `TIDAK BERLAKU`
— tidak ada kandidat untuk dicek; yang berlaku `brief_create`-nya.

**Aturan kalibrasi cek — kandidat dinilai sebagaimana akan
disajikan (D3; bukti uji K-minimal 2026-12-02).** Target
spesifikasi diukur dari *penyajian final* (aset sudah di-grade,
diletakkan pada latar, dirata-rata di dalam shot), jadi kandidat
footage TIDAK dinilai dari berkas mentahnya: kandidat diukur
sesudah perlakuan penyajian yang diniatkan, atau angka
cerah/saturasi kandidat dinormalisasi ke acuan penyajian
spesifikasi (kecerahan/saturasi target) sebelum dibandingkan.
Bukti angkanya dari uji: sebuah dokumen arsip sebagai aset
mentah ber-cerah 202,7 melawan target penyajian final 66,6
— selisih 136,1, jauh di luar ambang ±20% — dan sebuah foto
arsip meleset saturasi 0,18 di atas pita (kandidat 12,9 vs
target 10,6); kedua aset itu justru yang benar-benar terpilih
di produksi acuan ujinya, jadi cek dari berkas mentah menolak
aset yang benar secara sistematis.

## Batas yang dikenal (dari uji K-minimal, 2026-12-02)

Rincian: berkas uji paket K-minimal di folder riset (`uji-k.md`).

- Satuan keputusan adalah **shot detektor** `scenes.csv`, yang bisa
  membundel banyak segmen produksi (Tambora: 5 shot detektor untuk
  56 segmen) — ciri adalah campuran segmen di dalam rentangnya;
  keputusan per segmen produksi menunggu daftar shot yang lebih
  halus atau pemotongan jendela.
- Tanpa catatan protokol, penanda diagram yang positif palsu
  (dokumen berbaris teks, lanskap datar) menggerakkan A2 mentah —
  pada uji, dokumen Tambora S2 jatuh ke BUAT tanpa protokol dan ke
  ARSIP-STILL dengan protokol. Protokol adalah jalur konsumsi yang
  sah selama salah kenal itu terbuka.
- A2-adegan adalah heuristik entropi: grafik lepas yang rinci bisa
  tertukar adegan dan sebaliknya; id aturan selalu tercatat supaya
  vonis bisa diaudit per shot.
