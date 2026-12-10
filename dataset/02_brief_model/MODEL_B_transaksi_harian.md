# Brief Model B: Prediksi Jumlah Transaksi Harian Toko (1–7 Hari)

| | |
|---|---|
| Status | **OPSIONAL**. Kerjakan hanya setelah Model A lulus. Penyimpanan hasil masih menunggu keputusan skema (Q9) |
| Pemilik target dan metrik | Data scientist |
| Pemilik arsitektur dan implementasi | AI engineer |

## 1. Tujuan bisnis

Pemilik menyusun **jadwal kasir**: hari mana yang perlu kasir tambahan. Model memperkirakan **jumlah transaksi
penjualan per hari untuk 7 hari ke depan**. Hasilnya tampil di dasbor (komponen V-13: kolom 7 hari + rentang + garis MA7).

## 2. Definisi target

| | |
|---|---|
| **Label** | `y_trx` = jumlah transaksi SALE/COMPLETED pada `target_date` (WITA) |
| Unit prediksi | Satu `as_of_date` dan horizon `h` = 1…7 (`target_date = as_of_date + h`) |
| Catatan | Semua transaksi SALE/COMPLETED dihitung, termasuk transaksi outlier dan transaksi legacy tanpa item (jumlah transaksi tidak terdistorsi nilai) |

## 3. Input pelatihan

| File | Isi |
|---|---|
| `03_data_siap_model/model_b_trx_harian/{train,valid,test}.csv` | 1 baris per (`as_of_date`, `h`): 14 fitur + `y_trx`. Baris = 1.393 / 294 / 294 |
| `03_data_siap_model/deret_harian/toko_harian.csv` | Deret harian `n_transactions` (kalender lengkap) untuk model deret waktu |

**Hasil fitur** (latih ulang tanpa kelompok, ΔWAPE valid):

| Kelompok | ΔWAPE bila dibuang | Rekomendasi |
|---|---|---|
| horizon `h` | +0,6 | Pakai |
| level terkini (`trx_t`, `trx_mean_7d`, `trx_prev_mean_7d`) | +0,4 | Pakai |
| variabilitas, tren, lag minggu lalu, volume unit | +0,2 masing-masing | Pakai |
| level 28 hari | 0,0 | Netral |
| **kalender** (`dow`, `is_weekend`, `day_of_month`, `month_phase`) | **−1,2** | **Buang**. Tidak ada pola mingguan di data ini. Uji ulang setelah ada data produksi |

Model eksploratori yang memprediksi **rasio** `y_trx / trx_mean_7d` mencapai WAPE valid **7,1% vs MA7 10,6%**, lebih baik di semua horizon (h=7: 7,9% vs 14,7%). Target rasio terbukti penting: model berbasis level absolut overshoot (WAPE 30%).

## 4. Input inferensi

Contoh: `kontrak_api/model_b_request.example.json`.

| Field | Keterangan |
|---|---|
| `as_of_date` | Hari terakhir histori (WITA) |
| `horizon_days` | 7 |
| `history_trx` | Jumlah transaksi harian, kalender lengkap, **minimal 56 nilai** (disarankan 90), berakhir di `as_of_date` |
| `history_qty` | Opsional: unit terjual harian (bersih), panjang sama |

## 5. Output yang diinginkan

Contoh: `kontrak_api/model_b_response.example.json`.

- `predictions[]`: 7 elemen `{date, h, point, lower, upper}`, rentang 80%.
- `0 ≤ lower ≤ point ≤ upper`. `point` boleh pecahan; tampilan dasbor membulatkan.
- Respons juga berisi `model_tag`, `as_of_date`, `interval_level: 0.8`, dan `generated_at`.

## 6. Baseline

- **MA7** = rata-rata transaksi 7 hari terakhir (`trx_mean_7d`), sama untuk semua horizon.
- Contoh rentang MA7 yang dikalibrasi di train (±10%) hanya mencakup 45,9% di valid. Rentang yang baik harus melebar dengan horizon dan mengikuti perubahan tren.

## 7. Evaluasi dan kriteria lulus (usulan)

Split tetap sudah memakai origin harian (6 minggu × 7 horizon), jadi cukup:

```bash
python 04_evaluasi/evaluate.py b-split --split valid --pred prediksi_b_valid.csv   # tuning
python 04_evaluasi/evaluate.py b-split --split test  --pred prediksi_b_test.csv    # sekali, laporan akhir
```

| # | Kriteria | Ambang | MA7 valid |
|---|---|---|---|
| B1 | WAPE keseluruhan | ≤ 0,85 × MA7 (≤ 8,97% di valid) | 10,55% |
| B2 | WAPE per horizon | Tidak lebih buruk dari MA7 di horizon mana pun | 7,3% (h=1) … 14,7% (h=7) |
| B3 | \|bias\| | ≤ 5% | +10,1% |
| B4 | Cakupan rentang 80% | 75–90% | 45,9% |

## 8. Batasan dan serahan

Sama dengan Model A (brief A §8–§9): HF Spaces CPU gratis, deterministik, model card, keluaran `evaluate.py`.

Model B bisa disajikan dari Space yang sama dengan endpoint `POST /v1/forecast-store`. Ukurannya sangat kecil (1 deret, 7 output).

**Ketergantungan:** tabel `sales_predictions` saat ini hanya menyimpan qty per produk. Penyimpanan prediksi transaksi toko butuh perubahan skema (spesifikasi 5.4 no. 1) yang diputuskan bersama full stack.
