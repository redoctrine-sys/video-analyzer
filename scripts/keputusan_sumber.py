#!/usr/bin/env python3
"""keputusan_sumber.py — Lapis K (minimal) video-analyzer: spesifikasi keputusan sumber per shot.

Menurunkan keputusan sumber dari keluaran Lapis Visual Dalam (visual.json seksi v1+v2,
ditambah catatan protokol V4 bila diberikan) TANPA mengukur apa pun sendiri:
untuk tiap shot dikeluarkan ciri terukurnya, rekomendasi jalur sumber
(CARI footage / ARSIP-STILL / BUAT prosedural / GENERATE AI / ANIMATE kode),
ambang kecocokan (toleransi) untuk calon footage, dan brief create bila jalur
create yang disarankan. Tabel aturan keputusan yang eksplisit — bukan logika
tersembunyi — ada di references/visual-dalam.md bagian "Lapis K".
Konsumen: footage-finder (dasar vonis G-FOOTAGE) dan video-creator (brief create).
Toleransi bawaan berstatus baku kerja — diratifikasi user 2026-12-02 (keputusan D3;
angka tidak berubah dari bawaan [T] semula, tetap dapat direvisi); aturan keputusan
dikalibrasi dari produksi nyata pertama yang melewati G-FOOTAGE.

Pakai (mode buat):
  python3 -I keputusan_sumber.py <visual.json> --out <spesifikasi-sumber.json>
      [--shot <daftar-shot-produksi.csv>] [--protokol <catatan-protokol.json>]
      [--toleransi <berkas-toleransi.json>] [--judul <label-acuan>]
  Tanpa --shot: satu entri spesifikasi per shot acuan itu sendiri (mode acuan).
  Dengan --shot: satu entri per baris CSV produksi (kolom: id, deskripsi,
  niat_visual, pola_acuan opsional) — pola acuan dipilih dari shot visual.json
  (kolom pola_acuan menang; selain itu pencocokan kata kunci [T], terdokumentasi).

Pakai (mode cek kandidat):
  python3 -I keputusan_sumber.py --spec <spesifikasi-sumber.json>
      --cek <visual.json kandidat> --untuk <id-shot-di-spec> [--out <hasil-cek.json>]
  Kandidat diukur dengan ukur_visual.py (still dibungkus jadi video pendek dulu oleh
  pemanggil, supaya lintasan ukurnya identik). Vonis LOLOS/GAGAL per ciri dengan
  selisih terukurnya — penolakan selalu menunjuk ciri yang meleset.

Prasyarat diperiksa di AWAL; kekurangan berhenti dengan pesan jelas + kode keluar 2
(pola skrip analyzer lain). Tanpa dependensi di luar pustaka standar.
"""
import argparse, csv, json, math, os, sys

def gagal(msg):
    print("GAGAL:", msg, file=sys.stderr); sys.exit(2)

# ---------- ambang aturan (references/visual-dalam.md bagian Lapis K; kalibrasi berjalan) ----------
SAT_RENDER_MAKS = 10.0        # saturasi rata-rata maksimum pola render (skala signalstats 0-255)
ENTROPI_RENDER_MIN = 5.5      # entropi minimum pola render (render Fern rinci, bukan kartu datar)
DATAR_RENDER_MIN = 20.0       # blok datar minimum jalur render-A (permukaan flat-shaded)
TAJAM_RENDER_MAKS = 1000.0    # ketajaman Laplacian maksimum jalur render-B (render lembut)
ENTROPI_ADEGAN_DIAGRAM_MIN = 6.0  # diagram berentropi ini = adegan dengan layar diegetik
DATAR_ADEGAN_DIAGRAM_MAKS = 50.0
DATAR_KARTU_MIN = 60.0        # kartu/grafis datar: blok datar minimum
ENTROPI_KARTU_MAKS = 3.0
TEPI_KARTU_MAKS = 0.02
TEPI_FOTO_MIN = 0.05          # kepadatan tepi minimum pola fotografis
DURASI_ARSIP_MIN = 20.0       # hold sepanjang ini pada pola foto = still yang ditahan
DURASI_ANIMATE_MIN = 8.0      # diagram selama ini + isi bervariasi = grafik terbangun
DURASI_ANIMATE_MAKS = 30.0    # di atas ini shot detektor = bundel kartu statis, bukan satu grafik
DATAR_ANIMATE_MIN = 40.0      # blok datar minimum: satu bidang grafik, bukan bundel adegan

JALUR_CREATE = ("BUAT prosedural", "GENERATE AI", "ANIMATE kode")
KOSAKATA_KOMPOSISI = {"symmetric", "diagonal_dominance", "rule_of_thirds", "center",
                      "horizontal_layers", "vertical_dominance", "negative_space", "campuran"}
# kelas komposisi yang dianggap setara untuk cek kandidat (definisi sama_atau_setara)
SETARA = [{"symmetric", "center"}, {"horizontal_layers", "campuran"}]

TOLERANSI_BAWAAN = {
    "jarak_palet_maks": 12.0,      # ΔE76 warna dominan kandidat ke warna target terdekat
    "sat_toleransi_pct": 20,       # ±% relatif terhadap sat_rata target
    "cerah_toleransi_pct": 20,     # ±% relatif terhadap cerah_rata target
    "komposisi_harus": "sama_atau_setara",
    "skor_komposisi_min_delta": 15,
}

# ---------- util warna: hex -> Lab (D65) untuk ΔE76 ----------

def hex_ke_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))

def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def hex_ke_lab(h):
    r, g, b = (_lin(c) for c in hex_ke_rgb(h))
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 1.00000
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    def f(t):
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))

def delta_e76(hex1, hex2):
    l1, l2 = hex_ke_lab(hex1), hex_ke_lab(hex2)
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(l1, l2)))

# ---------- pemuatan & validasi masukan ----------

def muat_json(path, sebutan):
    if not os.path.exists(path):
        gagal(f"{sebutan} tidak ditemukan: {path}")
    try:
        with open(path) as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        gagal(f"{sebutan} tidak bisa dibaca sebagai JSON ({path}): {e}")

def ambil_visual_dalam(path):
    d = muat_json(path, "visual.json")
    vd = d.get("visual_dalam")
    if not isinstance(vd, dict):
        gagal(f"{path} tidak punya objek 'visual_dalam' — bukan keluaran ukur_visual.py")
    for seksi in ("v1", "v2"):
        if seksi not in vd:
            gagal(f"visual.json belum punya seksi '{seksi}' — jalankan ukur_visual.py --lapis semua dulu "
                  f"(Lapis K-minimal menurunkan keputusan dari v1+v2)")
    if not vd["v1"].get("shot"):
        gagal("seksi v1 tidak berisi daftar shot — visual.json tidak lengkap")
    return vd

def muat_toleransi(path):
    tol = dict(TOLERANSI_BAWAAN)
    sumber = "bawaan skrip (baku kerja — diratifikasi user 2026-12-02)"
    if path:
        mentah = muat_json(path, "berkas toleransi")
        for k in TOLERANSI_BAWAAN:
            if k in mentah:
                tol[k] = mentah[k]
        sumber = f"berkas {path}"
    else:
        baku = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                            "references", "toleransi-sumber-bawaan.json")
        if os.path.exists(baku):
            mentah = muat_json(baku, "berkas toleransi bawaan")
            for k in TOLERANSI_BAWAAN:
                if k in mentah:
                    tol[k] = mentah[k]
            sumber = "references/toleransi-sumber-bawaan.json (baku kerja — diratifikasi user 2026-12-02)"
    return tol, sumber

def muat_protokol(path):
    """Catatan protokol V4 dalam JSON: {"shot": {"3": {kelas_frame, kelas_komposisi,
    vonis_diagram, jenis_diagram}}}. Mengembalikan dict {int: dict} + sumber label."""
    if not path:
        return {}, None
    d = muat_json(path, "berkas catatan protokol")
    mentah = d.get("shot", d)
    if not isinstance(mentah, dict):
        gagal("berkas catatan protokol harus berisi objek 'shot' berisi entri per nomor shot")
    hasil = {}
    for k, v in mentah.items():
        try:
            n = int(k)
        except (TypeError, ValueError):
            gagal(f"kunci shot pada catatan protokol bukan nomor: {k!r}")
        if not isinstance(v, dict):
            gagal(f"entri protokol shot {k} harus objek")
        kk = v.get("kelas_komposisi")
        if kk is not None and kk not in KOSAKATA_KOMPOSISI:
            gagal(f"kelas_komposisi protokol shot {k} di luar kosakata v2: {kk!r}")
        hasil[n] = v
    return hasil, d.get("sumber", path)

# ---------- penurunan ciri per shot acuan ----------

def kelas_kontras(rasio):
    if rasio is None:
        return None
    return "rendah" if rasio < 1.8 else ("sedang" if rasio <= 3.5 else "tinggi")

def transisi_masuk(v1, mulai):
    if mulai <= 0.01:
        return {"jenis": "awal_video", "keyakinan": None}
    dekat = [t for t in v1.get("transisi", []) if abs(t["t"] - mulai) <= 1.0]
    if not dekat:
        return {"jenis": None, "keyakinan": None,
                "catatan": "tidak ada batas terklasifikasi v1 dalam ±1 dtk dari awal shot"}
    t = max(dekat, key=lambda x: x.get("keyakinan") or 0)
    return {"jenis": t["jenis"], "keyakinan": t.get("keyakinan"),
            "sumber": t.get("detail", {}).get("sumber")}

def ciri_shot(vd, shot_v1, v2_shot, v2_frames, prot, tol):
    """Turunkan ciri_spesifikasi + bahan aturan dari satu shot acuan."""
    n = shot_v1["shot"]
    a2 = v2_shot or {}
    label_v2 = a2.get("teknik_dominan")
    label = label_v2
    sumber_label = "v2 (teknik dominan per shot)"
    if prot and prot.get("kelas_komposisi"):
        label = prot["kelas_komposisi"]
        sumber_label = "protokol V4 (koreksi/konfirmasi atas label v2)"
    skor = a2.get("skor_median")
    kontras = a2.get("rasio_kontras_median")
    kelas_cahaya = None
    if kontras is not None:
        kelas_cahaya = f"kontras_{kelas_kontras(kontras)}_{a2.get('kelembutan_dominan', '?')}"
    diagram = "diagram" in (shot_v1.get("penanda") or [])
    if prot:
        if prot.get("vonis_diagram") == "bukan_diagram":
            diagram = False
        elif prot.get("vonis_diagram") in ("diagram", "diagram_diegetik"):
            diagram = True
    ciri = {
        "transisi_masuk": transisi_masuk(vd["v1"], shot_v1["rentang"][0]),
        "palet_target": [p["hex"] for p in shot_v1["palet"][:3]],
        "palet_porsi": [p["porsi"] for p in shot_v1["palet"][:3]],
        "sat_rata": shot_v1["sat_rata"],
        "cerah_rata": shot_v1["cerah_rata"],
        "kelas_komposisi": label,
        "kelas_komposisi_v2": label_v2,
        "sumber_kelas_komposisi": sumber_label if label else None,
        "skor_komposisi": skor,
        "skor_komposisi_min": (max(0, skor - tol["skor_komposisi_min_delta"])
                               if skor is not None else None),
        "kelas_cahaya": kelas_cahaya,
        "rasio_kontras": kontras,
        "suhu_warna": a2.get("suhu_dominan"),
        "tekstur": {"tajam": shot_v1["tajam"], "blok_datar_pct": shot_v1["blok_datar_pct"],
                    "kepadatan_tepi": shot_v1["kepadatan_tepi"], "entropi": shot_v1["entropi"],
                    "noise_sigma": shot_v1["noise_sigma"]},
        "penanda_diagram": diagram,
        "kelas_frame": (prot or {}).get("kelas_frame"),
        "jenis_diagram": (prot or {}).get("jenis_diagram"),
        "durasi_dtk": round(shot_v1["rentang"][1] - shot_v1["rentang"][0], 2),
        "rentang": shot_v1["rentang"],
        "skala_shot": None,
        "objek_wajib": None,
        "latar": None,
    }
    # variasi label frame v2 di dalam shot (proksi isi terbangun/bergerak parametrik)
    labels = [f["teknik_terdekat"] for f in v2_frames]
    ciri["_label_frame_beda"] = len(set(labels)) >= 2
    return ciri

# ---------- tabel aturan keputusan (urutan = prioritas; cerminkan references/visual-dalam.md) ----------

def putuskan(ciri, prot):
    """Mengembalikan (jalur, alasan, id_aturan). Alasan WAJIB menunjuk ciri pemicunya."""
    t = ciri["tekstur"]
    kf = (ciri.get("kelas_frame") or "").lower()
    # A0 — vonis kelas frame protokol (bacaan mata terjangkar; mengalahkan penanda mentah)
    if prot:
        if "dokumen" in kf:
            return ("ARSIP-STILL",
                    "kelas frame protokol = dokumen: pola dokumen arsip yang memang still — "
                    "dicari berkas arsipnya, bukan dibuat ulang", "A0-dokumen")
        if "ui" in kf or "tangkapan" in kf:
            return ("GENERATE AI",
                    "kelas frame protokol = tangkapan UI spesifik: bukan arsip dan bukan stok — "
                    "direkreasi sebagai shot generate", "A0-ui")
        if "diegetik" in kf or (prot.get("vonis_diagram") == "diagram_diegetik"):
            return ("GENERATE AI",
                    "diagram berada DI DALAM adegan (diegetik): polanya adegan rekonstruksi "
                    "dengan layar, bukan grafik lepas — jalur generate", "A0-diegetik")
        if "kartu" in kf:
            return ("BUAT prosedural",
                    "kelas frame protokol = kartu grafik: kartu datar berteks dibuat prosedural "
                    "mengikuti sistem kartu acuan", "A0-kartu")
    # A1 — frame nyaris kosong / transisi
    if t["tajam"] == 0 and t["entropi"] <= 0.1:
        return ("BUAT prosedural",
                "frame contoh nyaris kosong (ketajaman 0, entropi ≈ 0): pola kartu hitam/transisi — "
                "tidak ada isi yang bisa dicari", "A1-kosong")
    # A2 — diagram/grafik (penanda v1 sesudah koreksi protokol)
    if ciri["penanda_diagram"]:
        if t["entropi"] >= ENTROPI_ADEGAN_DIAGRAM_MIN and t["blok_datar_pct"] < DATAR_ADEGAN_DIAGRAM_MAKS:
            return ("GENERATE AI",
                    f"penanda diagram aktif tetapi entropi tinggi ({t['entropi']}) dan blok datar "
                    f"{t['blok_datar_pct']}% < {DATAR_ADEGAN_DIAGRAM_MAKS:.0f}%: cirinya adegan render "
                    "dengan layar/grafik diegetik, bukan grafik datar lepas — jalur generate", "A2-adegan")
        if (DURASI_ANIMATE_MIN <= ciri["durasi_dtk"] <= DURASI_ANIMATE_MAKS
                and ciri["_label_frame_beda"] and t["entropi"] < ENTROPI_ADEGAN_DIAGRAM_MIN
                and t["blok_datar_pct"] >= DATAR_ANIMATE_MIN):
            return ("ANIMATE kode",
                    f"diagram datar (blok datar {t['blok_datar_pct']}%) selama "
                    f"{ciri['durasi_dtk']} dtk dengan label frame yang berubah di dalam shot: "
                    "pola grafik terbangun parametrik — dianimasikan dengan kode mengikuti "
                    "karakter acuan", "A2-animate")
        return ("BUAT prosedural",
                f"penanda diagram v1 aktif (blok datar {t['blok_datar_pct']}%, kepadatan tepi "
                f"{t['kepadatan_tepi']}): diagram/peta/bagan berkarakter datar sederhana — "
                "dibuat prosedural mengikuti karakter terukurnya", "A2-diagram")
    # A3 — render 3D spesifik (desaturasi + permukaan datar ATAU render lembut)
    if (ciri["sat_rata"] <= SAT_RENDER_MAKS and t["entropi"] >= ENTROPI_RENDER_MIN
            and (t["blok_datar_pct"] >= DATAR_RENDER_MIN or t["tajam"] <= TAJAM_RENDER_MAKS)):
        pemicu = (f"blok datar {t['blok_datar_pct']}%" if t["blok_datar_pct"] >= DATAR_RENDER_MIN
                  else f"ketajaman rendah {t['tajam']:.0f}")
        return ("GENERATE AI",
                f"ciri render: saturasi {ciri['sat_rata']} (≤ {SAT_RENDER_MAKS:.0f}), entropi "
                f"{t['entropi']}, {pemicu}: pola rekonstruksi/animasi spesifik yang tidak ada "
                "arsipnya — jalur generate", "A3-render")
    # A4 — kartu/grafis datar yang luput dari penanda diagram
    if (t["blok_datar_pct"] >= DATAR_KARTU_MIN and t["entropi"] < ENTROPI_KARTU_MAKS
            and t["kepadatan_tepi"] < TEPI_KARTU_MAKS):
        return ("BUAT prosedural",
                f"blok datar {t['blok_datar_pct']}% dengan entropi {t['entropi']} dan tepi "
                f"{t['kepadatan_tepi']}: kartu/grafik vektor datar (penanda diagram luput) — "
                "dibuat prosedural", "A4-kartu-datar")
    # A5 — fotografis: tekstur foto kaya tepi
    if t["kepadatan_tepi"] >= TEPI_FOTO_MIN:
        if ciri["durasi_dtk"] >= DURASI_ARSIP_MIN:
            return ("ARSIP-STILL",
                    f"kepadatan tepi {t['kepadatan_tepi']} (fotografis) dan ditahan "
                    f"{ciri['durasi_dtk']} dtk: pola foto/still yang memang ditahan — "
                    "dicari berkas arsip/still-nya", "A5-arsip")
        return ("CARI",
                f"kepadatan tepi {t['kepadatan_tepi']} (tekstur fotografis): pola generik "
                "yang bisa dipenuhi stok/arsip bergerak", "A5-cari")
    # A6 — bawaan: pola generik tanpa ciri create yang menonjol
    return ("CARI",
            "tidak ada ciri create yang menonjol pada angka v1/v2 shot ini: pola generik — "
            "dicari dulu; kegagalan pencarian adalah keputusan G-FOOTAGE, bukan di sini", "A6-bawaan")

def buat_brief(ciri, jalur, pola_label):
    ringkas = (f"{jalur} mengikuti pola {pola_label}: palet target "
               f"{', '.join(ciri['palet_target'])} (sat {ciri['sat_rata']}, cerah "
               f"{ciri['cerah_rata']}), komposisi {ciri['kelas_komposisi']}, "
               f"cahaya {ciri['kelas_cahaya']}, transisi masuk "
               f"{ciri['transisi_masuk'].get('jenis')}, durasi ±{ciri['durasi_dtk']} dtk.")
    return {"ringkasan": ringkas,
            "palet_target": ciri["palet_target"],
            "kelas_komposisi": ciri["kelas_komposisi"],
            "kelas_cahaya": ciri["kelas_cahaya"],
            "transisi_masuk": ciri["transisi_masuk"].get("jenis"),
            "durasi_target_dtk": ciri["durasi_dtk"],
            "skala_shot": None,
            "catatan": "skala/objek/latar menunggu V3 (K-penuh); brief ini hanya dari v1+v2 [T]"}

def entri_spesifikasi(shot_produksi, pola_label, ciri, tol, prot):
    jalur, alasan, aturan = putuskan(ciri, prot)
    ciri_keluar = {k: v for k, v in ciri.items() if not k.startswith("_")}
    return {
        "shot_produksi": shot_produksi,
        "pola_acuan": pola_label,
        "ciri_spesifikasi": ciri_keluar,
        "jalur_rekomendasi": jalur,
        "alasan": alasan,
        "aturan": aturan,
        "toleransi": {"jarak_palet_maks": tol["jarak_palet_maks"],
                      "sat_toleransi_pct": tol["sat_toleransi_pct"],
                      "cerah_toleransi_pct": tol["cerah_toleransi_pct"],
                      "komposisi_harus": tol["komposisi_harus"]},
        "brief_create": buat_brief(ciri, jalur, pola_label) if jalur in JALUR_CREATE else None,
        "status": "baku kerja — diratifikasi user 2026-12-02",
    }

# ---------- pencocokan pola untuk mode produksi ----------

KATA_DIAGRAM = ("peta", "diagram", "bagan", "grafik", "kartu", "garis waktu", "denah", "tabel", "chart")
KATA_FOTO = ("foto", "lukisan", "potret", "satelit", "gambar")
KATA_DOKUMEN = ("dokumen", "arsip", "manuskrip", "halaman", "surat", "daftar kata")
KATA_ANIMASI = ("animasi", "bergerak", "tumbuh", "berjalan", "animasi", "parametrik")

def skor_pola(teks, ciri):
    skor = 0.0
    t = ciri["tekstur"]
    if any(k in teks for k in KATA_DIAGRAM) and ciri["penanda_diagram"]:
        skor += 3
        jenis = (ciri.get("jenis_diagram") or "").lower()
        if jenis and any(k in teks for k in KATA_DIAGRAM if k in jenis):
            skor += 2  # jenis diagram protokol menyebut kata yang sama (mis. "peta")
    if any(k in teks for k in KATA_FOTO + KATA_DOKUMEN):
        if t["kepadatan_tepi"] >= TEPI_FOTO_MIN or (t["entropi"] >= 7.0 and t["tajam"] >= 3000):
            skor += 3 + t["kepadatan_tepi"]  # seri dipecah kepadatan tepi (tekstur foto terkuat)
    if any(k in teks for k in KATA_DOKUMEN) and "dokumen" in (ciri.get("kelas_frame") or "").lower():
        skor += 4  # kelas dokumen protokol adalah sinyal terkuat untuk niat dokumen/arsip
    return skor

def pilih_pola(teks, semua_ciri):
    """semua_ciri: list (nomor_shot, ciri). Mengembalikan nomor shot pola."""
    dinilai = [(skor_pola(teks, c), n) for n, c in semua_ciri]
    maks = max(s for s, _ in dinilai)
    if maks > 0:
        return min(n for s, n in dinilai if s == maks)
    # tanpa kata kunci cocok: pola generik = shot dengan skor komposisi median
    terurut = sorted(semua_ciri, key=lambda nc: (nc[1]["skor_komposisi"] is None,
                                                 nc[1]["skor_komposisi"] or 0))
    return terurut[len(terurut) // 2][0]

# ---------- mode cek kandidat ----------

def komposisi_setara(target, kandidat):
    if target is None or kandidat is None:
        return None
    if target == kandidat or target == "campuran":
        return True
    return any(target in g and kandidat in g for g in SETARA)

def mode_cek(a):
    spec = muat_json(a.spec, "berkas spesifikasi")
    entri = [e for e in spec.get("spesifikasi", []) if e.get("shot_produksi") == a.untuk]
    if not entri:
        gagal(f"shot {a.untuk!r} tidak ada di spesifikasi {a.spec} "
              f"(ada: {[e.get('shot_produksi') for e in spec.get('spesifikasi', [])][:20]})")
    e = entri[0]
    if e["jalur_rekomendasi"] in JALUR_CREATE:
        hasil = {"shot_produksi": a.untuk, "jalur_rekomendasi": e["jalur_rekomendasi"],
                 "vonis": "TIDAK BERLAKU",
                 "catatan": "jalur shot ini create — tidak ada kandidat footage untuk dicek; "
                            "yang berlaku brief_create-nya"}
        keluarkan(hasil, a.out)
        return
    vd = ambil_visual_dalam(a.cek)
    kv1 = vd["v1"]["shot"][0]
    kv2 = (vd["v2"].get("shot") or [{}])[0]
    c = e["ciri_spesifikasi"]; tol = e["toleransi"]
    periksa = []
    # palet: ΔE76 warna dominan kandidat ke warna target terdekat
    dom_k = kv1["palet"][0]["hex"]
    jarak = min(delta_e76(dom_k, h) for h in c["palet_target"])
    periksa.append({"ciri": "jarak_palet", "target": c["palet_target"], "kandidat": dom_k,
                    "selisih": round(jarak, 2), "ambang": tol["jarak_palet_maks"],
                    "lolos": jarak <= tol["jarak_palet_maks"]})
    for ciri_nama, kunci_tol in (("sat_rata", "sat_toleransi_pct"), ("cerah_rata", "cerah_toleransi_pct")):
        target = c[ciri_nama]; kand = kv1[ciri_nama]
        batas = abs(target) * tol[kunci_tol] / 100.0
        periksa.append({"ciri": ciri_nama, "target": target, "kandidat": kand,
                        "selisih": round(abs(kand - target), 2), "ambang": round(batas, 2),
                        "lolos": abs(kand - target) <= batas})
    setara = komposisi_setara(c["kelas_komposisi"], kv2.get("teknik_dominan"))
    periksa.append({"ciri": "kelas_komposisi", "target": c["kelas_komposisi"],
                    "kandidat": kv2.get("teknik_dominan"), "selisih": None,
                    "ambang": tol["komposisi_harus"], "lolos": bool(setara)})
    gagal_ciri = [p["ciri"] for p in periksa if not p["lolos"]]
    hasil = {"shot_produksi": a.untuk, "pola_acuan": e["pola_acuan"],
             "jalur_rekomendasi": e["jalur_rekomendasi"],
             "kandidat_visual_json": a.cek,
             "vonis": "LOLOS" if not gagal_ciri else "GAGAL",
             "periksa": periksa,
             "alasan_gagal": ([f"ciri {g} meleset dari ambang terukur (lihat periksa)"
                               for g in gagal_ciri] if gagal_ciri else []),
             "status": "baku kerja — diratifikasi user 2026-12-02"}
    keluarkan(hasil, a.out)

def keluarkan(hasil, out):
    teks = json.dumps(hasil, ensure_ascii=False, indent=2)
    if out:
        with open(out, "w") as f:
            f.write(teks + "\n")
        print(f"tertulis: {out}")
    else:
        print(teks)

# ---------- mode buat ----------

def mode_buat(a):
    vd = ambil_visual_dalam(a.visual_json)
    tol, sumber_tol = muat_toleransi(a.toleransi)
    protokol, sumber_prot = muat_protokol(a.protokol)
    v2_shot = {s["shot"]: s for s in vd["v2"].get("shot", [])}
    v2_frame = {}
    for f in vd["v2"].get("frame", []):
        v2_frame.setdefault(f["shot"], []).append(f)
    judul = a.judul or os.path.basename(os.path.dirname(os.path.abspath(a.visual_json))) or "acuan"
    semua = []
    for s in vd["v1"]["shot"]:
        n = s["shot"]
        c = ciri_shot(vd, s, v2_shot.get(n), v2_frame.get(n, []), protokol.get(n), tol)
        semua.append((n, c, s))
    peta = {n: c for n, c, _ in semua}
    entri = []
    if a.shot:
        if not os.path.exists(a.shot):
            gagal(f"daftar shot produksi tidak ditemukan: {a.shot}")
        with open(a.shot, newline="") as f:
            baris = list(csv.DictReader(f))
        if not baris:
            gagal(f"daftar shot produksi kosong: {a.shot}")
        for b in baris:
            sid = (b.get("id") or "").strip()
            if not sid:
                gagal("setiap baris daftar shot wajib punya kolom 'id'")
            pola_ref = (b.get("pola_acuan") or "").strip()
            if pola_ref:
                try:
                    n_pola = int(pola_ref)
                except ValueError:
                    gagal(f"pola_acuan baris {sid} bukan nomor shot: {pola_ref!r}")
                if n_pola not in peta:
                    gagal(f"pola_acuan baris {sid} = shot {n_pola} tidak ada di visual.json acuan")
                cara = "disebut eksplisit di daftar shot"
            else:
                teks = ((b.get("deskripsi") or "") + " " + (b.get("niat_visual") or "")).lower()
                if not teks.strip():
                    gagal(f"baris {sid} tanpa pola_acuan wajib punya deskripsi/niat_visual untuk dicocokkan")
                n_pola = pilih_pola(teks, [(n, c) for n, c, _ in semua])
                cara = "pencocokan kata kunci [T] dari deskripsi/niat"
            c = peta[n_pola]
            rentang = next(s["rentang"] for n2, _, s in semua if n2 == n_pola)
            label = f"shot {n_pola} ({judul}, {rentang[0]:.1f}–{rentang[1]:.1f} dtk)"
            e = entri_spesifikasi(sid, label, c, tol, protokol.get(n_pola))
            e["pencocokan_pola"] = cara
            # niat gerak parametrik dari naskah menimpa BUAT -> ANIMATE (aturan produksi, dicatat)
            teks = ((b.get("deskripsi") or "") + " " + (b.get("niat_visual") or "")).lower()
            if e["jalur_rekomendasi"] == "BUAT prosedural" and any(k in teks for k in KATA_ANIMASI):
                e["jalur_rekomendasi"] = "ANIMATE kode"
                e["alasan"] += " Niat visual naskah meminta gerak parametrik — jalur dinaikkan " \
                               "dari BUAT prosedural ke ANIMATE kode."
                e["aturan"] += "+niat-animasi"
                e["brief_create"] = buat_brief(c, "ANIMATE kode", label)
            entri.append(e)
    else:
        for n, c, s in semua:
            label = f"shot {n} ({judul}, {s['rentang'][0]:.1f}–{s['rentang'][1]:.1f} dtk)"
            entri.append(entri_spesifikasi(f"S{n:02d}", label, c, tol, protokol.get(n)))
    catatan = [
        "Lapis K-minimal: spesifikasi hanya dari v1+v2 — objek_wajib, latar, dan skala_shot "
        "bernilai null (menunggu V3/K-penuh), bukan dikarang.",
        f"Toleransi dari {sumber_tol}; angka toleransi baku kerja — diratifikasi user "
        "2026-12-02 (keputusan D3), tetap dapat direvisi.",
    ]
    if "v3" in vd:
        catatan.append("visual.json acuan punya seksi v3, tetapi K-minimal belum mengkonsumsinya "
                       "(itu wilayah K-penuh).")
    if sumber_prot:
        catatan.append(f"Catatan protokol V4 dipakai dari: {sumber_prot} — kelas komposisi "
                       "protokol mengalahkan label v2 pada shot yang tercatat.")
    else:
        catatan.append("Tanpa catatan protokol V4: kelas komposisi = label v2 mentah dan "
                       "penanda diagram = vonis v1 (keduanya punya salah kenal yang dikenal — "
                       "lihat uji V2/V4).")
    hasil = {
        "lapis": "K-minimal",
        "versi_skill": "3.6.0",
        "status": "baku kerja — diratifikasi user 2026-12-02",
        "sumber_acuan": {"visual_json": a.visual_json, "judul": judul,
                         "jumlah_shot_acuan": len(semua),
                         "kedalaman_acuan": vd.get("kedalaman")},
        "mode": "produksi (--shot)" if a.shot else "acuan (per shot acuan)",
        "catatan": catatan,
        "spesifikasi": entri,
    }
    with open(a.out, "w") as f:
        json.dump(hasil, f, ensure_ascii=False, indent=2)
        f.write("\n")
    # tabel baca di samping JSON (untuk G-FOOTAGE)
    md = os.path.splitext(a.out)[0] + ".md"
    with open(md, "w") as f:
        f.write(f"# Spesifikasi Keputusan Sumber — {judul} (Lapis K-minimal — baku kerja, diratifikasi user 2026-12-02)\n\n")
        f.write("Keluaran `keputusan_sumber.py` — dasar vonis G-FOOTAGE (footage-finder) "
                "dan brief create (video-creator). Angka lengkap per shot ada di berkas JSON "
                "sebelahnya; tabel ini ringkasannya.\n\n")
        f.write("| Shot | Pola acuan | Jalur | Transisi masuk | Palet target | Komposisi | Alasan |\n")
        f.write("|---|---|---|---|---|---|---|\n")
        for e in entri:
            c = e["ciri_spesifikasi"]
            f.write(f"| {e['shot_produksi']} | {e['pola_acuan']} | {e['jalur_rekomendasi']} | "
                    f"{c['transisi_masuk'].get('jenis')} | {', '.join(c['palet_target'])} | "
                    f"{c['kelas_komposisi']} | {e['alasan']} |\n")
        f.write("\nCatatan:\n\n")
        for ctn in catatan:
            f.write(f"- {ctn}\n")
    print(f"tertulis: {a.out} ({len(entri)} entri) + {md}")

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("visual_json", nargs="?", help="visual.json acuan (mode buat)")
    ap.add_argument("--out", help="berkas spesifikasi keluaran (mode buat) / hasil cek (mode cek, opsional)")
    ap.add_argument("--shot", help="daftar shot produksi CSV (mode produksi)")
    ap.add_argument("--protokol", help="catatan protokol V4 (JSON per shot)")
    ap.add_argument("--toleransi", help="berkas toleransi JSON penimpa bawaan")
    ap.add_argument("--judul", help="label karya acuan untuk kolom pola_acuan")
    ap.add_argument("--spec", help="berkas spesifikasi (mode cek)")
    ap.add_argument("--cek", help="visual.json kandidat yang dicek (mode cek)")
    ap.add_argument("--untuk", help="id shot_produksi yang dicek (mode cek)")
    a = ap.parse_args()
    if a.cek or a.spec:
        if not (a.spec and a.cek and a.untuk):
            gagal("mode cek butuh --spec, --cek, dan --untuk sekaligus")
        mode_cek(a)
        return
    if not a.visual_json:
        gagal("sebutkan visual.json acuan (mode buat) atau --spec + --cek + --untuk (mode cek)")
    if not a.out:
        gagal("--out wajib pada mode buat")
    mode_buat(a)

if __name__ == "__main__":
    main()
