# Spesifikasi Analitik Sentra-Kas: Dasbor, Model Prediksi, dan Analisis AI

| | |
|---|---|
| Disusun untuk | Data scientist (pemilik keputusan metrik dan target), AI engineer, full stack engineer |
| Tanggal | 24 November 2026 |
| Sumber data | `data/processed/` (hasil `clean_legacy.py`, aturan 24-11-2026), dicek silang ke `data/raw/` (mode `ro`) |
| Skrip bukti | `data/scripts/explore.py` (profil data), `data/scripts/baseline_check.py` (backtest baseline), keduanya hanya mencetak ke stdout. `data/scripts/build_model_datasets.py` membuat dataset model yang sudah di-split (3.8) |
| Dokumen terkait | `data/notebooks/01_analisis_dataset.ipynb` (analisis + prototipe grafik), `docs/rekomendasi-visualisasi.md` (bentuk visual tiap komponen) |
| Status | Usulan. Belum ada perubahan pada `schema.sql`, `data/raw/`, atau file konteks |

> **Peringatan utama.** Dataset ini **sintetis**. Angka di dokumen ini dipakai untuk memilih *metode* dan *definisi*, bukan untuk menyimpulkan perilaku pelanggan Bugis Petshop. Semua ambang dan kalibrasi harus dihitung ulang setelah ada data produksi minimal 8 minggu.

Cara mereproduksi semua angka:

```bash
data/.venv/Scripts/python data/scripts/explore.py
data/.venv/Scripts/python data/scripts/baseline_check.py
```

---

## 1. Ringkasan temuan data

### 1.1 Dimensi

| Hal | Nilai |
|---|---|
| Rentang data | 28-10-2025 s/d 06-10-2026 (WITA). 344 hari kalender, setiap hari ada transaksi |
| Transaksi | 133.843 total: SALE/COMPLETED 122.562 · SALE/PENDING 5.200 · PURCHASE/COMPLETED 5.824 · PURCHASE/PENDING 257 |
| VOID / CANCELLED | **0 / 0**. Legacy tidak punya status pembatalan |
| Produk | 1.275, semuanya aktif dan semuanya pernah terjual |
| Kategori | **2** (Barang 1.220 produk, Jasa 55). Dibangun ulang dari `product_type`. Kolom raw `product_category_name` tidak berguna: 1.232 berisi "JASA", 22 berisi " jasa ", 21 kosong |
| Pelanggan | 22.445 di master, 12.314 pernah bertransaksi |
| Item SALE COMPLETED | 164.716 baris. Rata-rata 2,33 item per transaksi yang punya item. 54,4% transaksi hanya berisi 1 item, 78,6% berisi ≤ 2 item |
| Omzet SALE COMPLETED | Rp 473,17 miliar (`total_amount`) |

### 1.2 Sebaran penjualan per produk

- **Pareto omzet:** 260 produk (20,4%) menyumbang 80% omzet item. Untuk qty, 391 produk (30,7%) menyumbang 80%. Top-10 produk = 17,3% omzet, top-1 = 3,3%.
- **Peringkat qty dan omzet berbeda.** Korelasi Spearman 0,489. Dari top-20 qty dan top-20 omzet, hanya 12 produk yang sama. Artinya dasbor perlu menampilkan dua peringkat.
- **Sparsity** (342 hari, tanpa hari pertama dan terakhir):
  - Median produk terjual pada 53 hari, sehingga median porsi hari nol per produk 84,5%.
  - Desil 10% terjual pada 36 hari, desil 90% pada 132 hari.
  - Tidak ada produk dengan 0 hari terjual.

  | Kelompok usulan (porsi hari terjual) | Produk | Porsi omzet item | Porsi qty (bersih) |
  |---|---|---|---|
  | **laris** (≥ 50% hari) | 76 | 36,0% | 43,7% |
  | **sedang** (10–50%) | 1.095 | 61,3% | 54,0% |
  | **jarang** (< 10%) | 104 | 2,6% | 2,3% |

- **Produk tidak terjual N hari** (relatif ke 06-10-2026): ≥ 7 hari 245 produk, ≥ 14 hari 175, ≥ 30 hari 91, ≥ 60 hari 13, ≥ 90 hari 0. Angka ini membesar karena periode akhir sangat sepi (September 2026 hanya 116 trx/hari).
- **Kategori:** Barang 95,84% omzet item, Jasa 4,16%. Dengan hanya 2 kategori, analisis per kategori hampir tidak informatif.
- **Peluang kategori yang lebih bermakna.** Nama produk tampak asli katalog petshop, misalnya "RC KITTEN PERSIAN 32 2KG", "PASIR …", "KANDANG …". Uji kata kunci sederhana sudah memetakan 50,5% produk ke 6 kelompok: makanan kucing 350, grooming 107, pasir 100, aksesoris 89, obat/vitamin 16, makanan anjing 15. Ada 33 produk yang cocok ke lebih dari satu kelompok. **Catatan:** 1.275 produk hanya memakai 740 nama unik (lihat 1.5 no. 10), jadi nama tampaknya diambil dari katalog asli secara acak.

### 1.3 Pola waktu (tanpa hari pertama dan terakhir)

| Pola | Temuan | Kesimpulan |
|---|---|---|
| Hari dalam seminggu | Rata-rata trx per hari 333–339 untuk semua hari (indeks 1,00). Tanpa outlier, indeks omzet 0,97–1,03. Rasio terhadap MA7 terpusat 0,99–1,01 | **Tidak ada pola mingguan.** Catatan "lonjakan Selasa" di `data/CLAUDE.md` tidak terbukti setelah outlier dibuang |
| Jam | Setiap jam 4,0–4,3% transaksi. 25,0% transaksi terjadi pukul 00:00–05:59. Rasio jam teramai/tersepi 1,06×. CV heatmap 168 sel hanya 0,038 | **Artefak sintetis.** Toko fisik tidak buka 24 jam rata |
| Awal/akhir bulan | Trx per hari: tanggal 1–5: 323,6 · 6–24: 344,3 · 25–31: 332,5 | Tidak ada efek tanggal gajian yang berarti |
| Tren | Trx per hari: Nov-2025 136 → Apr-2026 561 → Sep-2026 116. Bentuk U terbalik dengan perubahan 4× | Tren sangat halus dan dominan. Kemungkinan besar artefak generator |
| Autokorelasi | Trx: lag 1 = 0,985, lag 7 = 0,978. Omzet: lag 1 = 0,268 | Jumlah transaksi sangat mudah ditebak. Omzet berisik karena outlier |
| Musiman tahunan | Data < 1 tahun | **Tidak dapat dinilai** |
| Variabilitas | Trx harian CV 0,473 (karena tren). Omzet harian CV 0,848 (semua) dan 0,493 (tanpa outlier) | |

### 1.4 Ketersediaan kolom

| Kolom/konsep | Dataset (`processed`) | Raw | `schema.sql` | Bisa dianalisis? |
|---|---|---|---|---|
| Kasir/operator | 1 user (`admin_legacy`) untuk 133.843 trx | `transaction_operator_*` kosong 100%. `cashflow` hanya "admin" | `transactions.operator_id` NOT NULL | **Tidak** (dataset), **ya** (produksi) |
| Shift kasir | `shift_id` kosong 100% | Tidak ada | `cash_shifts` | Tidak (dataset) |
| Status VOID | 0 | Hanya OK/TEMP/DRAFT | enum `VOID` | Tidak (dataset) |
| Retur (RETURN_IN) | Tidak ada `inventory_movements.csv` | Tidak ada | `inventory_movements` | Tidak (dataset) |
| Member/pelanggan | `customer_id` terisi 64,1% transaksi SALE. `points` = 0 untuk semua | `customer_uxid` terisi 82.545 trx | `customers`, tanpa flag keanggotaan | Ya, dengan catatan definisi |
| Supplier | Terisi 5,6% transaksi PURCHASE | | `supplier_id` | Sangat terbatas |
| Kategori | 2 nilai | Tidak berguna | `categories` | Terbatas |
| Barcode | 1 per produk, 0% berpola EAN/UPC (contoh "97 uC") | Kode produk legacy | `product_barcodes` 1:N | Hanya sebagai ID |
| Jam transaksi | Ada, presisi detik | `*_timestamp` | `created_at TIMESTAMPTZ` | Ya, tetapi polanya sintetis |
| Metode bayar | CASH 119.530, DEBT 952. Tidak tercatat di legacy | `cashbox` = "BANK" | enum 4 nilai | **Tidak bermakna** |
| Stok saat ini | 68,8% produk stok ≤ 0, 25 produk negatif | | `current_stock` | **Tidak andal** di dataset |
| Harga bertingkat | Tidak ada `product_prices.csv` | 2 baris tanpa selisih | `product_prices` | Tidak |

### 1.5 Masalah kualitas dan tanda data sintetis

1. **Outlier mendominasi omzet.**
   - 867 transaksi SALE ber-flag `TOTAL_OUTLIER` (0,7%) menyumbang **43,4% omzet**.
   - 382 transaksi di atas Rp 100 juta = 42,3% omzet. Transaksi terbesar Rp 8,04 miliar.
   - Transaksi outlier menyumbang **45,1% qty**.
   - Rata-rata nilai transaksi Rp 3,86 juta, padahal mediannya Rp 251 ribu (15×).
2. **Skala tidak wajar untuk UMKM:** rata-rata 338 trx/hari, omzet median Rp 1,10 miliar/hari, dan 22.445 pelanggan dalam setahun.
3. **Transaksi tanpa item:** 51.861 transaksi SALE (42,3%) tidak punya item valid, tetapi menyumbang 10,1% omzet. Total subtotal item hanya 93,7% dari omzet `total_amount`. `ITEMS_SUM_MISMATCH` mengenai 10,6% transaksi dengan nilai 60,5% omzet.
4. **Transaksi bernilai nol:** 13.121 transaksi (10,7%), 12.465 di antaranya juga tanpa item.
5. **Hari pertama dan terakhir dijepit.** 28-10-2025 punya 3.936 trx, dan 3.892 di antaranya pada satu timestamp `11:03:00`. 06-10-2026 punya 2.980 trx. Median hari lain 335.
6. **Pola jam rata 24 jam** dan **hari dalam seminggu rata** (lihat 1.3).
7. **Pelanggan tampak buatan *faker*** (misalnya "Darijan Farida, S.Ked"). 87,1% pelanggan bertransaksi > 1 kali, tetapi tidak ada satu pun yang menonjol (maksimum 38 trx).
8. **Qty janggal untuk eceran:** rata-rata 17,4, median 3, maksimum 6.500 pcs dalam satu baris.
9. **Data rusak lain dari pipeline:**
   - 28.423 nomor invoice kembar diberi akhiran.
   - 361 total bertanda negatif dibalik.
   - 875 baris qty ≤ 0 ditolak.
   - 16.775 baris `TYPE_MISMATCH` ditolak.
10. **Nama produk berulang:** 1.275 produk hanya punya 740 nama unik, dan 316 nama dipakai oleh lebih dari satu produk. Contohnya, "ADVOCAT TUBE 0.8ML 4KG-8KG" dipakai 59 produk dan "CATY STRESS DROPS" 43 produk, masing-masing dengan harga berbeda. Ini tanda sintetis. Dasbor harus menampilkan SKU di samping nama.
11. **Konsistensi yang baik:** `subtotal = unit_price × qty` pada 100% item, `created_at` item sama dengan transaksinya pada 100% baris, dan tidak ada qty pecahan.

---

## 2. Komponen dasbor

### 2.1 Penilaian kandidat

Skala: **Data** = tersedia di dataset / di `schema.sql`. **Manfaat** = nilai bagi keputusan pemilik (stok, jadwal kasir, produk, pengawasan). **Beban** = biaya query pada 1 tahun data (±134 ribu trx, ±173 ribu item, ukuran dataset ini).

| # | Komponen | Data (dataset / skema) | Manfaat | Beban | Keputusan |
|---|---|---|---|---|---|
| 1 | KPI omzet | ✔ / ✔ | Tinggi | Rendah (range scan + SUM) | **WAJIB** |
| 2 | KPI jumlah transaksi | ✔ / ✔ | Tinggi | Rendah | **WAJIB** |
| 3 | Rata-rata nilai transaksi (+ median) | ✔ / ✔ | Tinggi. Median wajib menyertai karena rata-rata 15× median | Rendah. Median butuh sort pada periode (≤ ±10 rb baris/bulan) | **WAJIB** |
| 4 | Item terjual (unit) | ✔ / ✔. Semua satuan `pcs`, kecuali 3 `jasa` | Sedang | Rendah | **WAJIB** |
| 5 | Tren harian vs periode sebelumnya | ✔ / ✔ | Tinggi | Rendah dengan agregat harian | **WAJIB** |
| 6 | Produk terlaris: qty **dan** omzet | ✔ / ✔. Spearman 0,489, irisan top-20 hanya 12 | Tinggi (stok dan produk) | Sedang (join item, GROUP BY produk) | **WAJIB** |
| 7 | Produk tidak terjual N hari | ✔ / ✔. 91 produk ≥ 30 hari | Tinggi (stok mati) | Sedang (MAX per produk) | **WAJIB** |
| 8 | Aktivitas per kasir: trx, omzet, VOID, selisih kas shift | ✘ (1 operator, 0 VOID, 0 shift) / ✔ | **Sangat tinggi**. Ini masalah utama: pengawasan kecurangan | Rendah (GROUP BY operator) | **WAJIB**, divalidasi dengan data seed/mock |
| 9 | Heatmap hari × jam | Kolom ✔, pola ✘ (rata, CV 0,038) / ✔ | Tinggi untuk jadwal kasir **jika** data nyata | Rendah (28 hari, 168 sel) | **WAJIB**, divalidasi dengan data seed. Dataset tidak bisa memvalidasi polanya |
| 10 | Prediksi permintaan 7 hari per produk | ✔ / ✔ (`sales_predictions`) | Tinggi (restok), disyaratkan project plan | Rendah (baca tabel hasil) | **WAJIB** |
| 11 | Penjualan per kategori | ✔, tetapi hanya 2 kategori (95,8% vs 4,2%) / ✔ | Rendah sekarang. Tinggi bila kategori dikurasi | Rendah | **TAMBAHAN**, aktif setelah kategori dikurasi |
| 12 | Member vs non-member | ✔ (64,1% trx, 61,1% omzet) / ✔, tanpa flag member | Sedang (loyalitas) | Rendah | **TAMBAHAN** |
| 13 | Stok di bawah `min_stock_alert` + risiko habis (prediksi 7 hari > stok) | Stok ✘ (68,8% ≤ 0) / ✔ | Tinggi | Rendah | **TAMBAHAN**. Stok di dataset tidak andal |
| 14 | Anomali transaksi per kasir: nilai 0, PENDING menggantung, di luar jam buka, item tanpa scan (`scanned_barcode` NULL) | Sebagian ✔ (10,7% nilai 0, 5.200 PENDING) / ✔ | Tinggi (sinyal kecurangan) | Rendah | **TAMBAHAN** (fase 2 pengawasan) |
| 15 | Komposisi metode bayar | ✘ (legacy tak mencatat) / ✔ | Sedang (rekonsiliasi kas) | Rendah | **TAMBAHAN**, khusus data produksi |
| 16 | Prediksi omzet / jumlah transaksi tingkat toko | ✔ (MA7 WAPE 6,3–11,8%) / ✘ (`sales_predictions` hanya qty per produk) | Sedang (jadwal kasir) | Rendah | **TAMBAHAN**, butuh usulan skema |
| 17 | Laba, margin, HPP, profit per produk | Kolom ada (`base_price`, `profit`) | — | — | **DITOLAK**: di luar cakupan |
| 18 | Analisis diskon, pajak, harga bertingkat | Diskon trx 18,8%, pajak 0, tier tidak ada | — | — | **DITOLAK**: di luar cakupan |
| 19 | Perbandingan year-over-year / musiman tahunan | ✘ (< 1 tahun) | — | — | **DITOLAK**: data tidak cukup |
| 20 | Grafik hari dalam seminggu / awal-akhir bulan terpisah | ✔, tetapi pola rata | Rendah | — | **DITOLAK**: redundan dengan heatmap (#9) dan tidak ada sinyal |
| 21 | Analisis keranjang (produk sering dibeli bersama) | ✔ | Rendah. 78,6% transaksi ≤ 2 item | **Tinggi** (self-join item) | **DITOLAK**: beban vs manfaat |
| 22 | Profil/RFM pelanggan individual | ✔, tetapi nama sintetis | Sedang | Tinggi (22 rb pelanggan) | **DITOLAK**: privasi dan data sintetis tidak bisa memvalidasinya |
| 23 | Analisis supplier/pembelian | Terisi 5,6% | Rendah | — | **DITOLAK**: data tidak cukup. Bukan dasbor penjualan |
| 24 | Piutang/DEBT pelanggan | 952 baris DEBT, tanpa tabel pelunasan | — | — | **DITOLAK**: skema tak punya pelunasan piutang |

### 2.2 Aturan umum semua metrik WAJIB

**Zona waktu.** Semua tanggal adalah tanggal **WITA** (`Asia/Makassar`, UTC+8, tanpa DST). Filter periode harus *sargable* (memakai indeks `created_at`):

```sql
-- p_start, p_end: DATE (inklusif) dalam WITA
t.created_at >= (p_start::timestamp       AT TIME ZONE 'Asia/Makassar')
AND t.created_at <  ((p_end + 1)::timestamp AT TIME ZONE 'Asia/Makassar')
-- pengelompokan per hari/jam:
(t.created_at AT TIME ZONE 'Asia/Makassar')::date
EXTRACT(HOUR   FROM t.created_at AT TIME ZONE 'Asia/Makassar')
EXTRACT(ISODOW FROM t.created_at AT TIME ZONE 'Asia/Makassar')  -- 1=Senin
-- "hari ini" WITA:
(now() AT TIME ZONE 'Asia/Makassar')::date
```

**Penjualan valid (himpunan dasar `sale`).** `transaction_type = 'SALE' AND status = 'COMPLETED'`. Status COMPLETED otomatis mengecualikan `VOID`, `PENDING`, dan `CANCELLED`. Untuk kejelasan, tambahkan juga `status <> 'VOID'`.

**Baris retur (`returned`).** Baris `transaction_items` yang punya `inventory_movements` dengan `movement_type = 'RETURN_IN'`, `reference_id = transaction_id`, dan `product_id` yang sama. Aturan ini konsisten dengan `data/CLAUDE.md`:
- Baris retur **dibuang** dari agregat produk dan item.
- Nilai subtotalnya **dikurangkan** dari omzet.
- Retur diatribusikan ke **tanggal transaksi asal** (lihat pertanyaan terbuka Q2).

```sql
WITH sale AS (
  SELECT t.id, t.created_at, t.total_amount, t.customer_id, t.operator_id
  FROM transactions t
  WHERE t.transaction_type = 'SALE' AND t.status = 'COMPLETED' AND t.status <> 'VOID'
    AND t.created_at >= (p_start::timestamp AT TIME ZONE 'Asia/Makassar')
    AND t.created_at <  ((p_end + 1)::timestamp AT TIME ZONE 'Asia/Makassar')
),
item AS (   -- item penjualan valid, tanpa baris RETURN_IN
  SELECT ti.*, s.created_at AS sold_at
  FROM transaction_items ti
  JOIN sale s ON s.id = ti.transaction_id
  WHERE NOT EXISTS (
    SELECT 1 FROM inventory_movements im
    WHERE im.movement_type = 'RETURN_IN'
      AND im.reference_id = ti.transaction_id
      AND im.product_id   = ti.product_id)
),
returned_value AS (
  SELECT COALESCE(SUM(ti.subtotal), 0) AS v
  FROM transaction_items ti
  JOIN sale s ON s.id = ti.transaction_id
  WHERE EXISTS (
    SELECT 1 FROM inventory_movements im
    WHERE im.movement_type = 'RETURN_IN'
      AND im.reference_id = ti.transaction_id
      AND im.product_id   = ti.product_id)
)
```

**Uang.** Semua hasil bertipe `NUMERIC(15,2)`. Pembulatan hanya di tampilan.

**Periode pembanding.** Panjang periode `L = p_end − p_start + 1`. Periode sebelumnya adalah `[p_start − L, p_start − 1]`. Persentase perubahan dihitung `(kini − lalu) / lalu`. Jika `lalu = 0`, tampilkan "—", jangan ∞.

**Hari berjalan.** Untuk "hari ini", bandingkan dengan **kemarin sampai jam yang sama**, bukan kemarin satu hari penuh.

**Outlier.** Di produksi belum ada mekanisme flag (lihat 5.4). KPI menampilkan nilai apa adanya. Bila satu transaksi > 30% omzet periode, tampilkan lencana "didominasi 1 transaksi besar" (keputusan Q3).

### 2.3 Definisi metrik WAJIB

| ID | Metrik | Rumus | Sumber | Filter / catatan |
|---|---|---|---|---|
| M1 | **Omzet** | `SUM(sale.total_amount) − returned_value.v` | `transactions.total_amount`, `transaction_items.subtotal` (retur) | Set `sale`. `total_amount` sudah setelah diskon transaksi. Ini uang yang benar-benar ditagih. Pajak 0 |
| M2 | **Jumlah transaksi** | `COUNT(*) FROM sale` | `transactions.id` | Set `sale`. Transaksi yang semua itemnya diretur tetap dihitung (Q2) |
| M3 | **Rata-rata nilai transaksi** | `M1 / NULLIF(M2, 0)` | turunan | Ditampilkan berdampingan dengan **median** `percentile_cont(0.5) WITHIN GROUP (ORDER BY total_amount)` atas `sale`. Bukti: rata-rata Rp 3,86 jt vs median Rp 251 rb |
| M4 | **Item terjual** | `SUM(item.quantity)` | `transaction_items.quantity` | Set `item` (tanpa retur). Satuan = unit jual (`pcs`). Label: "unit terjual" |
| M5 | **Tren harian** | M1 dan M2 per `(created_at AT TIME ZONE 'Asia/Makassar')::date`, kalender lengkap (`generate_series`, hari kosong = 0) | agregat harian | Garis periode kini + garis periode sebelumnya, disejajarkan per offset hari ke-1…L. Default L = 7 dan 28 |
| M6a | **Produk terlaris (qty)** | `SUM(item.quantity)` GROUP BY `product_id`, urut menurun, 10 teratas | `transaction_items`, `products.name` | Set `item`. Tie-break `products.name`. Tampilkan juga omzet item produk itu |
| M6b | **Produk terlaris (omzet item)** | `SUM(item.subtotal)` GROUP BY `product_id`, 10 teratas | `transaction_items.subtotal` | Label "omzet item (sebelum diskon transaksi)". Jumlahnya ≠ M1 (di dataset hanya 93,7% dari M1) |
| M7 | **Produk tidak terjual N hari** | Produk aktif dengan `COALESCE(MAX(sold_at), products.created_at) < (hari_ini_WITA − N)` | `products`, `transaction_items`, `transactions` | Hanya `products.is_active = TRUE`. Penjualan dari himpunan dasar SALE/COMPLETED tanpa batas periode. N default 30 (opsi 14/30/60). Kolom tampil: nama, hari sejak terakhir terjual, `current_stock`. Urut stok menurun |
| M8 | **Aktivitas per kasir** | Per `operator_id` dalam periode: `n_trx` (COMPLETED), `omzet` (M1 per kasir), `n_void`, `nilai_void` (SUM `total_amount` status VOID), `void_rate = n_void / (n_trx + n_void)`, `n_pending` | `transactions`, `users`, `user_roles` | `transaction_type='SALE'`, filter periode pada `created_at`. **VOID dikecualikan dari statistik penjualan, tetapi dihitung di sini sebagai objek pengawasan.** Siapa yang melakukan VOID diambil dari `audit_logs` (lihat 5.3) |
| M8b | **Selisih kas shift** | Per `cashier_id`: `COUNT(*)` shift CLOSED, `SUM(cash_difference)`, `COUNT(*) FILTER (WHERE cash_difference <> 0)`, `MAX(ABS(cash_difference))` | `cash_shifts` | `status='CLOSED'`, `end_time` dalam periode (WITA) |
| M9 | **Heatmap hari × jam** | `COUNT(*)` set `sale` per (`ISODOW`, `HOUR`) WITA ÷ jumlah minggu | `transactions.created_at` | Jendela 28 hari terakhir yang sudah lengkap (tanpa hari ini). Sel = rata-rata trx per jam. Hanya jam buka toko (Q6) |
| M10 | **Prediksi 7 hari** | Baca `sales_predictions` run terbaru (`model_tag`, `created_at` maks ≤ 2 hari). Bila tidak ada, pakai fallback MA7 (3.4) | `sales_predictions`, RPC MA7 | Tampilkan titik dan rentang (bawah–atas) per produk, kelompok laris/sedang. Produk jarang diberi label "akurasi rendah" |

**Hak akses.** Semua RPC dasbor memeriksa `analytics:dashboard_read`. M10 juga memeriksa `analytics:ai_prediction_read`. Hanya `owner` yang punya izin ini. Kasir yang membuka `/dashboard` mendapat 403.

---

## 3. Spesifikasi model prediksi (untuk AI engineer)

Semua angka di bagian ini berasal dari `baseline_check.py`:
- **Validasi rolling-origin:** origin setiap 7 hari, histori minimum 63 hari, 39 origin untuk h=7 dan 38 origin untuk h=14.
- **Rentang:** 29-10-2025 s/d 05-10-2026. Hari pertama dan terakhir dibuang.
- **Varian "bersih":** tanpa transaksi `TOTAL_OUTLIER`.

### 3.1 Hasil baseline yang menjadi dasar keputusan

**Tingkat toko dan kategori** (WAPE harian, h=7):

| Seri | MA7 | naive | MA28 | SES 0,2 | MA7 h=14 | MA7 total 7 hari |
|---|---|---|---|---|---|---|
| Jumlah transaksi toko | **6,3%** | 5,8% | 13,3% | 6,9% | 8,4% | 5,4% |
| Omzet toko (semua) | 45,5% | 58,8% | 45,6% | 44,6% | 45,8% | 23,4% |
| Omzet toko (bersih) | **11,8%** | 13,8% | 16,8% | 12,2% | 13,4% | 6,6% |
| Qty toko (bersih) | 15,4% | 17,8% | 19,4% | 15,5% | 16,5% | 7,8% |
| Qty kategori Jasa (bersih) | 46,4% | 61,5% | 48,2% | 48,3% | 48,6% | 29,0% |

**Tingkat produk** (qty bersih, 1.275 produk):

| Metode | WAPE per produk-hari (h=7) | WAPE total 7 hari | WAPE total 14 hari | Bias total 7 hari |
|---|---|---|---|---|
| naive | 144,4% | 130,4% | 128,4% | +0,7% |
| **MA7 (baseline)** | 129,4% | **93,1%** | 85,2% | +1,0% |
| MA28 | 126,3% | 81,3% | 69,9% | +2,1% |
| seasonal naive (lag 7) | 143,0% | 93,1% (identik dengan MA7 untuk total 7 hari) | 85,2% | +1,0% |
| SES α=0,2 | 128,1% | 88,7% | 79,5% | +1,3% |
| TSB α=β=0,1 (intermiten, kausal) | 126,2% | **80,0%** | 68,3% | +2,3% |

**Per kelompok dan kategori** (WAPE total 7 hari, untuk cek bias):

| Strata | Produk | Porsi qty | MA7 | MA28 | TSB | Bias MA7 | Bias TSB |
|---|---|---|---|---|---|---|---|
| laris | 76 | 43,7% | 47,9% | 42,1% | 41,3% | +1,0% | +1,8% |
| sedang | 1.095 | 54,0% | 126,8% | 110,2% | 108,1% | +1,0% | +2,3% |
| jarang | 104 | 2,3% | 161,0% | 146,6% | 156,3% | +1,1% | **+14,4%** |
| Barang | 1.220 | 96,1% | 92,4% | 80,8% | 79,1% | +1,0% | +2,0% |
| Jasa | 55 | 3,9% | 108,3% | 92,4% | 101,0% | −0,3% | +11,3% |

Kesimpulan dari tabel-tabel di atas:
- **Prediksi harian per produk tidak realistis.** WAPE ≥ 126% untuk semua metode. Dari semua pasangan (produk, minggu), 29,2% punya total aktual 0.
- **Total 7 hari per produk** realistis untuk produk laris (WAPE 41–48%) dan masih kasar untuk produk sedang.
- **Outlier harus dibuang dari data latih.** Dengan outlier, WAPE produk MA7 naik dari 93,1% menjadi 126,4%.
- **Metode intermiten sederhana (TSB)** sudah 14,1% lebih baik daripada MA7, tetapi belum mencapai ambang K1 (15%). TSB *over-forecast* produk jarang (bias +14,4%) dan Jasa (+11,3%). Inilah bias yang harus dipantau.
- *Koreksi 24-11-2026:* versi awal dokumen ini mencantumkan TSB 77,5% dan bias jarang −17,6%. Angka itu berasal dari inisialisasi TSB yang memakai rata-rata seluruh deret (bocor data masa depan). Angka di atas sudah memakai TSB kausal.

### 3.2 Target, agregasi, horizon, histori

| Keputusan | Rekomendasi | Alasan (angka) |
|---|---|---|
| **Target** | **Unit (qty)**, bukan omzet | Cocok dengan `sales_predictions.predicted_quantity` dan keputusan restok. Omzet bergantung pada harga dan outlier (WAPE omzet toko semua 45,5% vs bersih 11,8%) |
| **Agregasi utama** | **Per produk, total 7 hari ke depan** | Harian per produk WAPE ≥ 126%. Total 7 hari 80–93%. Median produk punya 84,5% hari nol |
| Cakupan produk | Prediksi semua produk aktif yang memenuhi histori minimum. Dasbor menonjolkan laris + sedang (97,7% qty). Produk jarang (104 produk, 2,3% qty) diberi label "akurasi rendah" | WAPE jarang ≥ 146% untuk semua metode |
| Agregasi per kategori | **Tidak** sebagai target. Hanya 2 kategori, dan Jasa sangat berisik (WAPE 46%) | Evaluasi ulang setelah kategori dikurasi |
| Tingkat toko | Opsional (TAMBAHAN #16): jumlah transaksi harian untuk jadwal kasir | MA7 sudah 6,3%. Butuh perubahan skema |
| **Horizon** | **7 hari (wajib)**. **14 hari opsional**, hanya sebagai *total* 14 hari per produk, bukan harian | Data cukup (38 origin), dan WAPE total 14 hari tidak lebih buruk (MA7 85,2%, TSB 68,3%). Tetapi akurasi harian menurun (trx toko 6,3% → 8,4%) dan pola mingguan tidak terbukti, jadi rincian harian 14 hari tidak bernilai |
| **Histori minimum** | Model dilatih dengan ≥ 63 hari data toko. Produk butuh ≥ 28 hari sejak terjual pertama dan ≥ 4 hari terjual. Bila kurang, pakai fallback MA7 dengan `method = "ma7_fallback"` | Backtest hanya menguji histori ≥ 63 hari. Histori lebih pendek **belum teruji**. 28 hari adalah jendela MA28/TSB. Ambang 4 hari terjual adalah penilaian, bukan hasil uji |
| Hari yang dibuang | 28-10-2025 dan 06-10-2026 | Timestamp sintetis dijepit (3.936 dan 2.980 trx) |
| Outlier | Buang transaksi `TOTAL_OUTLIER` dari data latih dan evaluasi | 0,7% transaksi = 45,1% qty |

### 3.3 Baseline wajib: MA7

- **Definisi.** `F_7hari(p) = Σ qty(p, d)` untuk 7 hari WITA lengkap terakhir (tanpa hari ini). Untuk total 7 hari, ini setara dengan "total 7 hari terakhir". Nilai per hari = `F_7hari / 7`.
- **Fallback frontend.** Bila endpoint gagal, timeout, atau prediksi lebih tua dari 2 hari, dasbor memanggil RPC database `forecast_ma7(p_as_of date)`. **Jangan menghitungnya di browser.** RPC mengembalikan format yang sama dengan respons endpoint (3.7), dengan `model_tag = "ma7-fallback"`.
- **Interval empiris MA7** (dikalibrasi di paruh 1, diuji di paruh 2): `batas = max(0, F + q·√(F+1))`

  | Kelompok | q10 | q90 | Cakupan paruh 2 (target 80%) |
  |---|---|---|---|
  | laris | −8,39 | 15,78 | 83,8% |
  | sedang | −5,30 | 20,24 | 83,5% |
  | jarang | −4,36 | 17,00 | 83,5% |

  Nilai q di atas **dikalibrasi pada data sintetis**. Hitung ulang dari data produksi dengan cara yang sama.

### 3.4 Kandidat model (ringan untuk HF Spaces CPU gratis)

Tenggat 27-11-2026 tinggal **3 hari** dari tanggal dokumen ini. Karena itu urutannya:

1. **Kandidat 1 (utama, pasti selesai): TSB / Croston-SBA per produk.**
   - Hanya butuh numpy. Tidak ada artefak model besar, dan inferensi 1.275 produk selesai dalam milidetik.
   - Tanpa tuning sudah 14,1% lebih baik daripada MA7 (WAPE 80,0% vs 93,1%). Ambang K1 (≤ 79,1%) tinggal tipis, sehingga tuning α/β dan penanganan produk jarang diperlukan.
   - Tugas AI engineer: tuning α dan β (grid kecil, divalidasi di origin awal saja), serta koreksi bias untuk kelompok jarang (misalnya SBA atau α per kelompok).
2. **Kandidat 2 (bila waktu cukup): model global gradient boosting** (LightGBM atau `HistGradientBoostingRegressor` dengan loss Poisson).
   - Satu model untuk semua produk, target total 7 hari per produk.
   - Dilatih offline, Space hanya melakukan inferensi. Ukuran model < 5 MB.

**Fitur, dengan bukti dari `build_model_datasets.py`.** Angka adalah ΔWAPE valid bila sekelompok fitur dibuang lalu model eksploratori dilatih ulang. Positif berarti kelompok itu membantu. Detailnya ada di `features.md` setiap model.

| Model | Membantu | Tidak membantu / merugikan |
|---|---|---|
| A (unit per produk) | **frekuensi** (hari terjual 7/28/56 hari, hari sejak terakhir terjual, jumlah transaksi 28 hari) +11,6 · volume jangka panjang (`qty_28d`, `qty_56d`, maks mingguan) +5,2 · TSB +1,5 · tren +0,7 | konteks toko (trx/unit toko 7 hari) **−7,0**, kemungkinan proksi rezim tren · variabilitas −2,5 · volume 7/14 hari −0,3 |
| B (trx harian toko) | horizon `h` +0,6 · level 7 hari +0,4 · variabilitas, tren, lag minggu lalu, volume unit +0,2 masing-masing | **kalender** (hari, akhir pekan, tanggal) **−1,2**, konsisten dengan tidak adanya pola mingguan |

**Fitur yang tidak didukung (jangan dipakai):**
- hari dalam seminggu dan tanggal dalam bulan (indeks 0,97–1,03; di Model B justru merugikan);
- musiman tahunan atau libur (< 1 tahun data, tidak teruji);
- bulan kalender (dengan < 1 tahun data, ia hanya menjadi proksi tren sintetis);
- diskon dan apa pun turunan HPP (`base_price`, `profit`). Harga jual boleh dipakai karena bukan HPP, tetapi kontribusinya kecil (+1,0 poin);
- atribut pelanggan.

**Hindari ekstrapolasi tren** (Holt tanpa *damping*). Tren U terbalik di data ini kemungkinan artefak generator.

### 3.5 Validasi dan metrik

- **Skema:** rolling origin (*expanding window*) seperti `baseline_check.py`. Origin setiap 7 hari, histori minimum 63 hari, target total 7 hari. **Dilarang split acak.**
- **Tuning hiperparameter** hanya memakai origin sebelum 18-04-2026 (paruh 1). Laporan final memakai semua origin, ditambah paruh 2 secara terpisah. Paruh 2 lebih sulit (MA7 96,5% vs 89,6%) karena tren turun.
- **Metrik utama:** WAPE total 7 hari per produk = `Σ|F−A| / Σ|A|` atas semua (produk, origin).
- **Metrik pendamping:** MAE (unit), bias% = `Σ(F−A) / ΣA`, dan cakupan interval 80%.

### 3.6 Cek bias dan kriteria lulus

"Tidak bias" di sini berarti **tidak ada kesalahan sistematis per strata produk**. Model tidak memakai data orang (pelanggan/kasir), jadi bias demografis tidak relevan.

Model **lulus** bila semua syarat terpenuhi pada protokol 3.5 (data bersih):

| # | Kriteria | Ambang | Rujukan saat ini |
|---|---|---|---|
| K1 | WAPE total 7 hari keseluruhan | ≤ 0,85 × WAPE MA7 (**lebih baik ≥ 15%**), yaitu ≤ 79,1% | TSB tanpa tuning 80,0% (gagal tipis), MA28 81,3% (gagal) |
| K2 | WAPE per kelompok (laris/sedang/jarang) dan per kategori (Barang/Jasa) | Tidak lebih buruk dari MA7 di strata mana pun | TSB lulus (jarang 156,3% vs 161,0%; Jasa 101,0% vs 108,3%) |
| K3 | \|bias\| keseluruhan | ≤ 5% | TSB +2,3% |
| K4 | \|bias\| per kelompok | laris dan sedang ≤ 10%, jarang ≤ 20% | TSB jarang +14,4% (lulus) |
| K5 | Cakupan interval 80% (bawah–atas) | 75–90% di paruh 2 | MA7 empiris 83,5–83,8% |
| K6 | Paruh 2 | WAPE tidak lebih buruk dari MA7 di paruh 2 | TSB 84,5% vs MA7 96,5% |
| K7 | Inferensi | ≤ 10 detik untuk 1.275 produk di CPU gratis, setelah *warm* | — |

Jika kandidat 2 tidak lulus atau tidak selesai, **kandidat 1 yang lulus menjadi model final**. Jika tidak ada yang lulus, dasbor memakai MA7 dan tujuan model ditandai belum tercapai.

**Peringatan bias pada split tetap (3.8).** Periode valid (14-07 s/d 24-08-2026) dan test (25-08 s/d 05-10-2026) jatuh di fase tren turun tajam. Di valid, **semua** metode over-forecast:

| Metode | WAPE | Bias |
|---|---|---|
| MA7 | 108,8% | +12,1% |
| MA28 | 104,9% | +29,2% |
| TSB | 100,2% | +26,1% |
| Model eksploratori | 100,7% | +32,1% |

Untuk produk sedang, model eksploratori bias +31,9% sedangkan MA7 +8,9%. Artinya:
- **K3 dan K4 dinilai pada rolling-origin seluruh periode** (protokol 3.5). Bias per split dilaporkan terpisah sebagai risiko.
- Metode yang lebih halus (MA28/TSB) bereaksi lebih lambat terhadap penurunan. Penanganan pergeseran tren adalah tugas utama AI engineer, misalnya dengan target rasio terhadap level terkini (seperti model eksploratori) atau pembobotan data terbaru.

### 3.7 Kontrak endpoint JSON

Endpoint bersifat stateless dan tidak menyimpan kredensial database. Alurnya:
1. Edge Function terjadwal (pg_cron, harian 05:00 WITA) membaca histori dari RPC/view.
2. Edge Function memanggil Space.
3. Edge Function menulis hasil ke `sales_predictions`.

Tablet tidak pernah memanggil Space langsung.

**`POST /v1/forecast`** (batch ≤ 500 produk per request; 1.275 produk = 3 request)

```json
{
  "request_id": "0193b0c4-7e1f-7a3c-9a51-2f6f1d2b8e10",
  "as_of_date": "2026-10-05",
  "timezone": "Asia/Makassar",
  "horizon_days": 7,
  "target": "quantity",
  "series": [
    {
      "product_id": "f778454b-1f37-538f-a873-1329db3f8db6",
      "category": "Barang",
      "demand_group": "laris",
      "first_sale_date": "2025-10-29",
      "history": [3, 0, 5, 2, 0, 0, 4]
    }
  ]
}
```

- `history` berisi qty harian bersih yang lengkap kalender (hari kosong = 0). Urutannya kronologis dan berakhir di `as_of_date`. Panjang 1–90 nilai (disarankan 90).
- Qty dikirim sebagai angka karena bukan uang. Maksimum 2 desimal.

**Respons 200**

```json
{
  "request_id": "0193b0c4-7e1f-7a3c-9a51-2f6f1d2b8e10",
  "model_tag": "tsb-v1-20261127",
  "as_of_date": "2026-10-05",
  "horizon_days": 7,
  "interval_level": 0.8,
  "generated_at": "2026-10-06T05:00:12+08:00",
  "predictions": [
    {
      "product_id": "f778454b-1f37-538f-a873-1329db3f8db6",
      "method": "model",
      "total": { "point": 18.4, "lower": 6.0, "upper": 41.2 },
      "daily": [
        { "date": "2026-10-06", "point": 2.63, "lower": 0.86, "upper": 5.89 }
      ],
      "warnings": []
    }
  ],
  "errors": []
}
```

**Aturan validasi** (Edge Function menolak respons yang melanggar dan memakai fallback MA7):
- `0 ≤ lower ≤ point ≤ upper`, semua nilai terbatas (bukan NaN atau ∞), dan dibulatkan 2 desimal (`NUMERIC(12,2)`).
- **Batas atas sanitasi:** `upper ≤ 3 × max(total 7 hari dalam history)`, atau ≤ 3 × total histori bila histori < 7 hari. Nilai di atasnya dipotong dan `warnings` diberi `"CLIPPED"`.
- `daily` berisi tepat `horizon_days` elemen dengan tanggal berurutan setelah `as_of_date`. `Σ daily.point ≈ total.point` (toleransi 0,05).
- `method` ∈ {`model`, `ma7_fallback`}. `ma7_fallback` dipakai untuk produk dengan histori < 28 hari atau < 4 hari terjual, disertai `"INSUFFICIENT_HISTORY"` di `warnings`. `warnings` adalah array karena satu produk bisa terkena keduanya.
- Produk dengan input tidak valid tidak menggagalkan seluruh request. Produk itu masuk `errors: [{"product_id": "...", "code": "INVALID_HISTORY"}]`.

**Kesalahan dan cold start:**
- 422 untuk skema request salah. 503 saat model belum termuat.
- Edge Function memakai timeout 90 detik untuk mengakomodasi cold start, dengan 1 kali retry setelah 30 detik. Bila tetap gagal, Edge Function menulis hasil MA7 dari database dengan `model_tag = "ma7-fallback"`.
- Sediakan `GET /health` yang mengembalikan `{"status": "ok", "model_tag": "..."}` untuk *warm-up*.

**Penyimpanan ke `sales_predictions` dengan skema saat ini:** 7 baris per produk (`prediction_date` = tiap hari horizon, `predicted_quantity` = `daily.point`, `model_tag`). `confidence_score` diisi NULL karena tidak punya arti baku. Kolom batas bawah/atas belum ada, jadi lihat usulan skema di 5.4.

### 3.8 Dataset yang diserahkan ke AI engineer (sudah dibuat)

Dibuat oleh `data/scripts/build_model_datasets.py` (deterministik, ±80 detik, diuji di `data/tests/test_build_model_datasets.py`).
- Lokasi: `data/processed/model_datasets/`. Folder ini tidak di-commit karena berisi data bisnis.
- Siap kirim sebagai **`sentra-kas_model_datasets.zip`** (±3 MB).

**Split tetap berbasis tanggal label.** Fitur hanya memakai data ≤ `as_of_date`; ini diuji: menambah data di periode test tidak mengubah satu byte pun di train/valid.

| Split | Tanggal label | Model A (baris) | Model B (baris) |
|---|---|---|---|
| train | 29-10-2025 s/d 13-07-2026 | 35.676 (28 origin mingguan × produk) | 1.393 |
| valid | 14-07 s/d 24-08-2026 (6 minggu) | 7.650 | 294 |
| test | 25-08 s/d 05-10-2026 (6 minggu) | 7.650 | 294 |

| Model | Granularitas | Label | Baseline | Fitur |
|---|---|---|---|---|
| `model_a_produk_7hari` | 1 baris = (produk, `as_of_date` mingguan). Hanya produk yang sudah pernah terjual | `y_qty_next7` (utama), `y_qty_next14` (opsional, kosong bila melewati batas split) | `qty_7d` | 20 fitur. Kolom strata `category`, `demand_group` (dari train saja), `fallback_ma7` |
| `model_b_trx_harian` | 1 baris = (`as_of_date` harian, horizon `h` 1–7) | `y_trx` | `trx_mean_7d` | 14 fitur, termasuk kalender sebagai bukti negatif |

Isi folder setiap model:
- `train.csv`, `valid.csv`, `test.csv` (qty dan uang ditulis sebagai teks dua desimal);
- `features.md` (definisi + peringkat importance);
- `feature_importance.csv` dan `feature_group_importance.csv`;
- `split.json` (tanggal, jumlah baris, metrik eksploratori).

Kolom `profit` dan `base_price` (turunan HPP) **tidak** disertakan.

**Cara importance dihitung (eksploratori, bukan model final):**
- Model: `HistGradientBoostingRegressor` (Poisson, parameter tetap) yang memprediksi rasio label terhadap level terkini.
- Peringkat utama: ΔWAPE valid bila fitur atau kelompok fitur dibuang lalu model dilatih ulang. *Permutation importance* dan Spearman dicantumkan sebagai pendamping.
- Data **test tidak disentuh**.

Hasil model eksploratori di valid:
- Model A: WAPE 100,7% vs MA7 108,8%.
- Model B: WAPE 7,1% vs MA7 10,6%, dan unggul di semua horizon (h=7: 7,9% vs 14,7%).

File lama `training/daily_product_sales.csv` (hanya hari ada penjualan, memuat `profit`) tetap ada untuk kompatibilitas. Untuk pemodelan, gunakan `model_datasets/`.

**Paket serah-terima lengkap:** `data/processed/handoff/sentra-kas_paket_model_v1.zip`, dibuat oleh `data/scripts/build_handoff_package.py`. Isinya:
- brief Model A/B lengkap dengan input/output dan kontrak API (JSON Schema);
- deret harian untuk model deret waktu;
- `backtest_spec.json` (39 origin);
- `evaluate.py`, alat ukur resmi K1–K7/B1–B4, beserta contoh baseline MA7;
- saran untuk AI engineer.

Dokumen sumbernya ada di `data/handoff/`.

---

## 4. Spesifikasi analisis AI otomatis (Google AI Studio)

### 4.1 Alur dan jadwal

1. pg_cron harian pukul **06:00 WITA** memanggil Edge Function `generate-insight`.
2. Edge Function memanggil RPC `ai_metrics_snapshot(p_end := kemarin_WITA)`, yang mengembalikan JSON ringkasan berukuran ≤ 4 KB.
3. Edge Function memeriksa ambang (4.3). Bila lulus dan `snapshot_hash` berbeda dari kemarin, Google AI Studio dipanggil **satu kali**.
4. Hasil di-*upsert* ke `ai_dashboard_insights`:
   - `period_start` dan `period_end` = 7 hari yang dianalisis;
   - `metrics_snapshot` = JSON input;
   - `ai_summary_text` = JSON output (4.4) sebagai teks;
   - `model_version` = `"<nama-model>|prompt-v1"` atau `"template-v1"`;
   - `expires_at` = besok 06:00 WITA.
5. Dasbor hanya membaca baris dengan `expires_at > now()`. Tablet tidak pernah memanggil AI.

### 4.2 Ringkasan angka yang dikirim (bukan data mentah)

Semua angka dihitung di database dengan definisi di bagian 2.

**Yang dikirim:**
- **Periode:** 7 hari terakhir (P0) vs 7 hari sebelumnya (P−1), ditambah konteks 28 hari.

```json
{
  "schema_version": "snapshot-v1",
  "periode": { "mulai": "2026-09-29", "akhir": "2026-10-05", "pembanding_mulai": "2026-09-22", "pembanding_akhir": "2026-09-28", "zona_waktu": "WITA" },
  "kpi": {
    "omzet":           { "p0": 2310000000.00, "p1": 2450000000.00, "ubah_pct": -5.7 },
    "jumlah_transaksi":{ "p0": 812, "p1": 845, "ubah_pct": -3.9 },
    "rata_rata_transaksi": { "p0": 2844827.59, "p1": 2899408.28, "ubah_pct": -1.9 },
    "median_transaksi":    { "p0": 245000.00, "p1": 251000.00 },
    "unit_terjual":    { "p0": 30120, "p1": 31877, "ubah_pct": -5.5 },
    "porsi_omzet_transaksi_terbesar_pct": 4.1
  },
  "tren_harian_omzet_p0": [310000000.00, 0, 0, 0, 0, 0, 0],
  "produk_teratas_qty":   [ { "nama": "MEO POUCH ALL VARIANT KITTEN 80GR", "qty_p0": 410, "qty_p1": 380, "ubah_pct": 7.9 } ],
  "produk_teratas_omzet": [ { "nama": "RC KITTEN 2KG", "omzet_p0": 95000000.00, "ubah_pct": -2.0 } ],
  "produk_naik_terbesar": [], "produk_turun_terbesar": [],
  "produk_tidak_terjual": { "n_30_hari": 91, "contoh_stok_terbanyak": [ { "nama": "...", "hari": 41, "stok": 12 } ] },
  "kategori": [ { "nama": "Barang", "porsi_omzet_item_pct": 95.8 } ],
  "member": { "porsi_transaksi_pct": 64.1, "porsi_omzet_pct": 61.1 },
  "jam_tersibuk": [ { "hari": "Sabtu", "jam": "10:00", "rata_trx": 14.2 } ],
  "kasir": [ { "alias": "Kasir 1", "n_trx": 420, "void": 2, "void_rate_pct": 0.5, "selisih_kas_total": -15000.00, "shift_selisih": 1 } ],
  "prediksi_7_hari": { "sumber": "tsb-v1-20261127", "produk_risiko_habis": [ { "nama": "...", "prediksi": 40, "bawah": 22, "atas": 61, "stok": 15 } ] },
  "kualitas_data": { "hari_aktif_p0": 7, "hari_aktif_p1": 7, "prediksi_fallback": false }
}
```

Isi array di atas hanya contoh bentuk. Daftar produk dibatasi 5 per daftar, kasir semua.

**Yang tidak dikirim:**
- nama pelanggan, nama atau username kasir (hanya alias stabil `Kasir n` yang dipetakan di database), telepon;
- baris transaksi;
- `base_price` dan `profit`.

### 4.3 Kapan analisis AI tidak dipanggil

Ambang berikut adalah **penilaian awal**, bukan hasil data. Data sintetis tidak pernah di bawah ambang (minimum 64 trx/hari), jadi ambang harus ditinjau setelah 8 minggu produksi.

| Kondisi | Tindakan |
|---|---|
| < 14 hari kalender sejak transaksi SALE/COMPLETED pertama | Template "data belum cukup" |
| P0 atau P−1 punya < 5 hari aktif **atau** < 50 transaksi | Template "data belum cukup" (perbandingan tidak stabil) |
| `snapshot_hash` sama dengan kemarin (tidak ada transaksi baru) | Pakai ulang hasil kemarin, perpanjang `expires_at` |
| Sudah ada baris AI yang belum kedaluwarsa untuk periode yang sama | Jangan panggil (maksimal 1×/hari) |
| API mengembalikan 429/kuota habis, timeout 30 detik, atau output gagal validasi | Template fallback. **Tidak ada retry hari itu**, kecuali 1 retry untuk error 5xx |

### 4.4 Format output yang diminta

Minta respons JSON terstruktur (*response schema*), berbahasa Indonesia:

```json
{
  "ringkasan": [
    { "teks": "≤ 200 karakter", "rujukan": ["kpi.omzet"] },
    { "teks": "...", "rujukan": ["produk_teratas_qty"] },
    { "teks": "...", "rujukan": ["jam_tersibuk"] }
  ],
  "rekomendasi": [
    { "teks": "≤ 200 karakter, dimulai kata kerja", "kategori": "stok|produk|jadwal_kasir|pengawasan", "rujukan": ["prediksi_7_hari"] },
    { "teks": "...", "kategori": "...", "rujukan": ["..."] },
    { "teks": "...", "kategori": "...", "rujukan": ["..."] }
  ]
}
```

**Aturan prompt dan validasi:**
- Output harus berisi tepat 3 ringkasan dan 3 rekomendasi. Setiap `rujukan` harus merupakan kunci yang ada di snapshot.
- Setiap angka di `teks` harus ada di snapshot (toleransi pembulatan). Edge Function memeriksanya dengan regex angka. Bila gagal, output ditolak dan template dipakai.
- Larangan:
  - menyebut laba, margin, HPP, pajak, atau diskon;
  - menebak penyebab di luar data (cuaca, pesaing);
  - menuduh kasir. Untuk kasir, gunakan frasa "perlu dicek", bukan "curang".
- Bila `kualitas_data.prediksi_fallback = true`, sebut bahwa prediksi memakai rata-rata 7 hari.

### 4.5 Template fallback (deterministik, dari snapshot yang sama)

`model_version = "template-v1"`. Aturan pengisian:

**Ringkasan:**
1. "Omzet 7 hari terakhir {omzet.p0} ({naik/turun} {|ubah_pct|}% dibanding 7 hari sebelumnya) dari {jumlah_transaksi.p0} transaksi."
2. "Produk terlaris menurut jumlah unit: {top1}, {top2}, {top3}."
3. "Jam tersibuk: {hari} sekitar pukul {jam} (rata-rata {rata_trx} transaksi)."

**Rekomendasi** (diambil maksimal 3, sesuai urutan prioritas):
1. Bila ada `produk_risiko_habis`: "Pertimbangkan restok {nama}: perkiraan kebutuhan 7 hari {bawah}–{atas} unit, stok {stok}."
2. Bila ada kasir dengan `void > 0` atau `shift_selisih > 0`: "Periksa {void} transaksi VOID / selisih kas {selisih} pada {alias}."
3. Bila `produk_tidak_terjual.n_30_hari > 0`: "Tinjau {n} produk yang tidak terjual ≥ 30 hari, mulai dari {nama} (stok {stok})."
4. Pengisi bila slot belum penuh: "Pastikan kasir tersedia pada {hari} {jam}."

**Template "data belum cukup":** "Analisis otomatis akan tersedia setelah ada minimal 14 hari transaksi (saat ini {n} hari)." Ditampilkan bersama KPI biasa.

---

## 5. Kebutuhan untuk full stack

Semua berikut adalah **usulan**. `schema.sql` tidak diubah. Setiap perubahan skema harus melalui protokol sinkronisasi CLAUDE.md, GEMINI.md, dan AGENTS.md.

### 5.1 RPC (SECURITY INVOKER + pemeriksaan izin)

| RPC | Keluaran | Komponen |
|---|---|---|
| `dashboard_kpi(p_start date, p_end date)` | M1–M4 untuk periode kini dan pembanding, ditambah median dan porsi transaksi terbesar | 1–4 |
| `dashboard_daily_trend(p_start, p_end)` | Deret M1/M2 harian, kalender lengkap, untuk kini dan pembanding | 5 |
| `dashboard_top_products(p_start, p_end, p_metric text, p_limit int default 10)` | M6a / M6b | 6 |
| `dashboard_dormant_products(p_days int default 30)` | M7 | 7 |
| `dashboard_cashier_activity(p_start, p_end)` | M8 + M8b | 8 |
| `dashboard_hour_heatmap(p_weeks int default 4)` | M9, 7 × 24 sel | 9 |
| `forecast_ma7(p_as_of date)` | Fallback MA7 dan interval 3.3, format sama dengan endpoint | 10 |
| `forecast_history(p_as_of date, p_days int default 90)` | Input endpoint 3.7 | Edge Function |
| `ai_metrics_snapshot(p_end date)` | JSON 4.2 | Edge Function |

- Helper `has_permission(uid uuid, perm text) returns boolean` berbasis `user_roles` dan `role_permissions`.
- Respons RPC dibatasi ≤ 50 KB agar ringan untuk tablet 2 GB.

### 5.2 Agregat harian (menghemat query di tablet)

- **`mv_daily_store_sales`:** `sale_date`, `n_trx`, `omzet`, `unit`, `n_trx_member`.
- **`mv_daily_product_sales`:** `sale_date`, `product_id`, `qty`, `omzet_item`, `n_trx`.
- Keduanya berupa *materialized view* yang di-refresh pg_cron pukul 00:15 WITA (`REFRESH … CONCURRENTLY`, butuh unique index).
- RPC menggabungkan MV untuk hari-hari lampau dengan query langsung untuk **hari ini**.
- Retur yang dicatat setelah refresh baru terlihat setelah refresh berikutnya. Alternatifnya, refresh dipicu setiap ada RETURN_IN atau VOID.

### 5.3 Indeks yang diusulkan

```sql
-- penjualan valid per waktu (KPI, tren, heatmap)
CREATE INDEX idx_tx_sale_completed_created ON transactions (created_at)
  INCLUDE (total_amount, operator_id, customer_id)
  WHERE transaction_type = 'SALE' AND status = 'COMPLETED';
-- pengawasan kasir (VOID/PENDING per kasir)
CREATE INDEX idx_tx_operator_status_created ON transactions (operator_id, status, created_at)
  WHERE transaction_type = 'SALE';
-- pencarian retur
CREATE INDEX idx_inv_mov_return ON inventory_movements (reference_id, product_id)
  WHERE movement_type = 'RETURN_IN';
-- item per produk (terlaris, tidak terjual, histori prediksi)
CREATE INDEX idx_ti_product_tx ON transaction_items (product_id, transaction_id) INCLUDE (quantity, subtotal);
-- shift per kasir
CREATE INDEX idx_shift_cashier_end ON cash_shifts (cashier_id, end_time) WHERE status = 'CLOSED';
-- prediksi terbaru
CREATE INDEX idx_pred_product_date ON sales_predictions (product_id, prediction_date, created_at DESC);
-- jejak VOID
CREATE INDEX idx_audit_table_action_created ON audit_logs (table_name, action, created_at);
```

**Uji beban** (tanggung jawab data scientist). Muat `data/processed/` ke Postgres lokal sebagai volume ±1 tahun. Target awal (penilaian, bukan hasil ukur): setiap RPC p95 < 300 ms dan payload < 50 KB.

### 5.4 Usulan perubahan skema (untuk didiskusikan, tidak diterapkan)

1. **`sales_predictions`:**
   - tambah `as_of_date DATE NOT NULL`, `horizon_days SMALLINT`, `lower_quantity` dan `upper_quantity NUMERIC(12,2)`, `method VARCHAR(20)`;
   - `UNIQUE (product_id, prediction_date, model_tag, as_of_date)`;
   - pertimbangkan kolom `target VARCHAR(30)` agar prediksi tingkat toko (TAMBAHAN #16) bisa disimpan. Saat ini `product_id NULL` maknanya ambigu.
2. **Jejak VOID:**
   - wajibkan `audit_logs` (`action = 'VOID'`, `table_name = 'transactions'`, `user_id` = pelaku);
   - atau tambah `voided_by`, `voided_at`, `void_reason` di `transactions`. Tanpa salah satunya, M8 tidak tahu **siapa** yang melakukan VOID.
3. **`data_quality_flags`** (usulan lama di `data/CLAUDE.md`): diperlukan agar outlier impor bisa dikecualikan di dasbor dan model.
4. **Keanggotaan pelanggan:** definisikan "member", misalnya `customers.is_member` atau sekadar "pelanggan tercatat" (Q1).
5. **Jam buka toko:** tabel atau konfigurasi `store_settings` untuk M9 dan deteksi transaksi di luar jam buka.

---

## 6. Risiko, ketidaksesuaian, dan pertanyaan terbuka

### 6.1 Risiko

| Risiko | Dampak | Mitigasi |
|---|---|---|
| **Data sintetis.** Tren U terbalik 4×, jam rata 24 jam, outlier 43% omzet | Metrik model dan ambang tidak berlaku untuk toko nyata | Evaluasi ulang model, interval, dan ambang setelah 8 minggu produksi. Jangan presentasikan pola sintetis sebagai temuan bisnis |
| **`scripts/migrate_legacy.py` (di luar area data)** memakai UTC dan memetakan status non-OK → `CANCELLED` (baris 52, 417) | Jika dipakai untuk memuat data, jam di dasbor bergeser 8 jam dan PENDING berubah menjadi CANCELLED | Minta full stack memuat data dari `data/processed/` atau menyelaraskan skrip itu |
| Tenggat model 27-11-2026 (3 hari) | Kandidat 2 tidak sempat. TSB tanpa tuning gagal K1 tipis (80,0% vs ≤ 79,1%) | Kandidat 1 (TSB + tuning α/β) sebagai jalur utama. Kriteria K1–K7 bisa diuji dengan `evaluate.py` |
| Cold start HF Spaces | Prediksi gagal ditulis | Timeout 90 detik + retry + fallback MA7 dari database |
| Kuota Google AI Studio | Tidak ada analisis | Template deterministik 4.5 |
| Stok tidak andal (68,8% ≤ 0) | Komponen risiko habis menyesatkan bila memakai data impor | Aktifkan setelah stok opname awal di aplikasi baru |
| Fitur pengawasan (M8, M8b, M9) tidak teruji dengan data nyata | Bug baru terlihat di produksi | Buat data seed/mock dengan beberapa kasir, VOID, dan shift untuk uji integrasi dan E2E |

### 6.2 Ketidaksesuaian dataset ↔ `schema.sql`

1. Tidak ada data untuk `inventory_movements`, `cash_shifts`, `audit_logs`, `product_prices`, dan `transaction_payments` bermetode nyata.
2. `operator_id` NOT NULL, tetapi legacy tidak punya operator. Semua transaksi masuk ke `admin_legacy`, yang memberi kesan seolah pemilik melayani 133 ribu transaksi.
3. `categories` hanya 2 baris. Nama produk mendukung kategori yang lebih rinci (50,5% terpetakan dengan kata kunci sederhana).
4. `product_barcodes` berisi kode legacy (0% EAN/UPC), jadi tidak bisa dipakai untuk uji `BarcodeDetector`.
5. 42,3% transaksi SALE tidak punya item. Di aplikasi baru, setiap penjualan seharusnya punya item. Pertimbangkan validasi di service layer.
6. Diskon hanya ada di tingkat transaksi (`transaction_items.discount_amount` selalu 0), sehingga Σ omzet item ≠ omzet.
7. `customers.points` semuanya 0, dan tidak ada konsep member.
8. `sales_predictions` tidak punya kolom interval, horizon, maupun kunci unik (5.4).

### 6.3 Ketidaksesuaian dengan file konteks dan skema (hanya dilaporkan, tidak diubah)

| Lokasi | Isi | Masalah |
|---|---|---|
| CLAUDE.md, bagian *Testing Protocol › Unit Testing* | "tax/discount math, **margin profit**" | HPP, margin, dan pajak di luar cakupan |
| `schema.sql` `products.base_price` | "Harga Pokok / Modal" | HPP di luar cakupan. Kolom boleh ada untuk impor, tetapi tidak dipakai dasbor atau model |
| `schema.sql` `transaction_items.profit` | "Dihitung otomatis" | Sama, dan `daily_product_sales.csv` ikut memuat `profit` |
| `schema.sql` `products.min_stock_alert` | "Indikator Notifikasi **FCM**" | CLAUDE.md melarang FCM (wajib W3C Push API) |
| `schema.sql` permission `pos:void_transaction` | "Membatalkan **atau menghapus**" | CLAUDE.md melarang DELETE fisik pada transaksi |
| `schema.sql` komentar `roles.id` | menyebut `inventory_staff` | Seed memakai `warehouse` |
| `schema.sql` deskripsi role `supervisor` | "Akses pembatalan transaksi…" | Sesuai CLAUDE.md, supervisor punya 0 izin. Deskripsi menyesatkan |
| `data/CLAUDE.md` (area data) | "lonjakan di hari Selasa" | Tidak terbukti tanpa outlier (indeks 0,97–1,03). Perlu diperbarui atas persetujuanmu |
| CLAUDE.md | Tidak ada aturan bahwa dasbor dihitung di database, VOID/RETURN_IN dikecualikan, dan zona waktu WITA | Aturan ini sejauh ini hanya ada di catatan pribadi. Perlu disepakati tim agar konsisten di ketiga file konteks |

### 6.4 Pertanyaan terbuka (keputusanmu)

- **Q1. Definisi "member":** apakah cukup "transaksi dengan `customer_id` terisi" (64,1% di dataset), atau perlu flag keanggotaan?
- **Q2. Retur:**
  - Diatribusikan ke tanggal transaksi asal (mengubah angka masa lalu) atau tanggal retur?
  - Untuk retur sebagian (qty retur < qty baris), apakah seluruh baris dibuang (aturan saat ini) atau hanya `qty_retur × unit_price`?
  - Siapa yang boleh mencatat RETURN_IN?
- **Q3. Transaksi besar/outlier di produksi:** apakah KPI menampilkannya apa adanya dengan lencana (usulan), atau perlu mekanisme pengecualian?
- **Q4. Kurasi kategori:** apakah pemilik bersedia memetakan ±1.275 produk? Usulan: draf pemetaan kata kunci (50,5% otomatis), sisanya dilengkapi manual. Tanpa ini, komponen #11 tetap TAMBAHAN.
- **Q5. Data impor ke produksi:** apakah data legacy sintetis ini dimuat ke database produksi? Bila ya, dasbor pemilik akan menampilkan omzet miliaran per hari. Usulan: hanya untuk lingkungan dev/uji beban.
- **Q6. Jam buka toko:** diperlukan untuk heatmap (M9) dan deteksi transaksi di luar jam.
- **Q7. Nilai default N** untuk "tidak terjual" (usulan 30 hari) dan **ambang analisis AI** (14 hari, 5 hari aktif, 50 trx).
- **Q8. Transaksi bernilai Rp 0 dan PENDING** di aplikasi baru: apakah diizinkan? Jika ya, keduanya adalah sinyal pengawasan (TAMBAHAN #14).
- **Q9. Prediksi tingkat toko** (jumlah transaksi harian untuk jadwal kasir): masuk cakupan model? Ini butuh perubahan skema 5.4 no. 1.
- **Q10. Model final:** jika hanya TSB yang lulus K1–K7 sebelum 27-11-2026, apakah itu diterima sebagai model final?
