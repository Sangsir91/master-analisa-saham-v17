# MASTER ANALISA SAHAM V1.6 — Market Overview

## Fitur baru
- Menu Market Overview.
- Ringkasan IHSG menggunakan simbol Yahoo Finance `^JKSE` (jika data tersedia).
- Market breadth berdasarkan saham Top 150 yang berhasil dianalisis: advancers, decliners, unchanged, dan coverage.
- Daftar 10 saham dengan kenaikan dan penurunan terbesar dalam universe.
- Distribusi klasifikasi tren Daily Trading.
- Distribusi sinyal Daily Trading dan Weekly Swing dalam panel terpisah.

## Prinsip dan batasan
- Breadth hanya mewakili universe Top 150, bukan seluruh saham BEI.
- IHSG diambil dari Yahoo Finance, bukan feed resmi BEI; jika unduhan gagal, panel IHSG memberi peringatan dan breadth tetap tersedia.
- Tren yang dihitung pada Market Overview adalah klasifikasi MA harian yang dipakai Daily Trading. Status sinyal Weekly Swing tetap ditampilkan terpisah; skor dan sinyal kedua strategi tidak digabung.
- Data dan tampilan bersifat EOD/contextual, bukan streaming intraday.
- Tidak mengubah formula sinyal, ranking, Entry, Stop Loss, TP, atau risk framework pada Daily Trading dan Weekly Swing.

## Validasi yang dilakukan
- `python -m py_compile` berhasil.
- Pemeriksaan sintaks dan struktur perubahan berhasil.
- Belum dilakukan scan live Yahoo Finance atau uji UI Streamlit pada komputer pengguna.
