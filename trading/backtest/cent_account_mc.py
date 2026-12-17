import pandas as pd, numpy as np, sys
import os
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','results')+'/'
a=pd.read_csv(R+'trades_set_akhir.csv',parse_dates=['t','exit_t'])
b=pd.read_csv(R+'trades_sd_mtf.csv',parse_dates=['t','exit_t'])
c=pd.read_csv(R+'trades_snr_mtf.csv',parse_dates=['t','exit_t'])
old=pd.read_csv(R+'multi_XAUUSD.csv',parse_dates=['t','exit_t']); old=old[old.t<'2023-01-01']
def months_of(df):
    df=df.copy(); df['m']=df.t.dt.to_period('M'); return [g for _,g in df.groupby('m')], df.m.nunique()
def run(df, risk, start=1000.0, real=True, cap=0.10, horizon=12, n=10000, seed=0, label=''):
    # bootstrap blok bulanan (kekalkan trade bertindih dalam bulan yang sama)
    df=df.sort_values('t').copy(); df['m']=df.t.dt.to_period('M')
    allm=pd.period_range(df.m.min(), df.m.max(), freq='M')
    blocks=[df[df.m==m] for m in allm]
    rng=np.random.default_rng(seed); fin=[]; mon=[]; half=0; dead=0; skipped=0; tot=0
    for _ in range(n):
        bal=start; peak=start; low=start
        for k in rng.integers(0,len(blocks),horizon):
            g=blocks[k]; b0=bal
            opn=[]
            for r in g.itertuples():
                tot+=1
                if real:
                    lots=np.floor(bal*risk/(r.risk*100))/100   # 0.01 lot = 1 oz = 1 USC setiap $1
                    if lots<0.01:
                        if r.risk/bal<=cap: lots=0.01
                        else: skipped+=1; continue
                    usc=lots*100*r.risk
                else: usc=bal*risk
                opn.append(usc*r.r)
            bal+=sum(opn); bal=max(bal,0); low=min(low,bal)
            mon.append(bal-b0)
            if bal<=start*0.1: break
        fin.append(bal); half+=low<=start*0.5; dead+=bal<=start*0.1
    fin=np.array(fin); mon=np.array(mon)/100   # USC -> USD
    print(f'{label:34s} median sebulan ${np.median(mon):5.2f} | purata ${mon.mean():5.2f} | 1 thn: median {np.median(fin):6.0f} USC (${np.median(fin)/100:.0f}), 10% terburuk {np.percentile(fin,10):5.0f} USC | jatuh separuh {half/n*100:4.1f}% | MC/hangus {dead/n*100:4.1f}% | dilangkau {skipped/max(tot,1)*100:.0f}%')
A=pd.concat([a,b])
print('=== Akaun cent 1000 USC ($10), 12 bulan, 10,000 simulasi ===')
for lab,df in (('Breakout+S/D (2023-26)',A),('Breakout+S/D+SnR (2023-26)',pd.concat([a,b,c])),('Breakout sahaja, pasaran 2014-22',old)):
    for risk in (0.02,0.05):
        run(df,risk,real=True,label=f'{lab} {int(risk*100)}%')
print('--- tanpa had lot minimum (5% tepat) ---')
run(A,0.05,real=False,label='Breakout+S/D 5% ideal')
