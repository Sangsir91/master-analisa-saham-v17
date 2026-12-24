# MASTER ANALISA SAHAM V1.7 — Responsive Trading Terminal

## Fokus V1.7
- Baseline mesin analisis V1.6 dipertahankan: Daily Trading dan Weekly Swing tetap terpisah.
- Penyesuaian UI responsif untuk desktop, tablet, dan handphone.
- Tema visual trading terminal profesional dengan palet navy, putih, dan hijau.
- Universe CSV dapat diletakkan di folder aplikasi atau diarahkan melalui environment variable `MASTER_UNIVERSE_PATH`.
- Siap dijadikan repository GitHub baru dan dideploy sebagai aplikasi Streamlit.

## Jalankan lokal
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Tempatkan daftar saham pada `top150_atv20_selected.csv` dengan kolom `symbol` atau `ticker`. Format ticker BEI tanpa akhiran `.JK`, misalnya `BBRI`.

## Buat repository GitHub baru
Nama repository yang disarankan: `master-analisa-saham-v17`.
1. Buat repository baru di GitHub. Jangan pilih repository lama.
2. Upload seluruh isi folder ini ke repository baru (termasuk `.streamlit/config.toml`).
3. Pastikan `top150_atv20_selected.csv` berisi universe saham milik Anda.
4. Di Streamlit Community Cloud, pilih **New app**, hubungkan repository baru, branch `main`, dan Main file path `app.py`.
5. Deploy, lalu buka URL yang sama dari desktop maupun browser handphone.

## Catatan deployment penting
- Repository dapat dibuat Private. Pastikan akun Streamlit memiliki akses ke repository tersebut.
- Akses aplikasi hasil deployment perlu diperiksa pengaturannya; jangan menganggap URL otomatis privat.
- Yahoo Finance/yfinance adalah sumber pihak ketiga, bukan feed resmi BEI. Data dapat terlambat, berubah, dibatasi, atau gagal.
- Streamlit Community Cloud bukan tempat ideal untuk menyimpan file watchlist permanen. File `master_analisa_watchlist.json` dapat hilang saat aplikasi direstart/redeploy. Untuk penggunaan multi-device yang persisten, tahap berikutnya perlu memindahkan watchlist ke database terkelola (misalnya PostgreSQL/Supabase) dan mengamankan kredensial melalui Streamlit Secrets.
- Jangan menyimpan password, token, atau credential di source code maupun repository.
- V1.7 tidak mengubah formula, sinyal, ranking, Entry, Stop Loss, TP1, atau TP2 dari V1.6.

## Keterbatasan
- Responsif berarti aplikasi dapat diakses melalui browser ponsel; ini bukan aplikasi native Android/iOS.
- Pengujian tampilan nyata di perangkat dan deployment cloud tetap harus dilakukan setelah aplikasi dipublikasikan.
- Aplikasi tidak mengirim order. Level transaksi bersifat indikatif dan perlu validasi.
