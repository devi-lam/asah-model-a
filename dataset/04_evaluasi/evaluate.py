#!/usr/bin/env python3
"""
Evaluasi resmi prediksi Sentra-Kas (rumus sama untuk semua anggota tim).

Butuh: Python 3.10+, pandas, numpy. Jalankan dari folder paket (hasil ekstrak zip).

Mode:
  a-backtest  Model A, rolling-origin seluruh periode  -> kriteria RESMI K1-K6
              python 04_evaluasi/evaluate.py a-backtest --pred prediksi_backtest.csv
  a-split     Model A, split tetap (valid untuk tuning, test SEKALI untuk laporan akhir)
              python 04_evaluasi/evaluate.py a-split --split valid --pred prediksi_valid.csv
  b-split     Model B, split tetap
              python 04_evaluasi/evaluate.py b-split --split valid --pred prediksi_b_valid.csv

Format file prediksi (CSV, header wajib):
  Model A : as_of_date, product_id, pred [, lower, upper]   pred = total unit 7 hari setelah as_of_date
  Model B : as_of_date, target_date, pred [, lower, upper]  pred = jumlah transaksi pada target_date
  lower/upper opsional: batas rentang 80% (untuk cek cakupan K5).

Definisi:
  WAPE  = sum|pred - aktual| / sum|aktual| x 100
  bias% = (sum pred - sum aktual) / sum aktual x 100   (positif = over-forecast)
  MA7   = baseline wajib: Model A qty 7 hari terakhir; Model B rata-rata trx 7 hari terakhir
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT_DEFAULT = Path(__file__).resolve().parents[1]
GROUPS = ["laris", "sedang", "jarang"]
TOL = 0.01  # toleransi poin WAPE (selisih pembulatan 2 desimal)
BIAS_LIMIT = {"laris": 10.0, "sedang": 10.0, "jarang": 20.0}


# ------------------------------------------------------------------ metrik
def wape(y, f) -> float:
    y, f = np.asarray(y, float), np.asarray(f, float)
    s = np.abs(y).sum()
    return float(100 * np.abs(f - y).sum() / s) if s else float("nan")


def bias(y, f) -> float:
    y, f = np.asarray(y, float), np.asarray(f, float)
    s = y.sum()
    return float(100 * (f.sum() - s) / s) if s else float("nan")


def coverage(y, lo, hi) -> float:
    y, lo, hi = (np.asarray(v, float) for v in (y, lo, hi))
    return float(100 * ((y >= lo) & (y <= hi)).mean())


def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])


def read_pred(path: Path, keys: list[str]) -> pd.DataFrame:
    p = read_csv(path)
    need = keys + ["pred"]
    miss = [c for c in need if c not in p.columns]
    if miss:
        sys.exit(f"File prediksi kekurangan kolom: {miss}. Wajib: {need} (+ opsional lower, upper)")
    if p.duplicated(keys).any():
        sys.exit(f"File prediksi punya {int(p.duplicated(keys).sum())} baris kunci ganda ({keys})")
    for c in ["pred", "lower", "upper"]:
        if c in p:
            p[c] = pd.to_numeric(p[c], errors="raise")
            if not np.isfinite(p[c]).all():
                sys.exit(f"Kolom {c} berisi NaN/inf")
    if (p["pred"] < 0).any():
        sys.exit("pred tidak boleh negatif")
    if "lower" in p and "upper" in p and not ((p.lower <= p.pred + 1e-9) & (p.pred <= p.upper + 1e-9)).all():
        sys.exit("Wajib lower <= pred <= upper")
    return p


def join(truth: pd.DataFrame, pred: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    m = truth.merge(pred, on=keys, how="left", indicator=True)
    missing = int((m["_merge"] == "left_only").sum())
    if missing:
        sys.exit(f"{missing} baris aktual tidak punya prediksi (kunci {keys}). Prediksi harus lengkap.")
    extra = len(pred) - (len(m) - missing)
    if extra > 0:
        print(f"Peringatan: {extra} baris prediksi tidak dipakai (tidak ada di data aktual).")
    return m.drop(columns="_merge")


# ------------------------------------------------------------------ laporan
class Report:
    def __init__(self, title: str):
        self.lines = [title, "=" * len(title)]
        self.checks: list[tuple[str, bool | None, str]] = []

    def add(self, s: str = ""):
        self.lines.append(s)

    def check(self, code: str, ok: bool | None, detail: str):
        self.checks.append((code, ok, detail))

    def text(self) -> str:
        out = list(self.lines) + ["", "Kriteria:"]
        for code, ok, detail in self.checks:
            tag = "LULUS" if ok else ("GAGAL" if ok is not None else "INFO ")
            out.append(f"  [{tag}] {code}: {detail}")
        if self.checks:
            graded = [ok for _, ok, _ in self.checks if ok is not None]
            out.append("")
            out.append(f"HASIL: {'SEMUA KRITERIA LULUS' if graded and all(graded) else 'ADA KRITERIA GAGAL'} "
                       f"({sum(graded)}/{len(graded)} lulus)")
        return "\n".join(out) + "\n"

    def as_dict(self) -> dict:
        return {"checks": [{"code": c, "lulus": ok, "detail": d} for c, ok, d in self.checks]}


def strata_table(r: Report, m: pd.DataFrame, col: str, values: list[str]) -> dict:
    r.add(f"\nPer {col}:")
    r.add(f"  {'strata':<10}{'baris':>8}{'WAPE model':>12}{'WAPE MA7':>10}{'bias model':>12}{'bias MA7':>10}")
    out = {}
    for v in values:
        s = m[m[col] == v]
        if s.empty:
            continue
        out[v] = dict(wape=wape(s.y, s.pred), wape_ma7=wape(s.y, s.base), bias=bias(s.y, s.pred), bias_ma7=bias(s.y, s.base))
        o = out[v]
        r.add(f"  {v:<10}{len(s):>8}{o['wape']:>11.2f}%{o['wape_ma7']:>9.2f}%{o['bias']:>+11.2f}%{o['bias_ma7']:>+9.2f}%")
    return out


def model_a_report(m: pd.DataFrame, title: str, official: bool, second_half: pd.Series | None = None) -> Report:
    r = Report(title)
    w, wb = wape(m.y, m.pred), wape(m.y, m.base)
    b = bias(m.y, m.pred)
    r.add(f"Baris dievaluasi: {len(m)} | origin: {m.as_of_date.nunique()} ({m.as_of_date.min()} s/d {m.as_of_date.max()})")
    r.add(f"WAPE model {w:.2f}% | WAPE MA7 {wb:.2f}% | perbaikan {100 * (1 - w / wb) + 0.0:+.1f}% | "
          f"bias model {b:+.2f}% | bias MA7 {bias(m.y, m.base):+.2f}% | MAE {np.abs(m.pred - m.y).mean():.3f} unit")
    grp = strata_table(r, m, "demand_group", GROUPS)
    cat = strata_table(r, m, "category", sorted(m.category.dropna().unique()))

    if official:
        r.check("K1", w <= 0.85 * wb, f"WAPE {w:.2f}% <= 0,85 x MA7 ({0.85 * wb:.2f}%)")
    else:
        r.check("K1 (acuan)", None, f"perbaikan vs MA7 {100 * (1 - w / wb):+.1f}%; K1 resmi dinilai di mode a-backtest")
        r.check("Laporan akhir", w <= wb + TOL, f"WAPE model {w:.2f}% tidak lebih buruk dari MA7 {wb:.2f}%")
    worse = [k for k, v in {**grp, **cat}.items() if v["wape"] > v["wape_ma7"] + TOL]
    r.check("K2", not worse, "tidak ada strata lebih buruk dari MA7" if not worse else f"lebih buruk dari MA7 di: {worse}")
    r.check("K3", abs(b) <= 5, f"|bias| {abs(b):.2f}% <= 5%")
    bad = [f"{g} {grp[g]['bias']:+.1f}%" for g in grp if abs(grp[g]["bias"]) > BIAS_LIMIT[g]]
    r.check("K4", not bad, "bias per kelompok dalam batas (laris/sedang 10%, jarang 20%)" if not bad else f"melewati batas: {bad}")
    if {"lower", "upper"} <= set(m.columns):
        sel = m if second_half is None else m[second_half]
        cov = coverage(sel.y, sel.lower, sel.upper)
        where = "paruh 2" if second_half is not None else "split ini"
        r.check("K5", 75 <= cov <= 90, f"cakupan rentang 80% di {where}: {cov:.1f}% (target 75-90%)")
    else:
        r.check("K5", False, "kolom lower/upper tidak ada")
    if second_half is not None:
        s = m[second_half]
        w2, wb2 = wape(s.y, s.pred), wape(s.y, s.base)
        r.check("K6", w2 <= wb2 + TOL, f"paruh 2: WAPE {w2:.2f}% vs MA7 {wb2:.2f}%")
        r.check("K7", None, "waktu inferensi <= 10 detik / 1.275 produk: ukur sendiri di HF Spaces")
    return r


# ------------------------------------------------------------------ mode
def a_split(root: Path, split: str, pred_path: Path) -> Report:
    t = read_csv(root / "03_data_siap_model" / "model_a_produk_7hari" / f"{split}.csv")
    t = t[["as_of_date", "product_id", "category", "demand_group", "qty_7d", "y_qty_next7"]]
    m = join(t, read_pred(pred_path, ["as_of_date", "product_id"]), ["as_of_date", "product_id"])
    m["y"], m["base"] = m.y_qty_next7.astype(float), m.qty_7d.astype(float)
    return model_a_report(m, f"Model A - split {split}", official=False)


def a_backtest(root: Path, pred_path: Path) -> Report:
    spec = json.loads((root / "03_data_siap_model" / "backtest_spec.json").read_text(encoding="utf-8"))
    s = read_csv(root / "03_data_siap_model" / "deret_harian" / "produk_harian.csv")
    kat = read_csv(root / "01_informasi_data" / "katalog_produk.csv")
    days = sorted(s.sale_date.unique())
    Q = s.pivot(index="product_id", columns="sale_date", values="qty").reindex(columns=days).astype(float)
    C = np.concatenate([np.zeros((len(Q), 1)), np.cumsum(Q.to_numpy(), axis=1)], axis=1)
    ix = {d: i for i, d in enumerate(days)}
    h = spec["model_a"]["horizon_days"]
    rows = []
    for o in spec["model_a"]["origins"]:
        t = ix[o]
        rows.append(pd.DataFrame({"as_of_date": o, "product_id": Q.index,
                                  "y": C[:, t + 1 + h] - C[:, t + 1], "base": C[:, t + 1] - C[:, max(t - 6, 0)]}))
    truth = pd.concat(rows, ignore_index=True).merge(kat[["product_id", "category", "demand_group"]], on="product_id")
    m = join(truth, read_pred(pred_path, ["as_of_date", "product_id"]), ["as_of_date", "product_id"])
    second = m.as_of_date >= spec["model_a"]["tuning_cutoff"]
    return model_a_report(m, "Model A - rolling-origin (kriteria resmi)", official=True, second_half=second)


def b_split(root: Path, split: str, pred_path: Path) -> Report:
    t = read_csv(root / "03_data_siap_model" / "model_b_trx_harian" / f"{split}.csv")
    t = t[["as_of_date", "target_date", "h", "trx_mean_7d", "y_trx"]]
    m = join(t, read_pred(pred_path, ["as_of_date", "target_date"]), ["as_of_date", "target_date"])
    m["y"], m["base"] = m.y_trx.astype(float), m.trx_mean_7d.astype(float)
    r = Report(f"Model B - split {split}")
    w, wb, b = wape(m.y, m.pred), wape(m.y, m.base), bias(m.y, m.pred)
    r.add(f"Baris: {len(m)} | WAPE model {w:.2f}% | WAPE MA7 {wb:.2f}% | perbaikan {100 * (1 - w / wb) + 0.0:+.1f}% | "
          f"bias model {b:+.2f}% | bias MA7 {bias(m.y, m.base):+.2f}%")
    r.add(f"\n  {'h':<4}{'WAPE model':>12}{'WAPE MA7':>10}")
    worse = []
    for hh in sorted(int(x) for x in m.h.astype(int).unique()):
        s = m[m.h.astype(int) == hh]
        wm, wmb = wape(s.y, s.pred), wape(s.y, s.base)
        worse += [hh] if wm > wmb + TOL else []
        r.add(f"  {hh:<4}{wm:>11.2f}%{wmb:>9.2f}%")
    r.check("B1", w <= 0.85 * wb, f"WAPE {w:.2f}% <= 0,85 x MA7 ({0.85 * wb:.2f}%)")
    r.check("B2", not worse, "tidak ada horizon lebih buruk dari MA7" if not worse else f"lebih buruk dari MA7 di h={worse}")
    r.check("B3", abs(b) <= 5, f"|bias| {abs(b):.2f}% <= 5%")
    if {"lower", "upper"} <= set(m.columns):
        cov = coverage(m.y, m.lower, m.upper)
        r.check("B4", 75 <= cov <= 90, f"cakupan rentang 80%: {cov:.1f}% (target 75-90%)")
    else:
        r.check("B4", False, "kolom lower/upper tidak ada")
    return r


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["a-backtest", "a-split", "b-split"])
    ap.add_argument("--pred", type=Path, required=True)
    ap.add_argument("--split", choices=["valid", "test"], default="valid")
    ap.add_argument("--root", type=Path, default=ROOT_DEFAULT, help="folder paket (default: induk folder skrip)")
    ap.add_argument("--json", type=Path, help="simpan hasil kriteria sebagai JSON")
    a = ap.parse_args(argv)
    if a.mode == "a-backtest":
        r = a_backtest(a.root, a.pred)
    elif a.mode == "a-split":
        r = a_split(a.root, a.split, a.pred)
    else:
        r = b_split(a.root, a.split, a.pred)
    sys.stdout.write(r.text())
    if a.json:
        a.json.write_text(json.dumps(r.as_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
