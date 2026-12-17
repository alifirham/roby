//+------------------------------------------------------------------+
//|                                          RobyTrendBreakout.mq5   |
//|  Breakout trend H4 + penapis EMA200 D1.                          |
//|  - Mod SIGNAL: hantar signal ke Telegram, anda trade sendiri.    |
//|  - Mod AUTO  : EA buka/tutup trade sendiri + hantar ke Telegram. |
//|  Peraturan sama dengan backtest dalam trading/backtest/strats.py |
//|  (fungsi trend_breakout, set: n=40, SL=2xATR, TP=3R, EMA200).    |
//+------------------------------------------------------------------+
#property copyright "Roby"
#property version   "1.00"
#property description "Breakout trend H4 + EMA200 D1. Signal Telegram dan/atau auto trade."

#include <Trade/Trade.mqh>

enum ENUM_RUN_MODE
  {
   RUN_SIGNAL_ONLY = 0, // Signal sahaja (trade manual)
   RUN_AUTO_TRADE  = 1  // Auto trade + signal
  };

input group "Mod"
input ENUM_RUN_MODE   InpMode          = RUN_SIGNAL_ONLY; // Mod
input group "Teknik (jangan ubah tanpa backtest)"
input ENUM_TIMEFRAMES InpTF            = PERIOD_H4;  // Timeframe signal
input int             InpBreakoutBars  = 40;         // Breakout: tutup di luar tertinggi/terendah N bar
input int             InpATRPeriod     = 14;         // Tempoh ATR (Wilder)
input double          InpSLATR         = 2.0;        // Jarak SL = x ATR
input double          InpRR            = 3.0;        // TP = x jarak SL (R)
input ENUM_TIMEFRAMES InpTrendTF       = PERIOD_D1;  // Timeframe penapis trend
input int             InpTrendEMA      = 200;        // EMA penapis trend
input int             InpMaxHoldHours  = 360;        // Tutup trade selepas N jam (360 = 15 hari)
input bool            InpAllowLong     = true;       // Benarkan BUY
input bool            InpAllowShort    = true;       // Benarkan SELL
input group "Risiko (mod auto)"
input double          InpRiskPercent   = 1.0;        // Risiko setiap trade (% ekuiti)
input double          InpFixedLot      = 0.0;        // Lot tetap (0 = kira ikut risiko %)
input double          InpMaxRiskAtMinLot = 3.0;      // Jika lot minimum > risiko ini (%), JANGAN masuk
input double          InpMaxSpreadPctSL = 5.0;       // Langkau jika spread > x% jarak SL
input ulong           InpMagic         = 240417;     // Magic number (unik setiap carta)
input int             InpSlippagePoints = 50;        // Slippage maksimum (points)
input group "Telegram"
input string          InpTgToken       = "";         // Token bot (dari @BotFather)
input string          InpTgChatId      = "";         // Chat ID / @channel
input string          InpSignalName    = "Roby Trend H4"; // Nama dalam mesej
input bool            InpTgTestOnStart = true;       // Hantar mesej ujian bila EA mula

CTrade   trade;
int      hEMA = INVALID_HANDLE;
datetime lastBar = 0;

// Trade "maya": jejak signal yang sedang aktif (untuk kedua-dua mod), supaya
// signal seterusnya hanya keluar bila signal sebelum ini tamat, sama seperti backtest.
int      vSide = 0;
double   vEntry = 0, vSL = 0, vTP = 0;
datetime vOpen = 0;

//+------------------------------------------------------------------+
string GVName(const string key) { return "RTB_" + _Symbol + "_" + (string)InpMagic + "_" + key; }

void SaveState()
  {
   GlobalVariableSet(GVName("side"), vSide);
   GlobalVariableSet(GVName("entry"), vEntry);
   GlobalVariableSet(GVName("sl"), vSL);
   GlobalVariableSet(GVName("tp"), vTP);
   GlobalVariableSet(GVName("open"), (double)vOpen);
  }

void LoadState()
  {
   if(!GlobalVariableCheck(GVName("side")))
      return;
   vSide  = (int)GlobalVariableGet(GVName("side"));
   vEntry = GlobalVariableGet(GVName("entry"));
   vSL    = GlobalVariableGet(GVName("sl"));
   vTP    = GlobalVariableGet(GVName("tp"));
   vOpen  = (datetime)(long)GlobalVariableGet(GVName("open"));
  }

string Px(const double p) { return DoubleToString(p, _Digits); }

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
      return false; // WebRequest tidak dibenarkan dalam Strategy Tester
   string url  = "https://api.telegram.org/bot" + InpTgToken + "/sendMessage";
   string body = "{\"chat_id\":\"" + JsonEscape(InpTgChatId) + "\",\"text\":\"" + JsonEscape(text) +
                 "\",\"disable_web_page_preview\":true}";
   char data[], res[];
   string resHeaders;
   int len = StringToCharArray(body, data, 0, WHOLE_ARRAY, CP_UTF8);
   if(len > 0)
      ArrayResize(data, len - 1); // buang aksara null penamat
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
// ATR Wilder (sama dengan backtest: EWM alpha = 1/N) pada bar 'shift' timeframe signal.
double WilderATR(const int shift)
  {
   int need = InpATRPeriod * 20 + 2;
   MqlRates r[];
   ArraySetAsSeries(r, true);
   int got = CopyRates(_Symbol, InpTF, shift, need, r);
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

// +1 = harga D1 semalam di atas EMA, -1 = di bawah, 0 = tiada data
int TrendDir(double &emaVal, double &closeVal)
  {
   double ema[1];
   emaVal = 0;
   closeVal = 0;
   if(CopyBuffer(hEMA, 0, 1, 1, ema) != 1)
      return 0;
   emaVal = ema[0];
   closeVal = iClose(_Symbol, InpTrendTF, 1);
   if(closeVal <= 0 || emaVal <= 0)
      return 0;
   if(closeVal > emaVal)
      return 1;
   if(closeVal < emaVal)
      return -1;
   return 0;
  }

//+------------------------------------------------------------------+
//| Posisi sebenar                                                   |
//+------------------------------------------------------------------+
bool SelectMyPosition()
  {
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong tk = PositionGetTicket(i);
      if(tk == 0)
         continue;
      if(PositionGetString(POSITION_SYMBOL) == _Symbol && (ulong)PositionGetInteger(POSITION_MAGIC) == InpMagic)
         return true;
     }
   return false;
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

// Kira lot ikut risiko %. Pulang 0 jika tak patut masuk. riskPct = risiko sebenar (%).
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
   double loss1 = MathAbs(p);  // rugi untuk 1.00 lot jika kena SL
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
         why = StringFormat("lot minimum %.2f = risiko %.1f%% (> had %.1f%%). Tambah modal / guna akaun cent.",
                            minLot, r, InpMaxRiskAtMinLot);
         return 0;
        }
      lots = minLot;
     }
   lots = MathMin(lots, maxLot);
   lots = NormalizeDouble(lots, VolumeDigits());
   riskPct = loss1 * lots / equity * 100.0;
   return lots;
  }

//+------------------------------------------------------------------+
//| Tutup signal (maya) + posisi sebenar                             |
//+------------------------------------------------------------------+
void CloseSignal(const string reason, const double exitPx)
  {
   double risk = MathAbs(vEntry - vSL);
   double rMult = (risk > 0) ? vSide * (exitPx - vEntry) / risk : 0;
   string msg = StringFormat("%s | %s %s DITUTUP (%s)\nMasuk %s -> Keluar %s\nKeputusan: %+.2fR",
                             InpSignalName, (vSide > 0 ? "BUY" : "SELL"), _Symbol, reason,
                             Px(vEntry), Px(exitPx), rMult);
   if(InpMode == RUN_AUTO_TRADE && SelectMyPosition())
     {
      ulong tk = (ulong)PositionGetInteger(POSITION_TICKET);
      if(reason == "had masa")
        {
         if(trade.PositionClose(tk))
            msg += "\nPosisi ditutup oleh EA.";
         else
            msg += "\nGAGAL tutup posisi: " + trade.ResultRetcodeDescription();
        }
     }
   SendTelegram(msg);
   vSide = 0;
   vEntry = vSL = vTP = 0;
   vOpen = 0;
   SaveState();
  }

void ManageSignal()
  {
   if(vSide == 0)
      return;
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   if(bid <= 0 || ask <= 0)
      return;
   if(vSide > 0)
     {
      if(bid <= vSL)
        { CloseSignal("kena SL", vSL); return; }
      if(bid >= vTP)
        { CloseSignal("kena TP", vTP); return; }
     }
   else
     {
      if(ask >= vSL)
        { CloseSignal("kena SL", vSL); return; }
      if(ask <= vTP)
        { CloseSignal("kena TP", vTP); return; }
     }
   if(TimeCurrent() - vOpen >= (long)InpMaxHoldHours * 3600)
      CloseSignal("had masa", vSide > 0 ? bid : ask);
  }

//+------------------------------------------------------------------+
//| Semak signal pada bar yang baru tutup                            |
//+------------------------------------------------------------------+
void CheckSignal()
  {
   if(vSide != 0)
      return; // satu signal pada satu masa (sama dengan backtest)
   if(Bars(_Symbol, InpTF) < InpBreakoutBars + 5)
      return;

   double c1 = iClose(_Symbol, InpTF, 1);
   int ih = iHighest(_Symbol, InpTF, MODE_HIGH, InpBreakoutBars, 2);
   int il = iLowest(_Symbol, InpTF, MODE_LOW, InpBreakoutBars, 2);
   if(c1 <= 0 || ih < 0 || il < 0)
      return;
   double hh = iHigh(_Symbol, InpTF, ih);
   double ll = iLow(_Symbol, InpTF, il);
   double emaVal, dClose;
   int trend = TrendDir(emaVal, dClose);

   int side = 0;
   if(InpAllowLong && trend > 0 && c1 > hh)
      side = 1;
   else
      if(InpAllowShort && trend < 0 && c1 < ll)
         side = -1;
   if(side == 0)
      return;

   double atr = WilderATR(1);
   if(atr <= 0)
      return;
   double dist = InpSLATR * atr;
   double sl = NormalizeDouble(c1 - side * dist, _Digits);
   double tp = NormalizeDouble(c1 + side * InpRR * dist, _Digits);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double entry = (side > 0) ? ask : bid;

   // Jika harga dah lari melepasi SL/TP sejak bar tutup (gap), langkau.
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
                             "Sebab: tutup %s %s %s %d bar; trend %s %s EMA%d\n"
                             "Risiko cadangan: %.1f%% akaun. Tutup sendiri jika belum kena dalam %d hari.",
                             InpSignalName, dir, _Symbol,
                             Px(entry),
                             Px(sl), DoubleToString(MathAbs(entry - sl), _Digits),
                             Px(tp), DoubleToString(MathAbs(tp - entry), _Digits), InpRR,
                             EnumToString(InpTF), (side > 0 ? "atas tertinggi" : "bawah terendah"),
                             Px(side > 0 ? hh : ll), InpBreakoutBars,
                             EnumToString(InpTrendTF), (trend > 0 ? "NAIK: harga >" : "TURUN: harga <"), InpTrendEMA,
                             InpRiskPercent, InpMaxHoldHours / 24);

   double lateMax = entry + side * 0.5 * MathAbs(entry - sl);
   msg += StringFormat("\nTerlepas? Masih boleh masuk (SL/TP sama) selagi harga belum melepasi %s dan SL/TP belum kena.", Px(lateMax));
   if(InpMode == RUN_AUTO_TRADE)
     {
      double spread = ask - bid;
      if(spread > InpMaxSpreadPctSL / 100.0 * dist)
        {
         msg += StringFormat("\nAUTO: tidak masuk, spread %s terlalu besar.", DoubleToString(spread, _Digits));
         SendTelegram(msg);
         return; // signal tidak dikira aktif kerana tiada trade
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
      double fill = trade.ResultPrice();
      if(fill > 0)
         entry = fill;
      msg += StringFormat("\nAUTO: dibuka %.2f lot @ %s (risiko %.2f%%)", lots, Px(entry), riskPct);
     }

   vSide = side;
   vEntry = entry;
   vSL = sl;
   vTP = tp;
   vOpen = TimeCurrent();
   SaveState();
   SendTelegram(msg);
  }

//+------------------------------------------------------------------+
void UpdatePanel()
  {
   double emaVal, dClose;
   int trend = TrendDir(emaVal, dClose);
   string s = StringFormat("%s  [%s]\nTrend %s: %s (close %s, EMA%d %s)\n",
                           InpSignalName, (InpMode == RUN_AUTO_TRADE ? "AUTO TRADE" : "SIGNAL SAHAJA"),
                           EnumToString(InpTrendTF), (trend > 0 ? "NAIK (cari BUY)" : trend < 0 ? "TURUN (cari SELL)" : "-"),
                           Px(dClose), InpTrendEMA, Px(emaVal));
   int ih = iHighest(_Symbol, InpTF, MODE_HIGH, InpBreakoutBars, 1);
   int il = iLowest(_Symbol, InpTF, MODE_LOW, InpBreakoutBars, 1);
   if(ih >= 0 && il >= 0)
      s += StringFormat("Paras breakout %d bar: atas %s / bawah %s\n", InpBreakoutBars,
                        Px(iHigh(_Symbol, InpTF, ih)), Px(iLow(_Symbol, InpTF, il)));
   if(vSide != 0)
      s += StringFormat("Signal aktif: %s @ %s  SL %s  TP %s\n", (vSide > 0 ? "BUY" : "SELL"), Px(vEntry), Px(vSL), Px(vTP));
   else
      s += "Tiada signal aktif. Tunggu bar " + EnumToString(InpTF) + " tutup.\n";
   Comment(s);
  }

//+------------------------------------------------------------------+
int OnInit()
  {
   if(InpBreakoutBars < 2 || InpATRPeriod < 1 || InpSLATR <= 0 || InpRR <= 0 || InpTrendEMA < 2)
      return INIT_PARAMETERS_INCORRECT;
   hEMA = iMA(_Symbol, InpTrendTF, InpTrendEMA, 0, MODE_EMA, PRICE_CLOSE);
   if(hEMA == INVALID_HANDLE)
     {
      Print("Gagal cipta EMA");
      return INIT_FAILED;
     }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(InpSlippagePoints);
   trade.SetTypeFillingBySymbol(_Symbol);

   LoadState();
   // Jika ada posisi EA tetapi tiada rekod (cth. VPS baru), ambil dari posisi itu.
   if(vSide == 0 && SelectMyPosition())
     {
      vSide  = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
      vEntry = PositionGetDouble(POSITION_PRICE_OPEN);
      vSL    = PositionGetDouble(POSITION_SL);
      vTP    = PositionGetDouble(POSITION_TP);
      vOpen  = (datetime)PositionGetInteger(POSITION_TIME);
      SaveState();
     }
   lastBar = iTime(_Symbol, InpTF, 0); // tunggu bar seterusnya tutup; tiada signal lama
   if(InpTgTestOnStart)
      SendTelegram(StringFormat("%s aktif pada %s %s (%s). Signal dihantar bila bar %s tutup.",
                                InpSignalName, _Symbol, EnumToString(InpTF),
                                (InpMode == RUN_AUTO_TRADE ? "AUTO TRADE" : "signal sahaja"), EnumToString(InpTF)));
   EventSetTimer(30);
   UpdatePanel();
   return INIT_SUCCEEDED;
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
   if(hEMA != INVALID_HANDLE)
      IndicatorRelease(hEMA);
   Comment("");
  }

void OnTick()
  {
   ManageSignal();
   datetime t0 = iTime(_Symbol, InpTF, 0);
   if(t0 != 0 && t0 != lastBar)
     {
      lastBar = t0;
      CheckSignal();
      UpdatePanel();
     }
  }

void OnTimer()
  {
   UpdatePanel();
  }
//+------------------------------------------------------------------+
