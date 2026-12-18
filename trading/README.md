# Teknik trade XAUUSD di MT5: Breakout Trend H4 + EMA200 D1

Folder ini ada 3 benda:

| Folder | Isi |
|---|---|
| `mt5/RobySDZoneMTF.mq5` | EA kedua: supply & demand H4 → pengesahan M15 + trend D1 (bahagian 12). |
| `mt5/RobyTrendBreakout.mq5` | EA MT5. **Mod signal**: hantar signal ke Telegram, anda trade sendiri. **Mod auto**: EA buka dan tutup trade sendiri, dan tetap hantar ke Telegram. |
| `backtest/` | Kod Python yang menguji 6 teknik pada data tick sebenar XAUUSD, Jan 2023 hingga Dis 2026. |
| `results/` | Keputusan: perbandingan teknik, grid parameter, senarai 106 trade, graf ekuiti. |

> **Kemas kini penting (bahagian 9):** teknik yang sama diuji pada emas 2014 hingga 2022. Hasilnya **rugi sedikit** (PF 0.95). Keuntungan besar 2023 hingga 2026 banyak datang dari emas naik kuat. Jangkaan realistik jangka panjang: ~5% hingga 10% setahun pada risiko 1%, bukan 15% hingga 20%.
>
> **Amaran jujur.** Backtest bukan jaminan. Teknik ini untung kerana emas banyak bergerak dalam trend dari 2023 hingga 2026. Jika pasaran jadi mendatar untuk tempoh lama, ia akan rugi sedikit demi sedikit (contohnya Feb hingga Nov 2026 hampir rata). Mula di akaun **demo** sekurang-kurangnya 1 hingga 2 bulan.

---

## 1. Teknik yang dipilih (peraturan penuh)

Semua dikira pada bar yang **sudah tutup**. Tiada "rasa", tiada lukis zon.

1. **Trend (carta D1):** tutup D1 semalam **di atas EMA200** → cari BUY sahaja. **Di bawah EMA200** → cari SELL sahaja.
2. **Pencetus (carta H4):** bila bar H4 tutup **di atas paras tertinggi 40 bar H4 sebelumnya** (untuk BUY), atau **di bawah paras terendah 40 bar** (untuk SELL).
3. **Masuk:** harga pasaran sebaik sahaja bar H4 baru dibuka.
4. **Stop loss:** 2 × ATR(14) H4 dari harga tutup bar signal.
5. **Take profit:** 3 × jarak SL (3R).
6. **Had masa:** tutup trade jika belum kena SL/TP selepas 15 hari.
7. **Satu trade pada satu masa.** Signal baru tidak diambil selagi trade sebelum ini belum tamat.
8. **Risiko:** 1% akaun setiap trade (lot dikira ikut jarak SL).

Kenapa teknik ini masuk akal: "time-series momentum" (harga yang sedang trend cenderung terus bergerak ke arah sama) ialah antara kesan yang paling banyak dikaji untuk komoditi dan forex. Timeframe H4 juga penting: SL besar (purata ~$40), jadi spread $0.3 hingga $0.6 hanya ~1% daripada risiko. Scalping M5 pula hilang 5% hingga 20% risiko pada spread setiap trade.

## 2. Keputusan backtest (XAUUSD, 2 Jan 2023 hingga 4 Dis 2026)

Data: tick Dukascopy (1.39 juta bar M1) dengan **spread bid/ask sebenar** + $0.10 spread tambahan + $0.05 slippage setiap sisi. Signal dikira pada TF tinggi, SL/TP disemak minit demi minit. Jika SL dan TP kena dalam minit yang sama, dikira kalah.

### Perbandingan 6 teknik (unit R: 1R = jumlah yang dirisikokan setiap trade)

| Teknik | Trade/bulan | Menang | Profit factor | Purata/trade | Jumlah | Drawdown maks |
|---|---|---|---|---|---|---|
| A. Breakout julat Asia (M5) | 12.7 | 41% | 1.02 | +0.01R | +5R | 43R |
| B. Trend + pullback RSI (M15) | 25.7 | 34% | 0.87 | −0.09R | −106R | 135R |
| C. Zon supply/demand M15, ikut trend H1 | 8.7 | 30% | 0.83 | −0.13R | −52R | 69R |
| C. Zon supply/demand M5, ikut trend H1 | 19.2 | 23% | 0.56 | −0.35R | −317R | 317R |
| D. Donchian H1 tanpa penapis | 10.1 | 28% | 1.08 | +0.06R | +26R | 38R |
| **E. Breakout trend H4 + EMA200 D1** | **2.3** | **44%** | **2.11** | **+0.61R** | **+65R** | **6R** |

Pengajaran penting: **entry zon M5/M15 (macam gaya "Zone Sultan") rugi bila diuji secara sistematik dengan kos sebenar.** Zon yang nampak cantik dalam screenshot ialah zon yang menang. Zon yang kena SL jarang di-post.

### Teknik E secara terperinci

| Tahun | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|
| Untung (R) | +9.8 | +13.7 | +30.5 | +10.8 |

- 106 trade (89 BUY, 17 SELL). BUY +59.6R, SELL +5.1R. SELL pun untung semasa emas jatuh pada 2026.
- Kalah berturut-turut paling panjang: 6. Bulan untung 30, bulan rugi 15.
- **Ujian out-of-sample:** parameter dipilih dari 2023 hingga 2024, kemudian diuji pada 2025 hingga 2026. Untung pada **100%** daripada 54 kombinasi parameter yang diuji. Bermaksud tiada "parameter ajaib". Teknik ini stabil.
- **Stress test kos:** spread +$2.00 dan slippage $0.50 → masih PF 1.86, +52R.
- **Swap belum dikira** dalam backtest. Anggaran kasar swap BUY emas (~$0.3 hingga $0.6/oz/malam × ~5 malam) ≈ 0.05R hingga 0.07R setiap trade. Purata jatuh dari +0.61R ke ~+0.55R. Masih untung, tapi semak swap broker anda.
- **Monte Carlo (5,000 susunan trade rawak):** drawdown median 7R, 95% kes ≤ 12R, 99% kes ≤ 14R.

| Risiko/trade | Pertumbuhan 4 tahun (kompaun) | Drawdown maks |
|---|---|---|
| 0.5% | ×1.38 | 3% |
| **1%** | **×1.87** | **6%** |
| 2% | ×3.37 | 11% |

Jangkaan realistik: purata **2 signal sebulan**, ~**+15% hingga 20% setahun pada risiko 1%**, dengan tempoh berbulan-bulan yang rata. Bukan teknik "kaya cepat". Teknik ini untuk akaun yang tahan lama.

![ekuiti](results/ekuiti.png)

## 3. Saiz akaun: baca bahagian ini dulu

Untuk XAUUSD, 0.01 lot = 1 oz, jadi setiap $1 pergerakan = $1 untung/rugi. SL teknik ini besar:

| | Jarak SL | Rugi jika kena SL pada 0.01 lot |
|---|---|---|
| Median 2023 hingga 2026 | ~$28 | ~$28 |
| Hujung 2026 (volatiliti tinggi) | $55 hingga $87 | $55 hingga $87 |

Maksudnya, untuk risiko 1% dengan lot minimum 0.01, anda perlu akaun ~**$3,000 hingga $8,000**. Dengan akaun ~$800, satu SL boleh makan 7% hingga 11% akaun. **Itu terlalu tinggi.**

Pilihan:
- **Akaun cent** (contohnya Exness Standard Cent): 0.01 lot = 0.01 oz. Akaun $800 jadi 80,000 USC, dan risiko 1% boleh dikira dengan tepat. **Disyorkan untuk mula.**
- Broker yang benarkan lot 0.001.
- EA ada perlindungan `InpMaxRiskAtMinLot` (lalai 3%): jika lot minimum melebihi risiko ini, EA **tidak masuk** dan beritahu di Telegram.

## 4. Pasang platform signal (Telegram) + EA

### a. Bot Telegram (5 minit)
1. Di Telegram, buka **@BotFather** → `/newbot` → beri nama → salin **token** (`123456:ABC...`).
2. Pilih ke mana signal dihantar:
   - **Ke diri sendiri:** hantar apa-apa mesej kepada bot anda. Kemudian buka `https://api.telegram.org/bot<TOKEN>/getUpdates` di browser. Salin nombor `"chat":{"id":...}`.
   - **Ke channel (contohnya channel VIP):** tambah bot sebagai **admin** channel. Chat ID = `@namachannel`, atau ID nombor yang bermula `-100...` untuk channel private.

### b. MT5 (Windows / VPS)
1. MT5 → **File → Open Data Folder** → `MQL5/Experts/` → salin `RobyTrendBreakout.mq5` ke situ.
2. Buka **MetaEditor** (F4) → buka fail → **Compile** (F7). Mesti 0 error. *(Fail ini belum dicompile oleh saya kerana tiada MetaEditor di sini. Jika ada error, hantar mesej error kepada saya.)*
3. MT5 → **Tools → Options → Expert Advisors** → tanda **Allow WebRequest for listed URL** → tambah `https://api.telegram.org`.
4. Buka carta **XAUUSD** (mana-mana TF, EA guna H4 dan D1 sendiri) → seret EA ke carta.
5. Tab **Inputs**:
   - `Mod` = **Signal sahaja** (mula di sini) atau **Auto trade**.
   - `Token bot` dan `Chat ID` dari langkah a.
   - Biarkan bahagian "Teknik" pada nilai lalai.
6. Tab **Common** → tanda **Allow Algo Trading**. Butang **Algo Trading** di toolbar mesti hijau.
7. Anda akan terima mesej "aktif" di Telegram. Panel di carta tunjuk trend D1 dan paras breakout semasa.

Mesej signal kelihatan begini:
```
Roby Trend H4 | SIGNAL BUY XAUUSD
Masuk (market): ~4012.35
SL: 3955.10  (57.25)
TP: 4184.10  (171.75, 3.0R)
Sebab: tutup PERIOD_H4 atas tertinggi 3998.20 40 bar; trend PERIOD_D1 NAIK: harga > EMA200
Risiko cadangan: 1.0% akaun. Tutup sendiri jika belum kena dalam 15 hari.
```
Bila trade tamat, mesej `DITUTUP (kena TP / kena SL / had masa)` dihantar dengan keputusan dalam R.

### c. Auto trade 24/5
EA hanya jalan selagi MT5 terbuka. Untuk auto trade, guna **VPS** (MQL5 VPS terus dari MT5 ~USD 10/bulan, atau VPS Windows broker). Telefon MT5 **tidak boleh** jalankan EA.

## 5. Sahkan sendiri di MT5 Strategy Tester (wajib sebelum duit sebenar)
1. **View → Strategy Tester** → Expert: `RobyTrendBreakout` → Symbol: XAUUSD broker anda → Model: **Every tick based on real ticks** → Tarikh: 2023.01.01 hingga hari ini.
2. Inputs: `Mod` = **Auto trade** (mod signal tidak buka trade dalam tester).
3. Bandingkan dengan jadual di atas. Angka tidak akan sama 100% (waktu server D1 broker, spread, swap), tapi corak sepatutnya serupa: ~100 trade, PF > 1.5.
4. **Swap:** trade dipegang median ~4 hari (kalah ~2 hari, menang ~7 hari, maksimum 15 hari). Swap BUY emas biasanya negatif. Semak nilai swap broker anda, atau guna akaun swap-free.

## 6. Pelan cadangan
1. Minggu 1: Strategy Tester + EA mod **signal** di akaun demo.
2. Bulan 1 hingga 2: mod **auto** di akaun demo/cent. Pastikan setiap mesej Telegram sepadan dengan trade.
3. Selepas itu: akaun sebenar, risiko **0.5% hingga 1%**. Jangan naikkan risiko selepas beberapa kali menang.
4. Lebih banyak signal: pasang EA yang sama pada pair lain (EURUSD, GBPJPY, XAGUSD, US30, NAS100), **satu carta setiap simbol, magic number berbeza**. Backtest setiap simbol di Strategy Tester dulu. Kod saya hanya diuji pada emas.

## 7. Ulang backtest
```bash
cd trading/backtest
pip install pandas numpy matplotlib
./fetch_data.sh 2023 2024 2025 2026     # ~1.5 GB muat turun, hasil ~85 MB CSV M1
python3 run_all.py                     # ~2 minit, tulis ke ../results/
```
Fail utama: `bt.py` (enjin simulasi M1 + kos), `strats.py` (6 teknik; `trend_breakout` = teknik yang dipilih).

## 8. Kajian news (NFP, CPI, FOMC dan lain-lain)

Kalendar: ForexFactory, news USD high-impact, Jan 2023 hingga Jan 2026 (kod: `backtest/news.py`, `backtest/run_news.py`, hasil dalam `results/news_grid.csv`). Masa news disemak dengan data harga: emas bergerak purata $13 dalam minit pertama NFP/CPI, dan spread naik 2×.

4 cara diuji, 132 kombinasi (arah ikut kejutan Actual vs Forecast, ikut momentum awal, breakout julat awal, lawan lonjakan):

| Cara | Keputusan |
|---|---|
| Ikut kejutan data (USD kuat → SELL emas) | Rugi (−0.08R hingga −0.24R setiap trade) |
| Ikut momentum minit awal | Rugi |
| Lawan lonjakan (fade) | Rugi |
| Breakout julat 15 minit pertama, NFP/CPI/FOMC sahaja | Untung tipis, +0.21R, 81 trade, **tidak signifikan** (t = 1.86) |

Hanya 4% konfigurasi untung pada kedua-dua tempoh IS dan OOS. Itu lebih kurang sama dengan nasib.

Untuk breakout news yang untung tipis tu:
- Kelebihannya makin hilang: +8.6R (2023), +5.1R (2024), +1.5R (2025).
- Kalau spread broker masa news +$2, untungnya jadi hampir sifar.

### Ujian tambahan: drift jam/hari (`backtest/news_drift.py`)
- **BUY 24 jam sebelum FOMC/CPI:** positif sedikit (t ≈ 1.7, 25 hingga 35 sampel). Tidak signifikan.
- **Ikut kejutan data, pegang 3 hingga 5 hari:** RUGI (t −2.6). Bermaksud pasaran cenderung *berbalik* selepas reaksi pertama, walaupun selepas kesan trend naik emas dibuang. Tapi kesannya makin kecil setiap tahun (−0.34 → −0.13 → −0.06 ATR), dan tempoh pegangan bertindih. Belum cukup untuk dijadikan signal. Boleh dipantau.
- **Ikut/lawan reaksi 4 jam pertama, pegang 1 hingga 5 hari:** tiada kelebihan.

Kesimpulan: **tiada teknik news yang cukup kukuh untuk dijadikan signal.** News juga tidak perlu jadi penapis untuk teknik H4. Trade H4 yang berlaku selepas NFP/CPI/FOMC purata +0.90R, berbanding +0.75R untuk trade lain.

## 9. Pelbagai simbol (`backtest/multi.py`)

Teknik dan parameter yang **sama** (tiada ubah suai) diuji pada data MT5 export H1/H4 (repo GitHub SoberCTrader). Data ni tiada spread, jadi spread biasa broker digunakan. Semakan kaedah: emas 2023 hingga 2026 dengan bar H1 = 64.3R, berbanding 64.7R dengan M1.

| Simbol | Tempoh | Trade | PF | Jumlah | Catatan |
|---|---|---|---|---|---|
| XAUUSD | 2014 hingga 2026 | 308 | 1.25 | +51R | **2014 hingga 2022: −8R (PF 0.95).** Untung datang dari 2020 dan 2023 hingga 2026 |
| XAGUSD | 2019 hingga 2026 | 197 | 1.22 | +29R | Rugi 2020 hingga 2023, untung 2024 hingga 2026 |
| NAS100 | 2019 hingga 2026 | 190 | 1.38 | +46R | Paling konsisten: untung 2020 hingga 2024, rata 2025 hingga 2026 |
| GBPJPY | 2019 hingga 2026 | 182 | 0.98 | −3R | Tiada kelebihan |
| EURJPY | 2019 hingga 2026 | 186 | 0.85 | −21R | Rugi |
| GBPUSD | 2019 hingga 2026 | 192 | 0.89 | −16R | Rugi |

Gabungan portfolio, Jun 2019 hingga Nov 2026, kompaun, risiko setiap trade:

| Gabungan | Trade/minggu | Risiko 0.5%: untung setahun / DD | Risiko 1%: untung setahun / DD |
|---|---|---|---|
| XAUUSD sahaja | 0.5 | 4.5% / 8% | 9.0% / 16% |
| **XAUUSD + NAS100** | **1.0** | **7.4% / 9%** | **14.8% / 17%** |
| XAUUSD + XAGUSD + NAS100 | 1.5 | 9.0% / 12% | 17.8% / 23% |
| Semua 6 simbol | 2.9 | 5.4% / 17% | 9.4% / 32% |
| 3 pair forex sahaja | 1.4 | −3.2% / 24% | −6.9% / 43% |

Pengajaran:
- Teknik breakout trend ni **tak sesuai untuk pair forex** (2019 hingga 2026).
- Emas dan NAS100 hampir tiada korelasi (0.00). Bila digabungkan, signal jadi 2× ganda tapi drawdown naik sedikit sahaja.
- **Hati-hati:** XAU/XAG/NAS dipilih selepas melihat hasil, dan ketiga-tiganya dalam trend naik kuat 2019 hingga 2026. Jika pasaran mendatar, hasilnya akan lebih rendah, seperti emas 2014 hingga 2022.
- Cara pasang: buka carta NAS100 (nama mungkin USTEC / US100 / NAS100 ikut broker), seret EA yang sama, guna **magic number berbeza**. Tiada perubahan kod diperlukan, kerana lot dikira ikut nilai simbol.

## 10. Supply & demand multi-timeframe (`backtest/sd_mtf.py`)

Zon diambil dari HTF. Entry di LTF.
- **Zon:** candle base sebelum candle impuls. Badan impuls ≥ k × ATR, dan tutup di luar julat base. Sentuhan pertama sahaja. Zon batal jika harga tutup melepasi distal.
- **Limit:** limit order di proksimal, SL di distal.
- **Confirm:** harga sentuh zon, kemudian LTF tutup melepasi tertinggi/terendah N bar (BOS). SL = hujung sejak sentuhan.

Emas, Jan 2023 hingga Dis 2026, M1, kos sebenar. Median purata/trade:

| Kombinasi | Tanpa penapis trend | Dengan EMA200 D1 |
|---|---|---|
| D1 → limit | −0.19R | −0.24R |
| H4 → limit | −0.29R | −0.19R |
| H1 → M5 confirm | −0.13R | +0.18R |
| D1 → M15 confirm | +0.16R | (terlalu sedikit trade) |
| **H4 → M15 confirm** | +0.22R | **+0.37R** |

Ujian kestabilan, **H4 zon → M15 BOS + EMA200 D1** (72 kombinasi k, RR, BOS, buffer, tetingkap):
- 100% untung keseluruhan, 96% untung pada kedua-dua tempoh IS (2023 hingga 2024) dan OOS (2025 hingga 2026).
- Set tengah (k = 1.5, BOS 8 bar, RR 3, buffer 0.1 ATR): **48 trade (~1 sebulan), menang 40%, PF 1.56, +0.36R/trade, +17R, DD 7R.**
- Ikut tahun: 2023 +9.1R, 2024 +1.8R, 2025 +0.6R, 2026 +5.9R.
- Tahan kos: dengan spread +$1, PF masih 1.43.
- **Tapi:** sampel kecil (t = 1.36, belum signifikan). 20/48 trade berlaku semasa trade breakout H4 terbuka, jadi tidak sepenuhnya bebas.

Kesimpulan: entry zon **set and forget rugi**. Zon HTF + pengesahan LTF + ikut trend D1 **positif dan stabil**, tapi belum terbukti. Sesuai sebagai signal kedua di akaun demo, bukan pengganti teknik utama.

## 11. SnR multi-timeframe + simulasi akaun cent (`backtest/snr_mtf.py`, `backtest/cent_account_mc.py`)

**SnR MTF.** Paras = swing high/low H1/H4/D1, sentuhan pertama, BOS M15, dengan atau tanpa trend D1. Diuji 104 kombinasi: **hanya 6% untung**. Set tengah (H4, fractal 3, RR 3, trend): 230 trade, PF 0.87, −22R. **Tidak digunakan.**

**Akaun cent 1000 USC (deposit $10), Monte Carlo 12 bulan, 10,000 kali (blok bulanan):**
- Di akaun cent, 0.01 lot XAUUSD = 1 USC setiap $1 pergerakan. Dengan SL emas sekarang ~$70, satu trade 0.01 lot = **~7% akaun**. Lot tak boleh lebih kecil, jadi "risiko 5%" tak boleh dikawal tepat sehingga akaun ~1,400 USC.

| Senario (risiko ~7%/trade) | Median sebulan | Median selepas 1 tahun | Peluang jatuh separuh | Peluang hangus |
|---|---|---|---|---|
| Breakout + S/D, pasaran trend (2023 hingga 2026) | ~$1.60 | ~$30 | 3% | ~0% |
| Breakout, pasaran mendatar (2014 hingga 2022) | −$0.34 | ~$8 | 25% | ~0% |
| Breakout + S/D + SnR | ~$0.51 | ~$8 | 56% | **28%** |

## 12. EA kedua: `mt5/RobySDZoneMTF.mq5` (supply & demand H4 → M15)

Peraturan sama dengan `backtest/sd_mtf.py` (set tengah dalam bahagian 10):
1. **Zon H4:** candle impuls badan ≥ 1.5 × ATR(14) dan tutup melepasi julat candle sebelumnya (base). Demand = low base hingga badan atas base. Supply sebaliknya. Zon hidup 60 bar H4 (~10 hari), sentuhan pertama sahaja.
2. **Trend D1:** demand hanya bila tutup D1 semalam > EMA200, supply hanya bila < EMA200.
3. **Pengesahan M15:** selepas harga sentuh zon, dalam masa 24 jam, M15 tutup melepasi tertinggi 8 bar sebelumnya (BOS). Masuk market pada bar seterusnya. Zon batal jika M15 tutup melepasi distal.
4. **SL** = hujung harga sejak sentuh ± 0.1 ATR. **TP** = 3R. Tutup selepas 120 jam.

Ciri-ciri:
- Zon dilukis di carta (hijau = demand, merah = supply). Panel tunjuk zon aktif dan zon yang sedang tunggu BOS.
- Bila EA dimulakan semula, zon dibina semula dari sejarah. Posisi EA yang sedia terbuka diambil semula.
- Mod signal / auto, Telegram, had trade serentak (`InpMaxOpen`, lalai 3), penapis spread.
- Lalai untuk akaun cent kecil: `InpRiskPercent` = 5, `InpMaxRiskAtMinLot` = 10. **Untuk EA breakout (`RobyTrendBreakout`), tukar `InpMaxRiskAtMinLot` ke 10 juga.** Jika tidak, EA itu langkau trade kerana 0.01 lot sudah > 3% akaun 1000 USC.
- Pasang **kedua-dua EA pada carta XAUUSD berasingan** (atau carta yang sama dalam dua tetingkap). Magic number sudah berbeza (240417 dan 240418).
- Dalam Strategy Tester: pilih mod Auto trade, model "Every tick based on real ticks", dan tempoh 2023 hingga sekarang. Sasaran ~1 trade sebulan, PF sekitar 1.3 hingga 1.6.

## 13. Signal sahaja (trade manual)

Gabungan breakout + S/D: **0.75 signal seminggu** (~3 sebulan). Dalam 205 minggu: 89 minggu tiada signal, 83 minggu 1 signal, 28 minggu 2 signal, 5 minggu 3 signal.

**Separuh signal (77/154) keluar antara 00:00 hingga 07:00 waktu Malaysia**, iaitu sesi New York. Signal waktu ini memberi 58R daripada 82R. Jika semua signal malam dibuang, untung jatuh ke 24R.

Tapi trade H4 bergerak perlahan. Ujian **masuk lewat pada 07:00 pagi** (SL/TP sama, hanya jika harga belum lari > 0.5R dari harga signal, dan trade belum tamat):
- 73/77 signal malam masih boleh diambil.
- Hasil 57.0R, berbanding 58.2R jika masuk tepat.
- **Jumlah manual: 80.9R, berbanding 82.0R auto.** Hampir tiada beza.

Sebab itu mesej signal kini ada baris "Masih boleh masuk selagi harga belum melepasi X".

Pertumbuhan (Jan 2023 hingga Dis 2026, kompaun, pasaran trend emas):

| Risiko/trade | Setahun | Sebulan | DD maks |
|---|---|---|---|
| 1% | ~22% | ~1.7% | 8% |
| 2% | ~47% | ~3.3% | 15% |
| 5% | ~135% | ~7.4% | 35% |

Dalam pasaran mendatar (seperti emas 2014 hingga 2022), jangkakan hampir 0% atau rugi sedikit.

## 14. Scalping (`backtest/scalp.py`, `run_scalp.py`, `run_scalp2.py`)

Sasaran: 3 hingga 5 setup sehari. 7 keluarga, 87+ konfigurasi, emas M1 2023 hingga 2026 dengan spread sebenar:
- Opening range breakout London/NY (ikut DST)
- Pullback EMA20 ikut trend H1
- RSI(2) mean reversion ikut trend
- Bollinger fade sesi Asia/malam
- Breakout Donchian M5
- Candle momentum
- Breakout/fade high/low semalam

**Keputusan: 0 daripada 87 konfigurasi untung.** Kos spread ≈ 0.10R hingga 0.18R setiap trade.

Kelebihan SEBELUM kos (purata R/trade):

| Teknik | Setup/hari | Tanpa kos | ECN (spread ~$0.15) | Akaun biasa |
|---|---|---|---|---|
| EMA pullback M5 | 3.4 | +0.02 | −0.06 | −0.20 |
| RSI2 M5 | 5.9 | −0.02 | −0.08 | −0.20 |
| BB fade Asia M5 | 5.4 | −0.02 | −0.10 | −0.25 |
| Breakout M5 | 2.2 | +0.01 | −0.05 | −0.17 |
| EMA pullback M15 | 1.4 | +0.04 | −0.01 | −0.10 |
| Breakout M15 | 1.0 | +0.05 | −0.00 | −0.07 |
| ORB NY 30 minit | 0.8 | +0.00 | −0.02 | −0.06 |

Kesimpulan:
- Pada M5, pergerakan emas hampir rawak. Kelebihan sebelum kos ≈ 0, jadi spread menjadikan semua teknik rugi.
- Kelebihan trend mula muncul pada M15 dan menjadi jelas pada H4. Sebab itu teknik H4 berfungsi.
- **Tiada teknik scalping 3 hingga 5 setup/hari yang lulus ujian.**

## 15. Teknik yang menjadi, pada timeframe kecil (`backtest/scale_down.py`)

Parameter sama (40 bar, SL 2 ATR, TP 3R, EMA200; zon k = 1.5, BOS 8, RR 3). Hanya timeframe diubah.

| Teknik A (breakout) | Setup/hari | Purata/trade | 2023 hingga 2024 | 2025 hingga 2026 | Kos/trade |
|---|---|---|---|---|---|
| **H4 + D1 (asal)** | 0.09 | **+0.60R** | +0.44 | +0.74 | 0.02R |
| H1 + D1 | 0.29 | +0.18R | +0.03 | +0.33 | 0.04R |
| M30 + H4 | 0.61 | +0.06R | −0.07 | +0.18 | 0.05R |
| M15 + D1 | 1.04 | +0.03R | −0.10 | +0.15 | 0.07R |
| M5 + H1 | 3.41 | −0.12R | −0.19 | −0.04 | 0.12R |
| M1 + M5 | 21.0 | −0.35R | −0.49 | −0.19 | 0.28R |

| Teknik B (S/D) | Setup/hari | Purata/trade |
|---|---|---|
| **H4 → M15 (asal)** | 0.04 | **+0.36R** |
| H1 → M5 | 0.12 | +0.00R |
| H1 → M15 | 0.07 | −0.02R |
| M30 → M5 | 0.18 | −0.08R |
| M15 → M5 | 0.23 | −0.01R |
| M15 → M1 | 0.51 | −0.12R |

Kesimpulan:
- Kelebihan jatuh setiap kali timeframe dikecilkan. Pada M5 dan ke bawah, kedua-dua teknik rugi.
- Timeframe M15 hingga H1 hanya untung pada 2025 hingga 2026 (trend kuat), dan rugi atau rata pada 2023 hingga 2024.
- **H1 + D1** ialah kompromi terbaik: ~2 setup seminggu, +0.18R. Tapi 2023 hingga 2024 hampir kosong. Belum cukup kukuh.

## Nota
- Jika folder ini di-merge ke `main`, Cloudflare Pages akan serve fail ini secara awam di robysultan.pages.dev/trading/. Tiada token atau rahsia dalam fail, tapi jika mahu ia private, pindahkan ke repo lain.
- Token bot hanya dimasukkan dalam Inputs EA di MT5 anda, bukan dalam kod.
