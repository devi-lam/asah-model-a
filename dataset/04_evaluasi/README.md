# Evaluasi: rumus resmi tim

Gunakan `evaluate.py` untuk **semua** angka yang dilaporkan, supaya hasil AI engineer, data scientist, dan dasbor bisa dibandingkan.
Pustaka yang dibutuhkan hanya `pandas` dan `numpy`. Jalankan dari folder induk paket.

## Mode

| Mode | Untuk | Perintah |
|---|---|---|
| `a-backtest` | Model A, **kriteria resmi K1–K6** (rolling-origin, 39 origin) | `python 04_evaluasi/evaluate.py a-backtest --pred prediksi_backtest.csv` |
| `a-split` | Model A, tuning (`valid`) dan laporan akhir (`test`, sekali) | `python 04_evaluasi/evaluate.py a-split --split valid --pred prediksi_valid.csv` |
| `b-split` | Model B, kriteria B1–B4 | `python 04_evaluasi/evaluate.py b-split --split valid --pred prediksi_b_valid.csv` |

Tambahkan `--json hasil.json` untuk menyimpan status setiap kriteria.

## Format file prediksi (CSV)

| Model | Kolom wajib | Opsional | Baris yang harus ada |
|---|---|---|---|
| A, `a-backtest` | `as_of_date, product_id, pred` | `lower, upper` (rentang 80%, wajib untuk K5) | Semua 1.275 produk × 39 origin di `backtest_spec.json` (49.725 baris) |
| A, `a-split` | `as_of_date, product_id, pred` | `lower, upper` | Semua baris di `{split}.csv` |
| B, `b-split` | `as_of_date, target_date, pred` | `lower, upper` | Semua baris di `{split}.csv` |

- `pred` untuk Model A adalah **total 7 hari** setelah `as_of_date`. Untuk Model B, jumlah transaksi pada `target_date`.
- Nilai tidak boleh negatif, harus `lower ≤ pred ≤ upper`, dan kunci tidak boleh ganda. Pelanggaran dihentikan dengan pesan error.

Contoh file yang valid ada di `contoh_prediksi/` (baseline MA7). Keluarannya ada di `contoh_output_ma7.txt`.
MA7 memang gagal K1/B1, karena kriteria itu menuntut model lebih baik ≥ 15% dari MA7.

## Rumus

- WAPE = Σ|pred − aktual| / Σ|aktual| × 100
- bias% = (Σpred − Σaktual) / Σaktual × 100 (positif = over-forecast)
- cakupan = % baris dengan `lower ≤ aktual ≤ upper`
- Strata: `demand_group` dari `katalog_produk.csv` (dihitung dari periode train), `category`
