# Saran untuk AI Engineer

Saran dari data scientist, berdasarkan profil data dan eksperimen eksploratori. **Keputusan arsitektur tetap milikmu.**
Semua angka bisa direproduksi dengan `evaluate.py` dan skrip di repo (`data/scripts/`).

## 1. Prioritas dengan tenggat 3 hari

| Hari | Fokus | Hasil minimum |
|---|---|---|
| 1 | **TSB / Croston-SBA** per produk dari `deret_harian/produk_harian.csv`. Tuning α, β hanya pada origin < `tuning_cutoff`. Tambahkan rentang empiris | `prediksi_backtest.csv` + `evaluate.py a-backtest` lulus K1–K6. TSB tanpa tuning 79,98% (target ≤ 79,10%): tinggal tipis, tetapi **butuh tuning dan perlakuan produk jarang** |
| 2 | (Bila hari 1 aman) model global gradient boosting dari tabel fitur, dengan **target rasio** (§3) | Bandingkan dengan TSB memakai `evaluate.py`. Pilih yang lulus dan paling sederhana |
| 3 | Endpoint HF Spaces sesuai kontrak, `/health`, uji cold start dan waktu inferensi (K7), model card, laporan test (sekali) | Endpoint hidup + laporan |

Model B hanya dikerjakan bila Model A selesai lebih awal.

## 2. Mulai dari TSB (titik awal, belum di-tuning)

```python
import numpy as np

def tsb_forecast(history: np.ndarray, alpha=0.1, beta=0.1, horizon=7) -> float:
    """history: qty harian (kalender lengkap). Kembalikan TOTAL prediksi `horizon` hari."""
    nz = np.flatnonzero(history > 0)
    if nz.size == 0:
        return 0.0
    z, p = history[nz[0]], 1.0            # mulai dari penjualan pertama
    for y in history[nz[0] + 1:]:
        if y > 0:
            z += alpha * (y - z)
        p += beta * ((y > 0) - p)
    return float(z * p * horizon)
```

- Vektorisasi lintas produk (loop per hari, numpy per produk) membuat 1.275 produk selesai dalam milidetik. Model ini tanpa artefak, sehingga cocok untuk CPU gratis.
- Hasil kode di atas (α=β=0,1) pada `evaluate.py a-backtest`:
  - WAPE 80,25%: laris 43,1%, sedang 109,7%, jarang **201,8%** (MA7: 50,0 / 129,0 / 162,5).
  - Bias keseluruhan +2,8%, tetapi **jarang +62,0%**. Penyebabnya, p dimulai dari 1 pada penjualan pertama lalu turun lambat.
  - Memulai p dari 0 di hari pertama data memberi WAPE 79,98% dan bias jarang +56,5%.
- Perbaiki produk jarang dengan: β lebih besar atau α/β per kelompok, koreksi SBA (×(1−α/2)), atau langsung `ma7_fallback` bila terjual < 4 hari dalam 28 hari terakhir (aturan fallback brief §2).

## 3. Pelajaran dari eksperimen eksploratori

1. **Gunakan target rasio terhadap level terkini** untuk model global: `y / s` dengan `s = qty_28d/4 + 1` (A) atau `s = trx_mean_7d` (B), dan fitur volume ikut dibagi `s`.
   - Model berbasis level absolut overshoot saat tren berbalik. Di Model B, WAPE-nya 30% vs 7,1% dengan rasio.
2. **Fitur frekuensi** (berapa hari terjual, hari sejak terakhir terjual) paling berguna untuk Model A (+11,6 poin).
3. **Buang fitur konteks toko** (−7,0 poin di A) **dan kalender** (−1,2 poin di B). Keduanya merugikan pada data ini.
4. **Jangan mengekstrapolasi tren** (Holt tanpa *damping*, regresi waktu). Tren U terbalik kemungkinan besar artefak generator.
5. **Valid dan test ada di fase turun.** Semua metode over-forecast di sana (MA7 +12%, TSB +26%, model eksploratori +32%).
   - Bobot data terbaru, jendela adaptif, atau target rasio membantu.
   - Laporkan bias per kelompok dengan jujur.

## 4. Rentang prediksi (wajib, K5)

- Cara paling sederhana yang sudah terbukti: residual ternormalisasi `r = (aktual − F) / √(F + 1)`.
  - Ambil kuantil 10% dan 90% per kelompok dari origin tuning.
  - Batasnya `max(0, F + q·√(F+1))`.
  - Untuk MA7, cara ini memberi cakupan 83,7% di paruh 2.
- Alternatif: gradient boosting dengan *quantile loss* (α = 0,1 dan 0,9).
- Cek cakupan di paruh 2 (target 75–90%). Rentang yang terlalu sempit lebih berbahaya daripada yang terlalu lebar, karena pemilik akan merasa pasti padahal tidak.

## 5. Rekayasa: hindari jebakan produksi

- **Satu modul fitur** untuk pelatihan dan inferensi. Fitur harus bisa dihitung **hanya dari isi request** (histori harian + metadata). Karena itu, fitur konteks toko dan harga tidak tersedia di produksi tanpa mengubah kontrak.
- **Histori pendek:**
  - produk dengan histori < 28 hari atau terjual < 4 hari dalam 28 hari → `ma7_fallback`, dengan `INSUFFICIENT_HISTORY` di `warnings`;
  - produk yang belum pernah terjual → prediksi 0, dengan rentang dari kelompok jarang.
- **Gunakan `product_id`, bukan nama.** 1.275 produk hanya punya 740 nama unik.
- **Cold start HF Spaces:** muat model saat startup, sediakan `/health`, dan jaga dependensi tetap kecil (numpy cukup untuk TSB). Ukur waktu inferensi setelah warm (K7 ≤ 10 detik).
- **Reprodusibilitas:** seed tetap, versi pustaka dikunci, `model_tag` = `<metode>-v<n>-<yyyymmdd>` (≤ 50 karakter, masuk `sales_predictions.model_tag`).
- **Pembulatan:** kirim 2 desimal. Dasbor yang membulatkan ke unit untuk tampilan.

## 6. Disiplin evaluasi

- **Jangan tuning dengan test.** Bukalah sekali, setelah model final dipilih, lalu laporkan apa adanya walaupun hasilnya lebih buruk dari valid.
- Laporkan **semua kandidat**, termasuk yang ditolak, beserta keluaran `evaluate.py` (lebih mudah dipertanggungjawabkan di sidang capstone).
- "Tidak bias" = tidak ada kesalahan sistematis per kelompok produk (laris/sedang/jarang) dan kategori. Model tidak memakai data orang, jadi bias demografis tidak relevan. Sebutkan ini secara eksplisit di model card.

## 7. Setelah go-live

- Retrain mingguan. Inferensi harian pukul 05:00 WITA oleh Edge Function.
- Setelah **8 minggu data produksi**:
  - evaluasi ulang semua kriteria, kalibrasi ulang q interval, dan uji ulang fitur kalender (pola toko nyata kemungkinan berbeda);
  - pertimbangkan kembali kelompok laris/sedang/jarang.
- Pantau drift sederhana: WAPE mingguan model vs MA7. Bila model kalah 2 minggu berturut-turut, kembali ke MA7 dan selidiki.
