# Data Card: Dataset Model Sentra-Kas v1

## 1. Asal data

| | |
|---|---|
| Sumber | Database legacy aplikasi kasir lama (15 file SQLite), **dibuat sintetis** dari skema + 5 baris contoh UMKM |
| Pembersihan | `data/scripts/clean_legacy.py` → tabel sesuai `schema.sql` (aturan disepakati 24-11-2026) |
| Dataset model | `data/scripts/build_model_datasets.py` dan `data/scripts/build_handoff_package.py` (deterministik) |
| Rentang dipakai | **29-10-2025 s/d 05-10-2026** (342 hari, WITA). Hari pertama (28-10-2025) dan terakhir (06-10-2026) data mentah dibuang karena timestamp sintetis dijepit ke batas rentang (3.936 dan 2.980 transaksi, padahal median 335/hari) |
| Volume | 122.562 transaksi SALE/COMPLETED, 1.275 produk, 2 kategori (Barang 1.220, Jasa 55) |
| Privasi | Tidak ada data pelanggan, kasir, atau harga modal. Katalog hanya berisi id, SKU, nama, kategori |

## 2. Aturan yang sudah diterapkan

1. Hanya transaksi `SALE` dengan status `COMPLETED`. `VOID` dikecualikan (dataset: 0 VOID), `PENDING` dikecualikan (5.200 transaksi).
2. Baris item yang diretur (`RETURN_IN`) dikecualikan (dataset: 0 retur).
3. **Qty "bersih":** item dari transaksi ber-flag `TOTAL_OUTLIER` (total > Rp 100 jt atau berisi item qty > 1.000) dibuang.
   - Hanya 0,7% transaksi, tetapi menyumbang **45,1% unit** dan 43,4% omzet.
   - Tanpa pembersihan ini, error MA7 naik dari 93% menjadi 126%.
4. Tanggal adalah tanggal lokal **WITA**.
5. Qty dihitung tanpa float (integer per-seratus) lalu ditulis sebagai teks dua desimal. Semua qty di dataset bilangan bulat.

## 3. Karakteristik yang memengaruhi pemodelan

| Karakteristik | Angka | Implikasi |
|---|---|---|
| Sparsity tinggi | Median produk terjual pada 53 dari 342 hari (84,5% hari nol). 29% pasangan (produk, minggu) bernilai 0 | Prediksi **harian** per produk tidak realistis (WAPE ≥ 126%). Target = total 7 hari |
| Konsentrasi | 20% produk = 80% omzet. 31% produk = 80% unit | Akurasi produk laris paling penting |
| Kelompok permintaan (dihitung dari periode train) | laris (≥ 50% hari terjual) 90 produk · sedang (10–50%) 1.116 · jarang (< 10%) 69 | Strata wajib untuk cek bias. Spesifikasi memakai seluruh periode (76/1.095/104); paket ini memakai train saja agar tidak bocor |
| **Tren U terbalik** | Trx/hari: 136 (Nov-25) → 561 (Apr-26) → 116 (Sep-26) | Valid dan test jatuh di **fase turun**: semua metode cenderung over-forecast |
| Tanpa pola mingguan | Indeks per hari 0,97–1,03 (tanpa outlier) | Fitur hari/tanggal tidak berguna (bahkan merugikan di Model B) |
| Jam rata 24 jam | 4,0–4,3% transaksi per jam, 25% pada 00–06 | Artefak sintetis |
| Musiman tahunan | Data < 1 tahun | Tidak bisa dipelajari. Jangan pakai bulan sebagai fitur |
| Nama produk berulang | 1.275 produk, hanya 740 nama unik (1 nama dipakai hingga 59 produk dengan harga berbeda) | Selalu gunakan `product_id` atau SKU, **jangan nama** |

## 4. File data

| File | Granularitas | Baris |
|---|---|---|
| `03_data_siap_model/model_a_produk_7hari/{train,valid,test}.csv` | (produk, `as_of_date` mingguan) | 35.676 / 7.650 / 7.650 |
| `03_data_siap_model/model_b_trx_harian/{train,valid,test}.csv` | (`as_of_date` harian, horizon 1–7) | 1.393 / 294 / 294 |
| `03_data_siap_model/deret_harian/produk_harian.csv` | (tanggal, produk), kalender lengkap: `sale_date, product_id, qty, n_transactions, split` | 436.050 |
| `03_data_siap_model/deret_harian/toko_harian.csv` | tanggal: `sale_date, n_transactions, qty, split` | 342 |
| `01_informasi_data/katalog_produk.csv` | produk: `product_id, sku, nama, category, demand_group, porsi_hari_terjual_train, first_sale_date` | 1.275 |
| `03_data_siap_model/backtest_spec.json` | 39 origin rolling (30-12-2025 s/d 22-09-2026), `tuning_cutoff` 18-04-2026 | — |

Definisi setiap fitur dan peringkat pengaruhnya ada di `03_data_siap_model/<model>/features.md`.

**Split tetap** (ditentukan oleh tanggal label):

| Split | Tanggal label | Catatan |
|---|---|---|
| train | 29-10-2025 s/d 13-07-2026 | Fase naik dan awal turun |
| valid | 14-07 s/d 24-08-2026 (6 minggu) | Fase turun |
| test | 25-08 s/d 05-10-2026 (6 minggu) | Fase turun paling dalam. **Buka sekali** |

**Anti-kebocoran (sudah diuji otomatis):**
- Semua fitur hanya memakai data ≤ `as_of_date`. Menambah data di periode test tidak mengubah satu byte pun di train/valid.
- `demand_group` dihitung dari periode train saja.

## 5. Keterbatasan yang diketahui

- Data sintetis: importance fitur dan akurasi mencerminkan generator, bukan toko nyata. **Evaluasi ulang setelah 8 minggu data produksi.**
- Tidak ada data harga promo, stok historis, kasir, retur, atau libur, sehingga semua itu tidak bisa dipakai sebagai fitur.
- Kategori hanya Barang/Jasa. Kurasi kategori yang lebih rinci masih menunggu keputusan pemilik (Q4).
- 42% transaksi legacy tidak punya item. Transaksi ini ikut dihitung di Model B (jumlah transaksi), tetapi tidak menyumbang unit di Model A.
