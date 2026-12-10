# Brief Model A: Prediksi Unit Terjual per Produk (7 Hari)

| | |
|---|---|
| Status | **WAJIB**. Disyaratkan project plan: "model memiliki metrik yang baik serta tidak bias" |
| Tenggat | ± 27 November 2026 |
| Pemilik target dan metrik | Data scientist |
| Pemilik arsitektur dan implementasi | AI engineer |

## 1. Tujuan bisnis

Pemilik petshop memutuskan **restok**: produk apa yang perlu dibeli dan berapa banyak. Model memperkirakan
**berapa unit setiap produk akan terjual dalam 7 hari ke depan**, beserta rentang ketidakpastiannya. Hasilnya tampil di dasbor pemilik
(komponen V-7: titik + rentang) dan disimpan di tabel `sales_predictions`.

Bukan tujuan: memprediksi omzet, laba, atau perilaku pelanggan individu.

## 2. Definisi target

| | |
|---|---|
| **Label utama** | `y_qty_next7` = total unit terjual (qty bersih) pada `as_of_date + 1` s/d `as_of_date + 7` |
| Label opsional | `y_qty_next14` (total 14 hari). Kosong bila jendela melewati batas split |
| Unit prediksi | Satu produk (`product_id`), satu `as_of_date` |
| "Qty bersih" | SALE/COMPLETED, tanpa VOID/RETURN_IN, tanpa transaksi `TOTAL_OUTLIER` (DATA_CARD §2) |
| Mengapa total 7 hari, bukan harian | Median produk 84,5% hari tanpa penjualan. WAPE harian per produk ≥ 126% untuk semua metode yang diuji |
| Cakupan | Semua produk aktif. Produk dengan histori < 28 hari **atau** terjual < 4 hari dalam 28 hari terakhir memakai fallback MA7 (kolom `fallback_ma7`) |

## 3. Input pelatihan (pilih salah satu atau keduanya)

| Pilihan | File | Cocok untuk |
|---|---|---|
| **Tabel fitur** | `03_data_siap_model/model_a_produk_7hari/{train,valid,test}.csv`: 20 fitur siap pakai + label + strata | Model global tabular (LightGBM, HistGradientBoosting) |
| **Deret harian** | `03_data_siap_model/deret_harian/produk_harian.csv` (kalender lengkap, qty bersih) + `backtest_spec.json` | Model deret waktu per produk (TSB, Croston-SBA, SES) dan backtest resmi |

Kolom strata (`category`, `demand_group`, `fallback_ma7`) **bukan fitur**. Kolom ini dipakai untuk cek bias.

**Fitur yang terbukti membantu** (latih ulang tanpa kelompok, ΔWAPE valid; detail di `features.md`):

| Kelompok | ΔWAPE bila dibuang | Rekomendasi |
|---|---|---|
| frekuensi: `sale_days_7d/28d`, `sale_days_frac_56d`, `days_since_last_sale`, `trx_count_28d` | **+11,6 poin** | Pakai |
| volume jangka panjang: `qty_28d`, `qty_56d`, `wk_max_8w` | +5,2 | Pakai |
| baseline TSB: `tsb_7d` | +1,5 | Pakai |
| tren: `trend_7_28` | +0,7 | Pakai |
| produk: `harga_terakhir`, `is_jasa`, `product_age_days` | +0,3 | Opsional |
| volume terkini: `qty_7d`, `qty_prev_7d`, `qty_14d` | −0,3 | Netral |
| variabilitas: `wk_std_8w` | −2,5 | Pertimbangkan dibuang |
| konteks toko: `store_trx_7d`, `store_qty_7d`, `store_trend_7_28` | **−7,0** | **Buang**, kemungkinan proksi rezim tren dan **tidak tersedia di request produksi** |

Dilarang dipakai: hari/tanggal/bulan kalender, apa pun yang diturunkan dari HPP (`base_price`, `profit`), dan atribut pelanggan.

## 4. Input inferensi (produksi)

Endpoint menerima **histori qty harian per produk**. Server tidak punya akses database.

> **Aturan penting:** setiap fitur yang dipakai model harus bisa dihitung **hanya dari isi request**.
> Implementasikan perhitungan fitur dalam **satu modul yang sama** untuk pelatihan dan inferensi (hindari *training-serving skew*).

Contoh dan skema lengkap: `kontrak_api/model_a_request.example.json`, `kontrak_api/model_a_request.schema.json`.

| Field | Tipe | Keterangan |
|---|---|---|
| `request_id` | string | UUID, dikembalikan di respons |
| `as_of_date` | `YYYY-MM-DD` | Hari terakhir histori (WITA). Prediksi untuk `as_of_date+1` s/d `+horizon_days` |
| `horizon_days` | 7 (atau 14) | |
| `series[]` | array, ≤ 500 produk per request | |
| `series[].product_id` | UUID | |
| `series[].history` | array angka ≥ 0, panjang 1–90 | Qty bersih harian, kalender lengkap (hari kosong = 0), kronologis, berakhir di `as_of_date` |
| `series[].first_sale_date` | `YYYY-MM-DD` atau null | Untuk umur produk |
| `series[].category`, `demand_group` | string | Opsional sebagai fitur. Wajib untuk pelaporan |

## 5. Output yang diinginkan

Contoh dan skema: `kontrak_api/model_a_response.example.json`, `kontrak_api/model_a_response.schema.json`.

Per produk:
- `total`: `{point, lower, upper}`, total unit 7 hari dengan rentang **80%** (`lower` = kuantil 10%, `upper` = kuantil 90%);
- `daily[]`: 7 elemen `{date, point, lower, upper}`. Rincian harian boleh `total / 7` bila model tidak membedakan hari, karena pola mingguan tidak ada;
- `method`: `"model"` atau `"ma7_fallback"`;
- `warnings`: array, bisa kosong; berisi `"INSUFFICIENT_HISTORY"` dan/atau `"CLIPPED"`.

Respons juga berisi `model_tag` (mis. `tsb-v1-20261127`), `as_of_date`, `horizon_days`, `interval_level: 0.8`, dan `generated_at`.

**Aturan validasi** (respons yang melanggar ditolak, lalu sistem memakai fallback MA7):
- `0 ≤ lower ≤ point ≤ upper`. Tidak ada NaN/∞. Dibulatkan 2 desimal.
- `upper ≤ 3 × total 7-harian tertinggi dalam history`. Nilai di atasnya dipotong dan `warnings` diberi `"CLIPPED"`.
- `daily` tepat `horizon_days` elemen dan `Σ daily.point ≈ total.point` (toleransi 0,05).
- Produk dengan input rusak tidak menggagalkan request. Produk itu masuk `errors[]`.

**Kesalahan dan cold start:**
- HTTP 422 untuk request yang salah skema. HTTP 503 saat model belum termuat.
- `GET /health` → `{"status": "ok", "model_tag": "..."}`.
- Pemanggil memakai timeout 90 detik dan 1 kali retry.

## 6. Baseline dan fallback

- **MA7** = total qty bersih 7 hari terakhir (`as_of_date − 6` s/d `as_of_date`). Di tabel fitur sama dengan `qty_7d`.
- Rentang MA7: `max(0, F + q·√(F+1))` dengan q per kelompok (q10/q90): laris −8,39/+15,78 · sedang −5,30/+20,24 · jarang −4,36/+17,00.
- MA7 juga dipakai frontend bila endpoint gagal. Hitungannya dilakukan di database, bukan di model.

## 7. Evaluasi dan kriteria lulus

**Resmi: rolling-origin** (`backtest_spec.json`):
- 39 origin mingguan, 30-12-2025 s/d 22-09-2026; histori minimum 63 hari.
- Tuning **hanya** dengan origin < `tuning_cutoff` (18-04-2026).
- Prediksi semua 1.275 produk di setiap origin, lalu jalankan:

```bash
python 04_evaluasi/evaluate.py a-backtest --pred prediksi_backtest.csv
```

| # | Kriteria | Ambang | MA7 (acuan) |
|---|---|---|---|
| K1 | WAPE keseluruhan | ≤ 0,85 × WAPE MA7 (≤ **79,10%**) | 93,06% |
| K2 | WAPE per kelompok (laris/sedang/jarang) dan kategori (Barang/Jasa) | Tidak lebih buruk dari MA7 di strata mana pun | laris 50,0% · sedang 129,0% · jarang 162,5% |
| K3 | \|bias\| keseluruhan | ≤ 5% | +1,0% |
| K4 | \|bias\| per kelompok | laris/sedang ≤ 10%, jarang ≤ 20% | ≤ 1,0% |
| K5 | Cakupan rentang 80% di paruh 2 (origin ≥ cutoff) | 75–90% | 83,7% |
| K6 | WAPE paruh 2 | Tidak lebih buruk dari MA7 paruh 2 | 96,5% |
| K7 | Waktu inferensi 1.275 produk di HF Spaces CPU gratis (setelah warm) | ≤ 10 detik | ukur sendiri |

Acuan kelayakan (diukur dengan `evaluate.py` di paket ini): TSB α=β=0,1 **tanpa tuning** mencapai WAPE **79,98%** (14,1% lebih baik dari MA7).
- Gagal tipis di K1 (batas 79,10%).
- Produk jarang over-forecast +56,5%, sehingga gagal K2/K4.
- K1 realistis dicapai dengan tuning α/β dan penanganan khusus produk jarang (lihat `05_saran.md`).

**Laporan akhir split tetap** (sekali, setelah model final dipilih):

```bash
python 04_evaluasi/evaluate.py a-split --split test --pred prediksi_test.csv
```

- Syaratnya: WAPE tidak lebih buruk dari MA7. Bias per kelompok **dilaporkan**.
- Valid dan test jatuh di fase tren turun, sehingga semua metode cenderung over-forecast. Di valid: MA7 +12,1%, TSB +26,1%, model eksploratori +32,1%.
- K3/K4 di split ini bersifat informasi, bukan syarat lulus.

## 8. Batasan teknis

- **Hugging Face Spaces CPU gratis:** RAM terbatas dan bisa cold start. Muat model sekali saat startup. Hindari dependensi berat.
- Ukuran artefak model disarankan < 5 MB. Tanpa GPU.
- Deterministik: seed tetap, versi pustaka dicatat, `model_tag` unik per versi.
- Retrain mingguan cukup. Inferensi dijalankan harian (05:00 WITA) oleh Edge Function, bukan oleh tablet.

## 9. Yang diserahkan AI engineer

1. `prediksi_backtest.csv` + keluaran `evaluate.py a-backtest` (K1–K6) untuk model final dan kandidat yang ditolak.
2. `prediksi_test.csv` + keluaran `evaluate.py a-split --split test` (sekali).
3. **Model card** (±1 halaman):
   - metode dan hiperparameter, `model_tag`;
   - fitur yang dipakai;
   - hasil per kelompok/kategori, bias;
   - cakupan interval;
   - waktu inferensi (K7);
   - keterbatasan.
4. Endpoint di HF Spaces sesuai kontrak (§4–§5) + `/health`.
5. Kode pelatihan dan inferensi yang bisa dijalankan ulang (modul fitur yang sama untuk keduanya).

Jika tidak ada kandidat yang lulus K1–K6 sebelum tenggat, laporkan hasil apa adanya. Dasbor tetap memakai MA7, dan tujuan model ditandai belum tercapai.
