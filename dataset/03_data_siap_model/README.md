# Dataset model Sentra-Kas (untuk AI engineer)

Dibuat oleh `data/scripts/build_model_datasets.py` dari `data/processed/`. Deterministik.
Spesifikasi lengkap: `docs/spesifikasi-analitik.md` bagian 3.

> **Data SINTETIS.** Pola (tren U terbalik, jam rata 24 jam, outlier) bukan perilaku toko nyata.
> Gunakan untuk membangun & menguji pipeline model, bukan untuk menyimpulkan perilaku pelanggan.

Rentang dipakai: 2025-10-29 s/d 2026-10-05 (342 hari; hari pertama/terakhir data dibuang).

| Split | Tanggal label |
|---|---|
| train | 2025-10-29 s/d 2026-07-13 |
| valid | 2026-07-14 s/d 2026-08-24 |
| test | 2026-08-25 s/d 2026-10-05 |

Aturan pakai:
1. Tuning/seleksi model hanya dengan train + valid. **Buka test sekali** untuk laporan akhir.
2. Setelah tuning, boleh latih ulang di train+valid lalu evaluasi di test.
3. Bandingkan selalu dengan baseline MA7 (`qty_7d` untuk A, `trx_mean_7d` untuk B) dan kriteria lulus K1–K7 di spesifikasi.
4. Periode test jatuh di fase tren turun (Sep 2026): error test diperkirakan lebih tinggi dari valid.

| Model | Baris train/valid/test | Fitur teratas (permutation importance, valid) |
|---|---|---|
| A — unit per produk, total 7 hari | 35676/7650/7650 | qty_28d, trx_count_28d, sale_days_28d, qty_prev_7d, sale_days_frac_56d |
| B — transaksi harian toko | 1393/294/294 | h, trx_mean_7d, trx_std_7d, slope_28d, trx_t |

Detail per model: `<model>/features.md`, `feature_importance.csv`, `feature_group_importance.csv`, `split.json`.
