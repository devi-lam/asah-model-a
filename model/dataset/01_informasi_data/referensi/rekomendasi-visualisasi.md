# Rekomendasi Visualisasi Dasbor Pemilik — Sentra-Kas

| | |
|---|---|
| Untuk | Data scientist (keputusan APA yang ditampilkan), full stack engineer (CARA membangunnya) |
| Tanggal | 24 November 2026 |
| Dasar | `docs/spesifikasi-analitik.md` (definisi metrik M1–M10), profil data `data/scripts/explore.py`, prototipe di `data/notebooks/01_analisis_dataset.ipynb` (ditandai **[V-n]**) |
| Status | Usulan. Pilihan pustaka grafik dan detail UI adalah keputusan full stack |

> Prototipe di notebook digambar dari dataset **sintetis**. Bentuk dan aturan visualnya berlaku untuk data produksi.
> Angka dan pola di dalamnya tidak.

---

## 1. Prinsip umum

### 1.1 Batasan perangkat (Galaxy Tab A7 Lite, RAM 2 GB)

- **Semua angka dihitung di database.** Tablet hanya menerima hasil RPC yang sudah teragregasi:
  - maksimal ±100 titik per grafik dan ±50 KB per respons;
  - jangan kirim baris transaksi ke browser untuk digambar.
- **Pustaka grafik ringan.** Ini usulan, keputusan akhir ada di full stack:
  - Bar, KPI, heatmap, dan *range bar* cukup dibuat sebagai komponen SVG Preact sendiri, tanpa pustaka tambahan. Semua bentuk di dokumen ini sederhana.
  - Grafik garis deret waktu bisa memakai komponen SVG yang sama, atau pustaka kecil berbasis canvas seperti uPlot (puluhan KB).
  - Hindari pustaka besar (ECharts, Plotly) dan pustaka yang bergantung pada React penuh (Recharts). Ukur dengan *bundle analyzer* sebelum memilih.
- **Tidak ada animasi berulang atau transisi berat.** Saat data dimuat ulang, tampilkan render lama dengan opasitas dikurangi, bukan *skeleton* yang berkedip.
- **Ukuran layar:**
  - Portrait 800 × 1340: satu kolom.
  - Landscape 1340 × 800: dua kolom, dengan KPI selalu di baris teratas selebar layar.
  - Teks sumbu minimal 12 px, teks nilai utama minimal 28 px.

### 1.2 Interaksi

- **Satu baris filter di atas semua komponen:**
  - Pilihan periode: *Hari ini*, *7 hari*, *28 hari*, *Bulan ini*, *Kustom*.
  - Semua grafik memakai periode yang sama. Tidak ada filter terpisah di dalam kartu grafik.
- **Tooltip dibuka dengan ketukan**, karena ini perangkat sentuh:
  - Area ketuk minimal 24 px.
  - Tooltip hanya pelengkap. Setiap nilai juga harus bisa dibaca lewat label langsung atau **tampilan tabel**, dengan tombol "Tabel" di setiap kartu.
- **"Hari ini" adalah hari berjalan.** Titik hari ini digambar berongga dan diberi label "s/d jam HH:MM". Perbandingannya dengan kemarin sampai jam yang sama (aturan di spesifikasi 2.2).

### 1.3 Warna (palet tervalidasi)

| Peran | Terang | Gelap | Dipakai untuk |
|---|---|---|---|
| Seri 1 (biru) | `#2a78d6` | `#3987e5` | Seri utama: periode kini, bar terlaris, titik prediksi |
| Seri 2 (oranye) | `#eb6834` | `#d95926` | Seri kedua bila memang ada 2 entitas |
| Seri 3 (aqua) | `#1baf7a` | `#199e70` | Seri ketiga. Kontras < 3:1 di latar terang, jadi **wajib diberi label langsung** |
| Pembanding / de-emphasis | `#c3c2b7` | `#383835` | Periode sebelumnya, "lainnya" |
| Sekuensial | `#cde2fb` → `#0d366b` | tangga yang sama, divalidasi untuk latar gelap | Heatmap (satu hue, makin gelap makin banyak) |
| Divergen | biru ↔ merah `#e34948`, titik tengah abu | — | Perubahan naik/turun bila diperlukan |
| Status | baik `#0ca30c`, waspada `#fab219`, serius `#ec835a`, kritis `#d03b3b` | sama | **Hanya** untuk status (mis. selisih kas, VOID melewati ambang), selalu disertai ikon dan label |

- Palet kategori lulus validator CVD (ΔE adjacent terburuk 9,2) untuk 3 slot pertama.
- **Warna mengikuti entitas, bukan peringkat.** Kategori "Makanan kucing" selalu berwarna sama walaupun filter mengubah urutannya.
- Teks nilai dan label memakai warna teks (hitam/abu), tidak pernah warna seri.

---

## 2. Rekomendasi per komponen

Urutan tampilan di layar sama dengan urutan tabel ini, mengikuti prioritas keputusan pemilik.

| ID | Komponen (metrik) | Bentuk | Alasan dari data | Detail encoding | Tampilan tabel |
|---|---|---|---|---|---|
| **V-1** | KPI: omzet, transaksi, rata-rata **+ median**, unit terjual (M1–M4) | **Baris 4 *stat tile***: nilai besar + "▲/▼ x% vs periode sebelumnya" (+ *sparkline* 7 hari, opsional) | Rata-rata Rp 3,86 jt vs median Rp 251 rb (15×). Tanpa median, pemilik salah membaca "transaksi tipikal" | Panah + kata "naik/turun", bukan warna saja. Lencana "didominasi 1 transaksi besar" bila 1 transaksi > 30% omzet periode | Satu tabel: metrik × (kini, lalu, % ubah) |
| **V-2** | Tren harian vs periode sebelumnya (M5) | **Grafik garis**: periode kini (biru) vs sebelumnya (abu), sumbu-x = hari ke-1…L | Tren dominan (136 → 561 → 116 trx/hari). Perbandingan periode lebih bermakna daripada pola mingguan, yang tidak ada | **Satu sumbu.** Omzet dan transaksi **tidak** digabung dalam satu grafik berdua sumbu: pakai tombol ganti "Omzet / Transaksi". Label "kini"/"lalu" di ujung garis | Tanggal, nilai kini, nilai lalu |
| **V-3** | Produk terlaris, unit **dan** omzet (M6a/M6b) | **Bar horizontal berperingkat**, 10 teratas, satu warna. Dua tab, atau dua panel di landscape | Spearman qty vs omzet 0,49. Hanya 8–12 dari top-10/20 yang sama. Satu daftar saja menyesatkan | Nama + **SKU** (1.275 produk hanya punya 740 nama unik). Nilai di ujung bar. Nama panjang dipotong dengan "…", dan nama lengkap tampil saat diketuk | Peringkat, nama, SKU, unit, omzet item |
| **V-4** | Produk tidak terjual N hari (M7) | **Stat tile** (jumlah produk) + **tabel** yang bisa diurutkan. Bukan grafik | 91 produk ≥ 30 hari (dataset). Keputusan per produk (retur ke supplier, promo, berhenti stok) butuh daftar, bukan bentuk visual | Pilihan N: 14 / 30 / 60. Kolom: nama, SKU, hari sejak terjual, stok. Urut stok menurun | Komponen ini memang tabel |
| **V-5** | Aktivitas per kasir: transaksi, omzet, VOID, selisih kas (M8/M8b) | **Tabel** per kasir + **meter list** VOID rate (bar tipis per baris terhadap ambang) | Dataset tidak punya kasir, VOID, atau shift, jadi pola **tidak bisa dinilai**. Ini masalah utama toko (pengawasan) | Status warna **hanya** bila melewati ambang (Q7), dengan ikon + teks "perlu dicek". Tidak ada peringkat "kasir paling mencurigakan". Ketuk baris untuk melihat daftar transaksi VOID/selisih | Komponen ini memang tabel |
| **V-6** | Heatmap hari × jam (M9) | **Heatmap** 7 × jam buka, sekuensial biru, 28 hari terakhir | Di dataset rata 24 jam (CV antar sel 0,038, 25% trx pukul 00–06), jadi **belum informatif**. Untuk jadwal kasir pada data produksi, ini bentuk yang paling langsung | Sel = rata-rata transaksi per jam. Legenda skala. Hanya jam buka (Q6). Tooltip: hari, jam, rata-rata | Hari × jam (angka) |
| **V-7** | Prediksi kebutuhan 7 hari (M10) | **Dot + range bar** per produk: titik = perkiraan, pita = rentang 80%. 10–15 produk teratas, laris/sedang | Ketidakpastian per produk besar (WAPE MA7 93%, rentang lebar). Hanya menampilkan titik memberi kesan pasti yang palsu | Tanda stok saat ini sebagai garis tegak kecil, **hanya** setelah stok andal (data impor: 68,8% stok ≤ 0). Label "akurasi rendah" untuk produk jarang. Footer: `model_tag`, tanggal, "memakai rata-rata 7 hari" bila fallback | Produk, SKU, perkiraan, bawah, atas, stok |
| **V-8** | Kartu analisis AI | **Kartu teks**: 3 ringkasan + 3 rekomendasi | Ditulis dari snapshot angka (spesifikasi 4.2) | Sumber dan waktu ("AI, 06:00" atau "template otomatis"). Setiap kalimat bisa diketuk menuju komponen rujukannya | — |

### Komponen TAMBAHAN

| ID | Komponen | Bentuk | Catatan |
|---|---|---|---|
| V-9 | Penjualan per kategori (setelah kategori dikurasi, Q4) | Bar horizontal berperingkat, satu warna | **Jangan pie/donut.** Saat ini hanya 2 kategori (95,8% vs 4,2%), cukup ditampilkan sebagai angka |
| V-10 | Member vs non-member | *Stat tile* ("64% transaksi oleh pelanggan tercatat") + *thin segmented bar* | Hanya 2 bagian, jadi grafik bar tidak diperlukan |
| V-11 | Risiko stok habis (prediksi 7 hari > stok) | Daftar/tabel dengan status "waspada" (ikon + label) | Aktif setelah stok opname awal |
| V-12 | Anomali per kasir: transaksi Rp 0, PENDING menggantung, di luar jam buka, item tanpa scan | Tabel hitungan per kasir | Fase 2 pengawasan. Di dataset, 10,7% transaksi bernilai Rp 0 |
| V-13 | Prediksi transaksi harian 7 hari (Model B, bila Q9 disetujui) | Kolom 7 hari dengan pita rentang + garis MA7 abu | Untuk jadwal kasir. Model eksploratori WAPE 7,1% vs MA7 10,6% |
| V-14 | Komposisi metode bayar (produksi saja) | Bar bertumpuk tipis per hari atau *thin segmented bar* | Dataset tidak mencatat metode bayar |

---

## 3. Tata letak

**Portrait (800 px), satu kolom:**
1. Filter periode
2. V-1 KPI (2 × 2 tile)
3. V-8 kartu AI
4. V-2 tren
5. V-7 prediksi
6. V-3 terlaris
7. V-4 tidak terjual
8. V-5 kasir
9. V-6 heatmap

**Landscape (1340 px), dua kolom:**
- Baris teratas: KPI 4 tile, selebar layar.
- Kolom kiri: V-2, V-3, V-6.
- Kolom kanan: V-8, V-7, V-4, V-5.

Kartu dengan data yang **belum bermakna** tetap ditampilkan dengan keterangan, bukan grafik kosong. Contohnya V-6 sebelum ada 4 minggu data dan V-5 sebelum ada shift: "Butuh minimal 4 minggu data untuk pola jam."

---

## 4. Yang sebaiknya tidak dibuat

| Jangan | Alasan | Gantinya |
|---|---|---|
| Grafik dua sumbu (omzet + transaksi) | Kesejajaran dua skala itu arbitrer dan menciptakan korelasi palsu | Tombol ganti metrik (V-2), atau dua grafik |
| Pie/donut untuk kategori, metode bayar, member | Sulit membandingkan nilai yang berdekatan; hanya 2 bagian | Bar berperingkat atau *stat tile* |
| Grafik hari dalam seminggu atau tanggal dalam bulan yang terpisah | Tidak ada sinyal (indeks 0,97–1,03) dan redundan dengan heatmap | V-6 |
| Prediksi hanya berupa titik/angka | Menyembunyikan ketidakpastian yang besar | V-7 dot + rentang |
| Angka di setiap titik grafik garis | Bising dan tidak terbaca | Label di ujung garis + tooltip + tabel |
| Heatmap pelangi | Tidak bisa dibaca urutannya, gagal untuk buta warna | Satu hue, terang → gelap |
| Warna status untuk seri biasa | Merah/hijau harus berarti status | Palet kategori |
| Grafik laba, margin, HPP, diskon | Di luar cakupan | — |
| Peringkat "kasir paling curang" | Tuduhan dari data agregat. Data dasbor bukan bukti | Tabel netral + "perlu dicek" pada transaksi spesifik |
| Menampilkan data impor sintetis sebagai data toko | Pemilik akan melihat omzet miliaran per hari | Hanya di lingkungan dev/uji beban (Q5) |

---

## 5. Aksesibilitas (wajib untuk semua kartu)

- Setiap grafik punya **tampilan tabel** yang setara.
- Grafik dengan ≥ 2 seri punya legenda. Bila ≤ 4 seri, setiap seri juga diberi label langsung.
- Makna tidak pernah dibawa oleh warna saja. Status selalu memakai ikon + teks. Perubahan selalu memakai ▲/▼ + kata.
- Mode gelap memakai tangga warna gelap dari palet yang sama (tabel 1.3), bukan inversi otomatis.
- Angka memakai format Indonesia: titik pemisah ribuan (Rp 1.234.567). Singkatan sumbu: rb, jt, M.

---

## 6. Peta ke prototipe notebook

| Prototipe di `01_analisis_dataset.ipynb` | Komponen |
|---|---|
| Bagian 6: baris KPI | V-1 |
| Bagian 6: omzet harian periode kini vs sebelumnya | V-2 |
| Bagian 6: top 10 unit & omzet item | V-3 |
| Bagian 6: tabel produk tidak terjual ≥ 30 hari | V-4 |
| Bagian 4: heatmap hari × jam | V-6 |
| Bagian 6: dot + rentang prediksi 7 hari | V-7 |
| Bagian 5: simulasi kategori dari nama produk | V-9 (setelah kurasi) |

V-5 (kasir) tidak bisa diprototipekan karena datanya tidak ada. Bentuknya perlu diuji memakai data seed/mock (spesifikasi 6.1).
