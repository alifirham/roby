# Panduan: Claude Project + MT5 phone

## 1. Cipta project (sekali sahaja)
1. Dalam app Claude: Projects → Create project → nama "Trading XAUUSD".
2. Buka project → "Instructions" (arahan) → tampal semua isi `ARAHAN_PROJEK.md`.
3. (Pilihan) Knowledge: muat naik `trading/README.md` supaya Claude tahu keputusan backtest.

## 2. Susun carta MT5 phone (sekali sahaja)
Semua di carta XAUUSD:
- **D1:** tekan ikon f (indicator) → Moving Average → Period 200, Method Exponential, Apply to Close.
- **H4:** indicator → ATR → Period 14. Zoom supaya ~60 candle kelihatan.
- **M15:** tiada indicator perlu. Zoom supaya ~40 candle kelihatan.
Tip: pusing phone ke landscape untuk lebih banyak candle dalam satu gambar.

## 3. Bila nak semak
- Semak sejurus selepas candle H4 tutup. Tengok jam candle di carta; broker biasanya GMT+2/+3, jadi candle H4 tutup lebih kurang 2, 6, 10 pagi dan 2, 6, 10 malam waktu Malaysia.
- Untuk sesi US: semak sekitar 10 malam, 2 pagi, dan sebelum tidur.
- Ambil screenshot D1, H4, M15 → hantar ketiga-tiga dalam satu mesej. Contoh: "Baki 1000 USC. Ada entry?"

## 4. Jangkaan
- Purata ~0.75 setup seminggu untuk kedua-dua teknik. Kebanyakan semakan memang akan jawab TIADA SETUP. Itu normal.
- Claude baca nombor dari gambar, jadi ada ralat kecil. EA MT5 lebih tepat, tapi perlukan PC/VPS.
