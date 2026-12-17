//+------------------------------------------------------------------+
//|                                              RobySDZoneMTF.mq5   |
//|  Supply & demand multi-timeframe:                                |
//|   1. Zon dari H4: candle base sebelum candle impuls kuat.        |
//|   2. Ikut trend D1 (harga vs EMA200).                            |
//|   3. Harga sentuh zon -> tunggu M15 break of structure -> masuk. |
//|  Peraturan sama dengan trading/backtest/sd_mtf.py (mode confirm, |
//|  k=1.5, BOS 8 bar, RR 3, buffer 0.1 ATR, hayat zon 60 bar H4).   |
//|  Mod SIGNAL (Telegram sahaja) atau AUTO (trade + Telegram).      |
//+------------------------------------------------------------------+
#property copyright "Roby"
#property version   "1.00"
#property description "Supply & demand H4 + pengesahan M15 + trend D1. Signal Telegram dan/atau auto trade."

#include <Trade/Trade.mqh>

enum ENUM_RUN_MODE
  {
   RUN_SIGNAL_ONLY = 0, // Signal sahaja (trade manual)
   RUN_AUTO_TRADE  = 1  // Auto trade + signal
  };

input group "Mod"
input ENUM_RUN_MODE   InpMode          = RUN_SIGNAL_ONLY; // Mod
input group "Teknik (jangan ubah tanpa backtest)"
input ENUM_TIMEFRAMES InpHTF           = PERIOD_H4;   // Timeframe zon
input ENUM_TIMEFRAMES InpLTF           = PERIOD_M15;  // Timeframe pengesahan
input double          InpImpulseATR    = 1.5;         // Badan candle impuls >= x ATR (HTF)
input int             InpZoneLife      = 60;          // Hayat zon (bar HTF)
input int             InpBOSBars       = 8;           // BOS: tutup melepasi tertinggi/terendah N bar LTF
input int             InpConfirmHours  = 24;          // Tunggu pengesahan maksimum N jam selepas sentuh
input double          InpRR            = 3.0;         // TP = x risiko
input double          InpBufferATR     = 0.1;         // Buffer SL = x ATR (HTF)
input double          InpMaxSLATR      = 2.5;         // Langkau jika SL > x ATR
input bool            InpUseTrend      = true;        // Penapis trend D1
input int             InpTrendEMA      = 200;         // EMA penapis trend (D1)
input int             InpMaxHoldHours  = 120;         // Tutup trade selepas N jam
input int             InpATRPeriod     = 14;          // Tempoh ATR (Wilder)
input group "Risiko (mod auto)"
input double          InpRiskPercent   = 5.0;         // Risiko setiap trade (% ekuiti)
input double          InpFixedLot      = 0.0;         // Lot tetap (0 = kira ikut risiko %)
input double          InpMaxRiskAtMinLot = 10.0;      // Jika lot minimum > risiko ini (%), JANGAN masuk
input int             InpMaxOpen       = 3;           // Maksimum trade terbuka serentak (EA ini)
input double          InpMaxSpreadPctSL = 5.0;        // Langkau jika spread > x% jarak SL
input ulong           InpMagic         = 240418;      // Magic number (lain daripada EA breakout)
input int             InpSlippagePoints = 50;         // Slippage maksimum (points)
input group "Paparan"
input bool            InpDrawZones     = true;        // Lukis zon di carta
input color           InpDemandColor   = C'200,235,210'; // Warna zon demand
input color           InpSupplyColor   = C'245,210,210'; // Warna zon supply
input group "Telegram"
input string          InpTgToken       = "";          // Token bot (dari @BotFather)
input string          InpTgChatId      = "";          // Chat ID / @channel
input string          InpSignalName    = "Roby S/D Zone"; // Nama dalam mesej
input bool            InpTgTestOnStart = true;        // Hantar mesej ujian bila EA mula

struct Zone
  {
   int      side;      // +1 demand, -1 supply
   double   prox;      // tepi proksimal
   double   dist;      // tepi distal
   double   atr;       // ATR HTF semasa zon terbentuk
   datetime born;      // masa buka candle impuls
   datetime start;     // zon aktif dari (candle impuls tutup)
   datetime end;       // zon tamat
   int      state;     // 0 = tunggu sentuh, 1 = sudah sentuh, tunggu BOS
   int      barsSince; // bar LTF sejak sentuh
   double   ext;       // harga paling jauh sejak sentuh
  };

struct Sig
  {
   int      side;
   double   entry, sl, tp;
   datetime open;
   ulong    ticket;
  };

CTrade   trade;
int      hEMA = INVALID_HANDLE;
datetime lastHTF = 0, lastLTF = 0;
Zone     zones[];
Sig      sigs[];
int      winBars = 96;
bool     needRebuild = true;

//+------------------------------------------------------------------+
string Px(const double p) { return DoubleToString(p, _Digits); }
string ZName(const Zone &z) { return "SDZ_" + (string)InpMagic + "_" + (string)(long)z.born + "_" + (string)z.side; }

//+------------------------------------------------------------------+
//| Telegram                                                         |
//+------------------------------------------------------------------+
string JsonEscape(string s)
  {
   StringReplace(s, "\\", "\\\\");
   StringReplace(s, "\"", "\\\"");
   StringReplace(s, "\r", "");
   StringReplace(s, "\n", "\\n");
   StringReplace(s, "\t", " ");
   return s;
  }

bool SendTelegram(const string text)
  {
   Print(text);
   if(InpTgToken == "" || InpTgChatId == "")
      return false;
   if(MQLInfoInteger(MQL_TESTER) || MQLInfoInteger(MQL_OPTIMIZATION))
      return false;
   string url  = "https://api.telegram.org/bot" + InpTgToken + "/sendMessage";
   string body = "{\"chat_id\":\"" + JsonEscape(InpTgChatId) + "\",\"text\":\"" + JsonEscape(text) +
                 "\",\"disable_web_page_preview\":true}";
   char data[], res[];
   string resHeaders;
   int len = StringToCharArray(body, data, 0, WHOLE_ARRAY, CP_UTF8);
   if(len > 0)
      ArrayResize(data, len - 1);
   ResetLastError();
   int code = WebRequest("POST", url, "Content-Type: application/json\r\n", 5000, data, res, resHeaders);
   if(code == -1)
     {
      Print("WebRequest gagal (err ", GetLastError(),
            "). Tambah https://api.telegram.org di Tools > Options > Expert Advisors > Allow WebRequest.");
      return false;
     }
   if(code != 200)
     {
      Print("Telegram balas ", code, ": ", CharArrayToString(res, 0, WHOLE_ARRAY, CP_UTF8));
      return false;
     }
   return true;
  }

//+------------------------------------------------------------------+
//| Penunjuk                                                         |
//+------------------------------------------------------------------+
double WilderATR(const ENUM_TIMEFRAMES tf, const int shift)
  {
   int need = InpATRPeriod * 20 + 2;
   MqlRates r[];
   ArraySetAsSeries(r, true);
   int got = CopyRates(_Symbol, tf, shift, need, r);
   if(got < InpATRPeriod + 2)
      return 0.0;
   int oldest = got - 1;
   double atr = r[oldest].high - r[oldest].low;
   double a = 1.0 / InpATRPeriod;
   for(int k = oldest - 1; k >= 0; k--)
     {
      double pc = r[k + 1].close;
      double tr = MathMax(r[k].high - r[k].low, MathMax(MathAbs(r[k].high - pc), MathAbs(r[k].low - pc)));
      atr = a * tr + (1.0 - a) * atr;
     }
   return atr;
  }

// Trend D1 untuk hari 't' (guna D1 semalam yang sudah tutup). +1 naik, -1 turun, 0 tiada data.
int TrendAt(const datetime t)
  {
   int ds = iBarShift(_Symbol, PERIOD_D1, t, false);
   if(ds < 0)
      return 0;
   double ema[1];
   if(CopyBuffer(hEMA, 0, ds + 1, 1, ema) != 1)
      return 0;
   double c = iClose(_Symbol, PERIOD_D1, ds + 1);
   if(c <= 0 || ema[0] <= 0)
      return 0;
   return (c > ema[0]) ? 1 : (c < ema[0] ? -1 : 0);
  }

//+------------------------------------------------------------------+
//| Zon                                                              |
//+------------------------------------------------------------------+
void DrawZone(const Zone &z)
  {
   if(!InpDrawZones || MQLInfoInteger(MQL_OPTIMIZATION))
      return;
   string n = ZName(z);
   if(ObjectFind(0, n) < 0)
      ObjectCreate(0, n, OBJ_RECTANGLE, 0, z.born, z.prox, z.end, z.dist);
   ObjectSetInteger(0, n, OBJPROP_COLOR, z.side > 0 ? InpDemandColor : InpSupplyColor);
   ObjectSetInteger(0, n, OBJPROP_FILL, true);
   ObjectSetInteger(0, n, OBJPROP_BACK, true);
   ObjectSetInteger(0, n, OBJPROP_SELECTABLE, false);
   ObjectSetString(0, n, OBJPROP_TOOLTIP, (z.side > 0 ? "Demand " : "Supply ") + Px(z.dist) + " - " + Px(z.prox));
  }

void RemoveZone(const int i)
  {
   if(InpDrawZones)
      ObjectDelete(0, ZName(zones[i]));
   int n = ArraySize(zones);
   for(int k = i; k < n - 1; k++)
      zones[k] = zones[k + 1];
   ArrayResize(zones, n - 1);
  }

// Semak candle HTF pada 'shift' (sudah tutup). Tambah zon jika ia candle impuls.
void DetectZone(const int shift)
  {
   double o1 = iOpen(_Symbol, InpHTF, shift), c1 = iClose(_Symbol, InpHTF, shift);
   double o2 = iOpen(_Symbol, InpHTF, shift + 1), c2 = iClose(_Symbol, InpHTF, shift + 1);
   double h2 = iHigh(_Symbol, InpHTF, shift + 1), l2 = iLow(_Symbol, InpHTF, shift + 1);
   if(o1 <= 0 || o2 <= 0)
      return;
   double atr = WilderATR(InpHTF, shift + 1); // ATR candle sebelum impuls
   if(atr <= 0)
      return;
   double body = c1 - o1;
   if(MathAbs(body) < InpImpulseATR * atr)
      return;
   Zone z;
   z.atr = atr;
   z.born = iTime(_Symbol, InpHTF, shift);
   int psec = PeriodSeconds(InpHTF);
   z.start = z.born + psec;
   z.end = z.start + (datetime)((long)psec * InpZoneLife);
   z.state = 0;
   z.barsSince = 0;
   z.ext = 0;
   if(body > 0 && c1 > h2)
     {
      z.side = 1;
      z.prox = MathMax(o2, c2);
      z.dist = l2;
     }
   else
      if(body < 0 && c1 < l2)
        {
         z.side = -1;
         z.prox = MathMin(o2, c2);
         z.dist = h2;
        }
      else
         return;
   if(InpUseTrend && TrendAt(z.born) != z.side)
      return;
   double riskZone = MathAbs(z.prox - z.dist) + InpBufferATR * atr;
   if(riskZone < 0.2 * atr || riskZone > 2.0 * atr)
      return;
   int n = ArraySize(zones);
   ArrayResize(zones, n + 1);
   zones[n] = z;
   DrawZone(z);
  }

// Proses satu bar LTF (sudah tutup) untuk zon i. Pulang: 0 kekal, 1 buang zon, 2 signal (dan buang zon).
int ProcessZoneBar(const int i, const int sh, double &sl, double &tp, double &ref)
  {
   datetime bt = iTime(_Symbol, InpLTF, sh);
   if(bt < zones[i].start)
      return 0;
   double lo = iLow(_Symbol, InpLTF, sh), hi = iHigh(_Symbol, InpLTF, sh), c = iClose(_Symbol, InpLTF, sh);
   int s = zones[i].side;
   if(zones[i].state == 0)
     {
      if(bt >= zones[i].end)
         return 1;
      bool touch = (s > 0) ? (lo <= zones[i].prox) : (hi >= zones[i].prox);
      if(!touch)
         return 0;
      zones[i].state = 1;
      zones[i].barsSince = 0;
      zones[i].ext = (s > 0) ? lo : hi;
      if((s > 0 && c < zones[i].dist) || (s < 0 && c > zones[i].dist))
         return 1; // zon pecah pada bar sentuh
      return 0;
     }
   zones[i].barsSince++;
   if(zones[i].barsSince >= winBars || bt >= zones[i].end)
      return 1;
   if((s > 0 && c < zones[i].dist) || (s < 0 && c > zones[i].dist))
      return 1; // zon pecah
   zones[i].ext = (s > 0) ? MathMin(zones[i].ext, lo) : MathMax(zones[i].ext, hi);
   bool bos = false;
   if(s > 0)
     {
      int ih = iHighest(_Symbol, InpLTF, MODE_HIGH, InpBOSBars, sh + 1);
      bos = (ih >= 0 && c > iHigh(_Symbol, InpLTF, ih));
     }
   else
     {
      int il = iLowest(_Symbol, InpLTF, MODE_LOW, InpBOSBars, sh + 1);
      bos = (il >= 0 && c < iLow(_Symbol, InpLTF, il));
     }
   if(!bos)
      return 0;
   ref = c;
   sl = zones[i].ext - s * InpBufferATR * zones[i].atr;
   double r = MathAbs(ref - sl);
   if(r <= 0 || r > InpMaxSLATR * zones[i].atr)
      return 1;
   tp = ref + s * InpRR * r;
   sl = NormalizeDouble(sl, _Digits);
   tp = NormalizeDouble(tp, _Digits);
   return 2;
  }

// Bina semula zon dari sejarah (tanpa hantar signal) supaya EA terus tahu zon aktif selepas restart.
void RebuildFromHistory()
  {
   ArrayResize(zones, 0);
   int maxShift = MathMin(InpZoneLife + 2, Bars(_Symbol, InpHTF) - InpATRPeriod * 20 - 5);
   for(int sh = maxShift; sh >= 1; sh--)
      DetectZone(sh);
   double sl, tp, ref;
   for(int i = ArraySize(zones) - 1; i >= 0; i--)
     {
      int first = iBarShift(_Symbol, InpLTF, zones[i].start, false);
      int res = 0;
      for(int sh = first; sh >= 1 && res == 0; sh--)
         res = ProcessZoneBar(i, sh, sl, tp, ref);
      if(res != 0)
         RemoveZone(i); // zon sudah dipakai/tamat pada masa lalu
     }
  }

//+------------------------------------------------------------------+
//| Trade                                                            |
//+------------------------------------------------------------------+
int CountMyPositions()
  {
   int n = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong tk = PositionGetTicket(i);
      if(tk == 0)
         continue;
      if(PositionGetString(POSITION_SYMBOL) == _Symbol && (ulong)PositionGetInteger(POSITION_MAGIC) == InpMagic)
         n++;
     }
   return n;
  }

int VolumeDigits()
  {
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   int d = 0;
   while(step < 1.0 - 1e-9 && d < 8)
     {
      step *= 10.0;
      d++;
     }
   return d;
  }

double CalcLots(const int side, const double entry, const double sl, double &riskPct, string &why)
  {
   riskPct = 0;
   why = "";
   double minLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maxLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double step   = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double p = 0;
   ENUM_ORDER_TYPE ot = (side > 0) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   if(!OrderCalcProfit(ot, _Symbol, 1.0, entry, sl, p) || p == 0)
     {
      why = "gagal kira nilai SL";
      return 0;
     }
   double loss1 = MathAbs(p);
   double equity = AccountInfoDouble(ACCOUNT_EQUITY);
   if(equity <= 0)
     {
      why = "ekuiti 0";
      return 0;
     }
   double lots = (InpFixedLot > 0) ? InpFixedLot
                 : MathFloor((equity * InpRiskPercent / 100.0) / loss1 / step) * step;
   if(lots < minLot)
     {
      double r = loss1 * minLot / equity * 100.0;
      if(r > InpMaxRiskAtMinLot)
        {
         riskPct = r;
         why = StringFormat("lot minimum %.2f = risiko %.1f%% (> had %.1f%%).", minLot, r, InpMaxRiskAtMinLot);
         return 0;
        }
      lots = minLot;
     }
   lots = MathMin(lots, maxLot);
   lots = NormalizeDouble(lots, VolumeDigits());
   riskPct = loss1 * lots / equity * 100.0;
   return lots;
  }

void OnSignal(const Zone &z, const double ref, const double sl, const double tp)
  {
   int side = z.side;
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double entry = (side > 0) ? ask : bid;
   if((side > 0 && (entry <= sl || entry >= tp)) || (side < 0 && (entry >= sl || entry <= tp)))
     {
      Print("Signal dilangkau: harga sudah di luar SL/TP.");
      return;
     }
   string dir = (side > 0) ? "BUY" : "SELL";
   string msg = StringFormat("%s | SIGNAL %s %s\n"
                             "Masuk (market): ~%s\n"
                             "SL: %s  (%s)\n"
                             "TP: %s  (%s, %.1fR)\n"
                             "Sebab: zon %s %s %s - %s, harga sentuh zon dan %s break of structure %d bar; trend D1 %s\n"
                             "Tutup sendiri jika belum kena dalam %d jam.",
                             InpSignalName, dir, _Symbol,
                             Px(entry),
                             Px(sl), DoubleToString(MathAbs(entry - sl), _Digits),
                             Px(tp), DoubleToString(MathAbs(tp - entry), _Digits), InpRR,
                             (side > 0 ? "demand" : "supply"), EnumToString(InpHTF), Px(MathMin(z.prox, z.dist)), Px(MathMax(z.prox, z.dist)),
                             EnumToString(InpLTF), InpBOSBars, (side > 0 ? "NAIK" : "TURUN"),
                             InpMaxHoldHours);
   double lateMax = entry + side * 0.5 * MathAbs(entry - sl);
   msg += StringFormat("\nTerlepas? Masih boleh masuk (SL/TP sama) selagi harga belum melepasi %s dan SL/TP belum kena.", Px(lateMax));
   ulong ticket = 0;
   if(InpMode == RUN_AUTO_TRADE)
     {
      if(CountMyPositions() >= InpMaxOpen)
        {
         msg += StringFormat("\nAUTO: tidak masuk, sudah %d trade terbuka.", InpMaxOpen);
         SendTelegram(msg);
         return;
        }
      double spread = ask - bid;
      if(spread > InpMaxSpreadPctSL / 100.0 * MathAbs(entry - sl))
        {
         msg += StringFormat("\nAUTO: tidak masuk, spread %s terlalu besar.", DoubleToString(spread, _Digits));
         SendTelegram(msg);
         return;
        }
      double riskPct;
      string why;
      double lots = CalcLots(side, entry, sl, riskPct, why);
      if(lots <= 0)
        {
         msg += "\nAUTO: tidak masuk, " + why;
         SendTelegram(msg);
         return;
        }
      bool ok = (side > 0) ? trade.Buy(lots, _Symbol, 0.0, sl, tp, InpSignalName)
                : trade.Sell(lots, _Symbol, 0.0, sl, tp, InpSignalName);
      uint rc = trade.ResultRetcode();
      if(!ok || (rc != TRADE_RETCODE_DONE && rc != TRADE_RETCODE_PLACED && rc != TRADE_RETCODE_DONE_PARTIAL))
        {
         msg += "\nAUTO: GAGAL buka posisi: " + trade.ResultRetcodeDescription();
         SendTelegram(msg);
         return;
        }
      if(trade.ResultPrice() > 0)
         entry = trade.ResultPrice();
      ulong deal = trade.ResultDeal();
      if(deal > 0 && HistoryDealSelect(deal))
         ticket = (ulong)HistoryDealGetInteger(deal, DEAL_POSITION_ID);
      if(ticket == 0)
         ticket = trade.ResultOrder();
      msg += StringFormat("\nAUTO: dibuka %.2f lot @ %s (risiko %.2f%%)", lots, Px(entry), riskPct);
     }
   int n = ArraySize(sigs);
   ArrayResize(sigs, n + 1);
   sigs[n].side = side;
   sigs[n].entry = entry;
   sigs[n].sl = sl;
   sigs[n].tp = tp;
   sigs[n].open = TimeCurrent();
   sigs[n].ticket = ticket;
   SendTelegram(msg);
  }

void CloseSig(const int i, const string reason, const double exitPx)
  {
   double risk = MathAbs(sigs[i].entry - sigs[i].sl);
   double rMult = (risk > 0) ? sigs[i].side * (exitPx - sigs[i].entry) / risk : 0;
   string msg = StringFormat("%s | %s %s DITUTUP (%s)\nMasuk %s -> Keluar %s\nKeputusan: %+.2fR",
                             InpSignalName, (sigs[i].side > 0 ? "BUY" : "SELL"), _Symbol, reason,
                             Px(sigs[i].entry), Px(exitPx), rMult);
   if(InpMode == RUN_AUTO_TRADE && reason == "had masa" && sigs[i].ticket > 0 && PositionSelectByTicket(sigs[i].ticket))
     {
      if(trade.PositionClose(sigs[i].ticket))
         msg += "\nPosisi ditutup oleh EA.";
      else
         msg += "\nGAGAL tutup posisi: " + trade.ResultRetcodeDescription();
     }
   SendTelegram(msg);
   int n = ArraySize(sigs);
   for(int k = i; k < n - 1; k++)
      sigs[k] = sigs[k + 1];
   ArrayResize(sigs, n - 1);
  }

void ManageSignals()
  {
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   if(bid <= 0 || ask <= 0)
      return;
   for(int i = ArraySize(sigs) - 1; i >= 0; i--)
     {
      if(sigs[i].side > 0)
        {
         if(bid <= sigs[i].sl) { CloseSig(i, "kena SL", sigs[i].sl); continue; }
         if(bid >= sigs[i].tp) { CloseSig(i, "kena TP", sigs[i].tp); continue; }
        }
      else
        {
         if(ask >= sigs[i].sl) { CloseSig(i, "kena SL", sigs[i].sl); continue; }
         if(ask <= sigs[i].tp) { CloseSig(i, "kena TP", sigs[i].tp); continue; }
        }
      if(TimeCurrent() - sigs[i].open >= (long)InpMaxHoldHours * 3600)
         CloseSig(i, "had masa", sigs[i].side > 0 ? bid : ask);
     }
  }

//+------------------------------------------------------------------+
void UpdatePanel()
  {
   int t = TrendAt(TimeCurrent());
   string s = StringFormat("%s  [%s]\nTrend D1: %s\nZon aktif: %d   Signal/trade aktif: %d\n",
                           InpSignalName, (InpMode == RUN_AUTO_TRADE ? "AUTO TRADE" : "SIGNAL SAHAJA"),
                           (t > 0 ? "NAIK (demand sahaja)" : t < 0 ? "TURUN (supply sahaja)" : "-"),
                           ArraySize(zones), ArraySize(sigs));
   for(int i = 0; i < ArraySize(zones) && i < 6; i++)
      s += StringFormat("  %s %s - %s%s\n", (zones[i].side > 0 ? "Demand" : "Supply"),
                        Px(MathMin(zones[i].prox, zones[i].dist)), Px(MathMax(zones[i].prox, zones[i].dist)),
                        (zones[i].state == 1 ? "  (disentuh, tunggu BOS)" : ""));
   Comment(s);
  }

//+------------------------------------------------------------------+
int OnInit()
  {
   if(InpImpulseATR <= 0 || InpZoneLife < 1 || InpBOSBars < 2 || InpRR <= 0 || InpTrendEMA < 2)
      return INIT_PARAMETERS_INCORRECT;
   if(PeriodSeconds(InpLTF) >= PeriodSeconds(InpHTF))
     {
      Print("Timeframe pengesahan mesti lebih kecil daripada timeframe zon.");
      return INIT_PARAMETERS_INCORRECT;
     }
   hEMA = iMA(_Symbol, PERIOD_D1, InpTrendEMA, 0, MODE_EMA, PRICE_CLOSE);
   if(hEMA == INVALID_HANDLE)
     {
      Print("Gagal cipta EMA");
      return INIT_FAILED;
     }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(InpSlippagePoints);
   trade.SetTypeFillingBySymbol(_Symbol);
   winBars = (int)MathMax(1, (long)InpConfirmHours * 3600 / PeriodSeconds(InpLTF));

   // Ambil posisi EA yang sedia terbuka (contoh selepas restart / VPS baru)
   ArrayResize(sigs, 0);
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || PositionGetString(POSITION_SYMBOL) != _Symbol || (ulong)PositionGetInteger(POSITION_MAGIC) != InpMagic)
         continue;
      int n = ArraySize(sigs);
      ArrayResize(sigs, n + 1);
      sigs[n].side = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
      sigs[n].entry = PositionGetDouble(POSITION_PRICE_OPEN);
      sigs[n].sl = PositionGetDouble(POSITION_SL);
      sigs[n].tp = PositionGetDouble(POSITION_TP);
      sigs[n].open = (datetime)PositionGetInteger(POSITION_TIME);
      sigs[n].ticket = tk;
     }

   needRebuild = true; // bina zon pada tick pertama (data EMA D1 mungkin belum siap dalam OnInit)
   EventSetTimer(30);
   UpdatePanel();
   return INIT_SUCCEEDED;
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
   if(hEMA != INVALID_HANDLE)
      IndicatorRelease(hEMA);
   ObjectsDeleteAll(0, "SDZ_" + (string)InpMagic + "_");
   Comment("");
  }

void OnTick()
  {
   if(needRebuild)
     {
      if(BarsCalculated(hEMA) <= 0)
         return;
      RebuildFromHistory();
      needRebuild = false;
      lastHTF = iTime(_Symbol, InpHTF, 0);
      lastLTF = iTime(_Symbol, InpLTF, 0);
      if(InpTgTestOnStart)
         SendTelegram(StringFormat("%s aktif pada %s (%s). Zon %s, pengesahan %s. %d zon aktif sekarang.",
                                   InpSignalName, _Symbol, (InpMode == RUN_AUTO_TRADE ? "AUTO TRADE" : "signal sahaja"),
                                   EnumToString(InpHTF), EnumToString(InpLTF), ArraySize(zones)));
      UpdatePanel();
      return;
     }
   ManageSignals();
   datetime tl = iTime(_Symbol, InpLTF, 0);
   if(tl == 0 || tl == lastLTF)
      return;
   lastLTF = tl;
   // 1. Proses bar LTF yang baru tutup untuk setiap zon sedia ada
   double sl, tp, ref;
   for(int i = ArraySize(zones) - 1; i >= 0; i--)
     {
      int res = ProcessZoneBar(i, 1, sl, tp, ref);
      if(res == 2)
        {
         Zone z = zones[i];
         RemoveZone(i);
         OnSignal(z, ref, sl, tp);
        }
      else
         if(res == 1)
            RemoveZone(i);
     }
   // 2. Bar HTF baru: semak candle impuls yang baru tutup
   datetime th = iTime(_Symbol, InpHTF, 0);
   if(th != 0 && th != lastHTF)
     {
      lastHTF = th;
      DetectZone(1);
     }
   UpdatePanel();
  }

void OnTimer()
  {
   UpdatePanel();
  }
//+------------------------------------------------------------------+
