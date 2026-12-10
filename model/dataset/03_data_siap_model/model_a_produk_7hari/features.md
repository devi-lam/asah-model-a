# Model A — Prediksi unit per produk, total 7 hari

**Granularitas baris:** 1 baris = (produk, as_of_date mingguan); label = total unit 7 hari setelah as_of_date

## Kolom identitas

- `as_of_date`
- `label_start`
- `label_end`
- `product_id`

## Kolom strata (BUKAN fitur — untuk evaluasi bias)

- `category`: Kategori produk (Barang/Jasa)
- `demand_group`: laris (>=50% hari terjual) / sedang (10-50%) / jarang (<10%), dihitung HANYA dari periode train
- `fallback_ma7`: true bila umur produk < 28 hari atau terjual < 4 hari dalam 28 hari: di produksi memakai MA7

## Fitur

| Fitur | Kelompok | Definisi | Peringkat importance |
|---|---|---|---|
| `qty_7d` | volume_terkini | Unit terjual 7 hari terakhir s/d as_of_date (= prediksi baseline MA7 untuk total 7 hari) | 18 |
| `qty_prev_7d` | volume_terkini | Unit terjual pada hari ke-8 s/d ke-14 sebelum as_of_date | 4 |
| `qty_14d` | volume_terkini | Unit terjual 14 hari terakhir | 19 |
| `qty_28d` | volume_jangka_panjang | Unit terjual 28 hari terakhir | 1 |
| `qty_56d` | volume_jangka_panjang | Unit terjual 56 hari terakhir | 14 |
| `wk_max_8w` | volume_jangka_panjang | Total mingguan tertinggi dari 8 minggu terakhir | 8 |
| `wk_std_8w` | variabilitas | Simpangan baku total mingguan 8 minggu terakhir | 17 |
| `sale_days_7d` | frekuensi | Jumlah hari ada penjualan dalam 7 hari terakhir | 12 |
| `sale_days_28d` | frekuensi | Jumlah hari ada penjualan dalam 28 hari terakhir | 3 |
| `sale_days_frac_56d` | frekuensi | Porsi hari ada penjualan dalam 56 hari terakhir | 5 |
| `days_since_last_sale` | frekuensi | Hari sejak terakhir terjual (0 = terjual pada as_of_date) | 10 |
| `trx_count_28d` | frekuensi | Jumlah transaksi yang memuat produk dalam 28 hari terakhir | 2 |
| `trend_7_28` | tren | (qty_7d + 1) / (qty_28d / 4 + 1); > 1 berarti minggu terakhir di atas rata-rata 4 minggu | 11 |
| `tsb_7d` | baseline_tsb | Prediksi TSB (alpha=beta=0.1) x 7, dihitung dari histori s/d as_of_date | 7 |
| `harga_terakhir` | produk | unit_price terakhir yang tercatat s/d as_of_date (Rp) | 9 |
| `is_jasa` | produk | 1 bila kategori Jasa, 0 bila Barang | 13 |
| `product_age_days` | produk | Hari sejak produk pertama kali terjual (bersih) s/d as_of_date | 15 |
| `store_trx_7d` | konteks_toko | Jumlah transaksi toko 7 hari terakhir | 16 |
| `store_qty_7d` | konteks_toko | Unit terjual toko (bersih) 7 hari terakhir | 20 |
| `store_trend_7_28` | konteks_toko | Rasio rata-rata trx toko 7 hari / 28 hari | 6 |

## Label

- `y_qty_next7`: Unit terjual (bersih) as_of_date+1 s/d +7 — LABEL UTAMA
- `y_qty_next14`: Unit terjual (bersih) as_of_date+1 s/d +14 — label opsional; kosong bila jendela melewati batas split

## Fitur paling berpengaruh (eksploratori, data VALID)

Peringkat = **ΔWAPE bila model dilatih ulang TANPA fitur itu** (poin persentase; positif = fitur membantu, negatif = fitur merugikan). Fitur yang saling berkorelasi bisa saling menggantikan, sehingga nilainya kecil satu per satu: lihat juga tabel per kelompok di bawah.

| # | Fitur | Kelompok | ΔWAPE tanpa fitur | Permutation: kenaikan MAE | Spearman (train) |
|---|---|---|---|---|---|
| 1 | `qty_28d` | volume_jangka_panjang | +4.51 | 37.034 ± 3.292 | +0.382 |
| 2 | `trx_count_28d` | frekuensi | +3.34 | 0.039 ± 0.052 | +0.429 |
| 3 | `sale_days_28d` | frekuensi | +2.59 | -0.340 ± 0.024 | +0.423 |
| 4 | `qty_prev_7d` | volume_terkini | +2.44 | 0.494 ± 0.397 | +0.315 |
| 5 | `sale_days_frac_56d` | frekuensi | +2.18 | 0.154 ± 0.136 | +0.440 |
| 6 | `store_trend_7_28` | konteks_toko | +1.67 | 0.000 ± 0.000 | -0.024 |
| 7 | `tsb_7d` | baseline_tsb | +1.45 | 0.096 ± 0.091 | +0.379 |
| 8 | `wk_max_8w` | volume_jangka_panjang | +1.22 | 0.856 ± 0.052 | +0.346 |
| 9 | `harga_terakhir` | produk | +0.99 | -0.066 ± 0.036 | +0.015 |
| 10 | `days_since_last_sale` | frekuensi | +0.98 | 0.188 ± 0.070 | -0.258 |
| 11 | `trend_7_28` | tren | +0.74 | 0.500 ± 0.039 | +0.035 |
| 12 | `sale_days_7d` | frekuensi | -0.08 | -0.068 ± 0.007 | +0.342 |
| 13 | `is_jasa` | produk | -0.51 | 0.011 ± 0.007 | -0.005 |
| 14 | `qty_56d` | volume_jangka_panjang | -0.86 | 0.377 ± 0.176 | +0.401 |
| 15 | `product_age_days` | produk | -2.40 | -0.079 ± 0.011 | +0.071 |
| 16 | `store_trx_7d` | konteks_toko | -2.51 | -0.012 ± 0.013 | +0.144 |
| 17 | `wk_std_8w` | variabilitas | -2.52 | 0.224 ± 0.075 | +0.331 |
| 18 | `qty_7d` | volume_terkini | -2.60 | 0.803 ± 0.037 | +0.300 |
| 19 | `qty_14d` | volume_terkini | -2.98 | 1.142 ± 0.147 | +0.345 |
| 20 | `store_qty_7d` | konteks_toko | -3.50 | -0.009 ± 0.030 | +0.143 |

### Per kelompok fitur

*Latih ulang tanpa kelompok*: perubahan WAPE valid bila seluruh kelompok dibuang (positif = kelompok membantu; negatif = kelompok merugikan → kandidat dibuang). *Permutation*: kolom dalam kelompok diacak bersama.

| # | Kelompok | Fitur | ΔWAPE tanpa kelompok | Permutation: kenaikan MAE | % MAE |
|---|---|---|---|---|---|
| 1 | frekuensi | sale_days_7d, sale_days_28d, sale_days_frac_56d, days_since_last_sale, trx_count_28d | +11.63 | 1.712 ± 0.088 | 10.9% |
| 2 | volume_jangka_panjang | qty_28d, qty_56d, wk_max_8w | +5.24 | 44.395 ± 3.608 | 282.5% |
| 3 | baseline_tsb | tsb_7d | +1.45 | 0.058 ± 0.090 | 0.4% |
| 4 | tren | trend_7_28 | +0.74 | 0.508 ± 0.133 | 3.2% |
| 5 | produk | harga_terakhir, is_jasa, product_age_days | +0.27 | -0.072 ± 0.056 | -0.5% |
| 6 | volume_terkini | qty_7d, qty_prev_7d, qty_14d | -0.33 | 1.657 ± 0.151 | 10.5% |
| 7 | variabilitas | wk_std_8w | -2.52 | 0.270 ± 0.075 | 1.7% |
| 8 | konteks_toko | store_trx_7d, store_qty_7d, store_trend_7_28 | -6.97 | -0.017 ± 0.018 | -0.1% |

## Konteks: model eksploratori vs baseline (VALID)

| Metode | WAPE | Bias |
|---|---|---|
| Model eksploratori | 100.68% | 32.06% |
| MA7 (baseline wajib) | 108.75% | 12.13% |
| TSB | 100.18% | 26.15% |
| MA28 | 104.94% | 29.21% |

| Kelompok | Baris | WAPE model | WAPE MA7 | Bias model | Bias MA7 |
|---|---|---|---|---|---|
| laris | 540 | 56.72% | 59.27% | 30.81% | 15.36% |
| sedang | 6696 | 136.96% | 150.13% | 31.88% | 8.9% |
| jarang | 414 | 186.72% | 188.24% | 73.39% | 23.56% |

Catatan cara membaca:
- Model eksploratori = `HistGradientBoostingRegressor` (Poisson, parameter tetap, tanpa tuning), memprediksi rasio label / s dengan s = qty_28d / 4 + 1 (level mingguan 4 minggu terakhir); fitur `qty_7d`, `qty_prev_7d`, `qty_14d`, `qty_28d`, `qty_56d`, `wk_max_8w`, `wk_std_8w`, `tsb_7d` juga dibagi s. Model level-absolut overshoot pada periode valid (tren turun), sedangkan rasio belajar koreksi terhadap level terkini.
- **BUKAN model final.** Angka hanya konteks bagi importance; AI engineer bebas memilih arsitektur.
- Fitur berkorelasi saling berbagi importance permutation: fitur berperingkat rendah belum tentu tak berguna. Pakai tabel per kelompok + latih ulang untuk keputusan buang/pertahankan.
- Data sintetis: importance mencerminkan generator data, bukan perilaku pelanggan nyata.
