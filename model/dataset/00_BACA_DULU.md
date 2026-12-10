# Paket Model Sentra-Kas v1: BACA DULU

**Dari:** data scientist (pemilik keputusan target dan metrik)
**Untuk:** AI engineer (pemilik keputusan arsitektur dan cara membangun model)
**Tenggat model siap:** ± **27 November 2026**
**Proyek:** Sentra-Kas, POS + dasbor analitik untuk Bugis Petshop (UMKM)

> ⚠️ **Dataset ini SINTETIS.** UMKM hanya memberi skema dan 5 baris awal. Gunakan untuk membangun dan menguji
> pipeline model. Jangan simpulkan perilaku pelanggan nyata dari dataset ini. Polanya (tren naik-turun 4×,
> transaksi rata 24 jam, outlier besar) adalah artefak generator. Detail ada di `01_informasi_data/DATA_CARD.md`.

## Isi paket

| Folder | Isi | Baca bila… |
|---|---|---|
| `01_informasi_data/` | `DATA_CARD.md` (asal data, aturan, kualitas), `katalog_produk.csv`, `referensi/` (spesifikasi lengkap, rekomendasi visualisasi, notebook analisis) | Perlu memahami data |
| `02_brief_model/` | **Brief Model A** (wajib) dan **Model B** (opsional): tujuan, label, input, output, metrik, kriteria lulus, `kontrak_api/` (contoh JSON + JSON Schema) | **Mulai di sini** |
| `03_data_siap_model/` | Tabel fitur yang sudah di-split (train/valid/test) untuk A dan B, `deret_harian/` (deret harian lengkap untuk model deret waktu seperti TSB), `backtest_spec.json` | Mulai melatih |
| `04_evaluasi/` | `evaluate.py` (rumus resmi), contoh file prediksi baseline MA7, contoh keluaran | Mengukur dan melaporkan hasil |
| `05_saran.md` | Saran metode, jebakan data, dan urutan kerja 3 hari | Merencanakan pekerjaan |

## Model yang diminta

| | Model A: prediksi unit per produk | Model B: prediksi transaksi harian toko |
|---|---|---|
| Status | **WAJIB** | OPSIONAL (menunggu keputusan penyimpanan, Q9) |
| Pertanyaan bisnis | "Berapa unit produk X akan terjual 7 hari ke depan?" untuk keputusan **restok** | "Berapa transaksi per hari minggu depan?" untuk **jadwal kasir** |
| Label | Total unit 7 hari ke depan per produk | Jumlah transaksi per hari, horizon 1–7 |
| Output | Titik + rentang 80% (bawah–atas), total 7 hari + rincian harian | Titik + rentang 80% per hari |
| Baseline yang harus dikalahkan | MA7 (total 7 hari terakhir) | MA7 (rata-rata 7 hari terakhir) |
| Kriteria lulus | K1–K7 (rolling-origin), lihat brief A | B1–B4 (split tetap), lihat brief B |

## Urutan kerja yang disarankan

1. Baca `02_brief_model/MODEL_A_prediksi_produk.md` dan `05_saran.md` (±15 menit).
2. Jalankan `python 04_evaluasi/evaluate.py a-backtest --pred 04_evaluasi/contoh_prediksi/model_a_ma7_backtest.csv`
   untuk memastikan lingkungan berjalan. Hasilnya harus sama dengan `04_evaluasi/contoh_output_ma7.txt`.
3. Bangun kandidat Model A, laporkan dengan `evaluate.py`, lalu isi template laporan di brief A bagian 9.
4. Deploy endpoint sesuai `02_brief_model/kontrak_api/`.
5. Model B hanya dikerjakan bila Model A sudah lulus dan waktu masih ada.

## Aturan main

- **Data test dibuka SEKALI**, untuk laporan akhir. Tuning hanya memakai train/valid, atau origin backtest sebelum `tuning_cutoff`.
- Selalu bandingkan dengan MA7 memakai `evaluate.py`, supaya angka tim konsisten.
- Di luar cakupan proyek: HPP, laba, margin, pajak, diskon. Data tidak memuat kolom-kolom itu, dan model tidak boleh memakainya.
- Pertanyaan tentang target, metrik, atau data ditujukan ke data scientist. Pertanyaan tentang skema atau UI ditujukan ke full stack engineer.

## Lingkungan

- Python 3.10+, `pandas`, `numpy` (cukup untuk `evaluate.py` dan TSB). `scikit-learn` dan `lightgbm` bila memakai gradient boosting.
- Semua tanggal dalam **WITA** (`Asia/Makassar`, UTC+8). Qty ditulis sebagai teks dua desimal; baca sebagai angka.
- Paket dibuat oleh `data/scripts/build_handoff_package.py` (deterministik) dari repo `sentra-kas`, branch `lukman`.
