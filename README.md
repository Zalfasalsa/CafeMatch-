# CafeMatch — Streamlit

Aplikasi rekomendasi kafe di Pontianak.

## Menjalankan di komputer

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy ke Streamlit Community Cloud

1. Push seluruh isi folder ini ke repository GitHub.
2. Buka Streamlit Community Cloud dan pilih repository.
3. Pilih branch `main` dan file utama `app.py`.
4. Deploy.

Database SQLite dibuat otomatis dari data awal `database.py` saat aplikasi pertama dijalankan.
**Catatan:** penyimpanan SQLite lokal pada hosting gratis dapat bersifat sementara dan tidak cocok
untuk menyimpan data pengguna jangka panjang. Untuk penggunaan nyata, pindahkan database ke
layanan database persisten.

Sebagian informasi fasilitas, harga, jam buka, dan menu kafe merupakan perkiraan sesuai catatan
di file sumber. Verifikasi informasi sebelum digunakan sebagai informasi resmi.
