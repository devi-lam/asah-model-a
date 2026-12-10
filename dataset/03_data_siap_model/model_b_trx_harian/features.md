# Model B — Prediksi jumlah transaksi harian toko

**Granularitas baris:** 1 baris = (as_of_date harian, horizon h 1-7); label = jumlah transaksi pada target_date

## Kolom identitas

- `as_of_date`
- `target_date`

## Fitur

| Fitur | Kelompok | Definisi | Peringkat importance |
|---|---|---|---|
| `h` | horizon | Horizon: target_date - as_of_date (1-7) | 1 |
| `trx_t` | level_terkini | Jumlah transaksi pada as_of_date | 5 |
| `trx_mean_7d` | level_terkini | Rata-rata transaksi/hari 7 hari terakhir (= prediksi baseline MA7) | 2 |
| `trx_prev_mean_7d` | level_terkini | Rata-rata transaksi/hari hari ke-8 s/d ke-14 sebelum as_of_date | 8 |
| `trx_mean_28d` | level_jangka_panjang | Rata-rata transaksi/hari 28 hari terakhir | 11 |
| `trx_std_7d` | variabilitas | Simpangan baku transaksi harian 7 hari terakhir | 3 |
| `trend_7_28` | tren | trx_mean_7d / trx_mean_28d | 12 |
| `slope_28d` | tren | Kemiringan regresi linear transaksi harian 28 hari terakhir (trx/hari per hari) | 4 |
| `trx_lag7_target` | lag_mingguan | Jumlah transaksi pada target_date - 7 (hari yang sama minggu lalu) | 6 |
| `store_qty_mean_7d` | volume_unit | Rata-rata unit terjual (bersih) per hari 7 hari terakhir | 7 |
| `dow` | kalender | Hari dalam seminggu target_date (0 = Senin) | 13 |
| `is_weekend` | kalender | 1 bila target_date Sabtu/Minggu | 9 |
| `day_of_month` | kalender | Tanggal target_date (1-31) | 14 |
| `month_phase` | kalender | 0 = tgl 1-5, 1 = tgl 6-24, 2 = tgl 25-31 | 10 |

## Label

- `y_trx`: Jumlah transaksi SALE/COMPLETED pada target_date — LABEL

## Fitur paling berpengaruh (eksploratori, data VALID)

Peringkat = **ΔWAPE bila model dilatih ulang TANPA fitur itu** (poin persentase; positif = fitur membantu, negatif = fitur merugikan). Fitur yang saling berkorelasi bisa saling menggantikan, sehingga nilainya kecil satu per satu: lihat juga tabel per kelompok di bawah.

| # | Fitur | Kelompok | ΔWAPE tanpa fitur | Permutation: kenaikan MAE | Spearman (train) |
|---|---|---|---|---|---|
| 1 | `h` | horizon | +0.59 | 0.959 ± 0.168 | +0.017 |
| 2 | `trx_mean_7d` | level_terkini | +0.44 | -0.139 ± 0.076 | +0.935 |
| 3 | `trx_std_7d` | variabilitas | +0.25 | -0.100 ± 0.038 | -0.005 |
| 4 | `slope_28d` | tren | +0.24 | 0.000 ± 0.000 | -0.159 |
| 5 | `trx_t` | level_terkini | +0.22 | 0.068 ± 0.069 | +0.926 |
| 6 | `trx_lag7_target` | lag_mingguan | +0.20 | -0.333 ± 0.157 | +0.917 |
| 7 | `store_qty_mean_7d` | volume_unit | +0.19 | -0.017 ± 0.012 | +0.897 |
| 8 | `trx_prev_mean_7d` | level_terkini | +0.17 | 0.134 ± 0.023 | +0.873 |
| 9 | `is_weekend` | kalender | +0.00 | 0.000 ± 0.000 | +0.021 |
| 10 | `month_phase` | kalender | +0.00 | 0.000 ± 0.000 | +0.001 |
| 11 | `trx_mean_28d` | level_jangka_panjang | +0.00 | 0.000 ± 0.000 | +0.832 |
| 12 | `trend_7_28` | tren | -0.00 | 0.000 ± 0.000 | -0.207 |
| 13 | `dow` | kalender | -0.14 | -0.993 ± 0.090 | +0.017 |
| 14 | `day_of_month` | kalender | -0.75 | -0.306 ± 0.219 | +0.032 |

### Per kelompok fitur

*Latih ulang tanpa kelompok*: perubahan WAPE valid bila seluruh kelompok dibuang (positif = kelompok membantu; negatif = kelompok merugikan → kandidat dibuang). *Permutation*: kolom dalam kelompok diacak bersama.

| # | Kelompok | Fitur | ΔWAPE tanpa kelompok | Permutation: kenaikan MAE | % MAE |
|---|---|---|---|---|---|
| 1 | horizon | h | +0.59 | 0.760 ± 0.257 | 4.5% |
| 2 | level_terkini | trx_t, trx_mean_7d, trx_prev_mean_7d | +0.44 | 0.026 ± 0.084 | 0.2% |
| 3 | variabilitas | trx_std_7d | +0.25 | -0.097 ± 0.041 | -0.6% |
| 4 | tren | trend_7_28, slope_28d | +0.24 | 0.000 ± 0.000 | 0.0% |
| 5 | lag_mingguan | trx_lag7_target | +0.20 | -0.437 ± 0.091 | -2.6% |
| 6 | volume_unit | store_qty_mean_7d | +0.19 | 0.009 ± 0.025 | 0.1% |
| 7 | level_jangka_panjang | trx_mean_28d | +0.00 | 0.000 ± 0.000 | 0.0% |
| 8 | kalender | dow, is_weekend, day_of_month, month_phase | -1.22 | -1.313 ± 0.391 | -7.8% |

## Konteks: model eksploratori vs baseline (VALID)

| Metode | WAPE | Bias |
|---|---|---|
| Model eksploratori | 7.06% | 3.48% |
| MA7 (baseline wajib) | 10.55% | 10.06% |
| MA28 | 27.04% | 27.04% |

| Horizon h | WAPE model | WAPE MA7 |
|---|---|---|
| 1 | 6.48% | 7.26% |
| 2 | 6.54% | 7.92% |
| 3 | 7.0% | 9.02% |
| 4 | 6.85% | 10.2% |
| 5 | 7.3% | 11.71% |
| 6 | 7.43% | 13.11% |
| 7 | 7.85% | 14.67% |

Catatan cara membaca:
- Model eksploratori = `HistGradientBoostingRegressor` (Poisson, parameter tetap, tanpa tuning), memprediksi rasio label / s dengan s = max(trx_mean_7d, 1); fitur `trx_t`, `trx_prev_mean_7d`, `trx_mean_28d`, `trx_std_7d`, `slope_28d`, `trx_lag7_target` juga dibagi s. Model level-absolut overshoot pada periode valid (tren turun), sedangkan rasio belajar koreksi terhadap level terkini.
- **BUKAN model final.** Angka hanya konteks bagi importance; AI engineer bebas memilih arsitektur.
- Fitur berkorelasi saling berbagi importance permutation: fitur berperingkat rendah belum tentu tak berguna. Pakai tabel per kelompok + latih ulang untuk keputusan buang/pertahankan.
- Data sintetis: importance mencerminkan generator data, bukan perilaku pelanggan nyata.
