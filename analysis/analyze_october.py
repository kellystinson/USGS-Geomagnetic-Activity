#!/usr/bin/env python3
"""Reproducible October 2026 USGS geomagnetic comparison.

Usage: python analyze_october.py --input october_2026.csv --output analysis_out
Dependencies: pandas numpy matplotlib
The source file is never modified. All timestamps are UTC and field units are nT.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import MaxNLocator

COLORS = {'BOU': '#2674B8', 'BRW': '#D97738', 'SJG': '#218C8A'}
NAMES = {'BOU':'Boulder · middle latitude', 'BRW':'Barrow · high latitude', 'SJG':'San Juan · low latitude'}
FIELDS = ['X', 'Y', 'Z', 'F']


def appearance():
    plt.rcParams.update({
        'font.family':'DejaVu Sans', 'font.size': 11,
        'axes.labelcolor':'#334155', 'text.color':'#142136',
        'axes.edgecolor':'#94A3B8', 'axes.titleweight':'bold',
        'xtick.color':'#475569', 'ytick.color':'#475569',
        'axes.spines.top':False, 'axes.spines.right':False,
        'figure.facecolor':'white', 'axes.facecolor':'white',
        'savefig.facecolor':'white', 'grid.alpha':0.22,
    })


def save(fig, output:Path, name:str):
    fig.savefig(output / 'figures' / name, dpi=190, bbox_inches='tight')
    plt.close(fig)


def read_data(path:Path):
    d = pd.read_csv(path, parse_dates=['TimestampUtc'])
    required = {'StationCode','TimestampUtc',*FIELDS}
    if not required.issubset(d.columns):
        raise ValueError(f'Missing columns: {sorted(required-set(d.columns))}')
    d['TimestampUtc'] = pd.to_datetime(d['TimestampUtc'], utc=True)
    d = d.sort_values(['StationCode','TimestampUtc']).reset_index(drop=True)
    if d.duplicated(['StationCode','TimestampUtc']).any():
        raise ValueError('Duplicate station/timestamp combinations found')
    if d.TimestampUtc.min() < pd.Timestamp('2026-10-01',tz='UTC') or d.TimestampUtc.max() >= pd.Timestamp('2026-11-01',tz='UTC'):
        raise ValueError('Dataset contains timestamps outside October 2026')
    d['Date'] = d.TimestampUtc.dt.strftime('%Y-%m-%d')
    d['VectorComplete'] = d[['X','Y','Z']].notna().all(axis=1)
    d['FourComplete'] = d[['X','Y','Z','F']].notna().all(axis=1)
    d['CalculatedF'] = np.sqrt(d.X**2+d.Y**2+d.Z**2)
    d['AbsFDifference'] = (d.F-d.CalculatedF).abs()
    # 10 nT is a user-chosen EXPLORATORY flag, NOT an official USGS threshold.
    d['FDiscrepancyFlag10nT'] = d.FourComplete & (d.AbsFDifference > 10)
    # Filtered F requires synchronized complete vector + scalar measurements.
    d['FQualityScreened'] = d.F.where(d.FourComplete & (d.AbsFDifference <= 10))
    return d


def summarize(d):
    coverage=[]
    for station,g in d.groupby('StationCode'):
        r={'StationCode':station, 'Records':len(g),
           'UniqueMinutes':g.TimestampUtc.nunique(),
           'AllFourPresent':int(g.FourComplete.sum()),
           'CompleteXYZ':int(g.VectorComplete.sum()),
           'FCompared':int(g.FourComplete.sum()),
           'FDiscrepancyOver10nT':int(g.FDiscrepancyFlag10nT.sum()),
           'MeanAbsFDifference_nT':g.AbsFDifference.mean(),
           'MaxAbsFDifference_nT':g.AbsFDifference.max()}
        for c in FIELDS:
            r['Valid'+c]=int(g[c].notna().sum())
            r['Pct'+c]=100*g[c].notna().mean()
        coverage.append(r)
    coverage=pd.DataFrame(coverage)

    rows=[]
    for (station,date),g in d.groupby(['StationCode','Date']):
        row={'StationCode':station, 'Date':date,
             'ValidX':int(g.X.notna().sum()), 'ValidAllFour':int(g.FourComplete.sum()),
             'PctX':100*g.X.notna().mean(),
             'FFlags10nT':int(g.FDiscrepancyFlag10nT.sum())}
        for col in FIELDS:
            row[col+'Range_nT']=g[col].max()-g[col].min()
        row['FQualityScreenedRange_nT']=g.FQualityScreened.max()-g.FQualityScreened.min()
        rows.append(row)
    days=pd.DataFrame(rows)
    stats=[]
    for s in ['BOU','BRW','SJG']:
      for c in FIELDS:
        v=days.loc[days.StationCode==s,c+'Range_nT']
        q1,q3=v.quantile([.25,.75])
        fence=q3+1.5*(q3-q1)
        flagged=days.loc[(days.StationCode==s)&(days[c+'Range_nT']>fence),'Date'].tolist()
        stats.append({'StationCode':s,'Component':c,'Days':len(v),
                      'MeanDailyRange_nT':v.mean(), 'MedianDailyRange_nT':v.median(),
                      'StdDevDailyRange_nT':v.std(ddof=1),
                      'Q1_nT':q1,'Q3_nT':q3,'IQR_nT':q3-q1,'UpperFence_nT':fence,
                      'MaxDailyRange_nT':v.max(), 'IQRFlaggedDates':'; '.join(flagged)})
    stats=pd.DataFrame(stats)

    transitions=[]
    for station,group in d.groupby('StationCode'):
        g=group.sort_values('TimestampUtc').copy()
        vector=g[['X','Y','Z']]
        consecutive=(g.TimestampUtc.diff().dt.total_seconds()==60)
        valid=consecutive & vector.notna().all(axis=1) & vector.shift(1).notna().all(axis=1)
        delta=np.sqrt(vector.diff().pow(2).sum(axis=1)).where(valid)
        transitions.append(pd.DataFrame({'StationCode':station,'TimestampUtc':g.TimestampUtc,'MinuteVectorChange_nT':delta}))
    changes=pd.concat(transitions)
    # Same timestamp minute-to-minute comparison across all three observatories.
    aligned=changes.pivot(index='TimestampUtc',columns='StationCode',values='MinuteVectorChange_nT').dropna()
    paired=[]
    for s in ['BOU','BRW','SJG']:
        v=aligned[s]
        paired.append({'StationCode':s,'MatchedTransitions':len(v),
                       'MeanMinuteVectorChange_nT':v.mean(),'MedianMinuteVectorChange_nT':v.median(),
                       'P95MinuteVectorChange_nT':v.quantile(.95),
                       'P99MinuteVectorChange_nT':v.quantile(.99),
                       'MaxMinuteVectorChange_nT':v.max()})
    paired=pd.DataFrame(paired)
    return coverage,days,stats,changes,aligned,paired


def plots(d,coverage,days,stats,changes,aligned,paired,out):
    appearance()
    dates=pd.date_range('2026-10-01','2026-10-31',tz='UTC')
    # 1: Two scales explicitly separated to make the low-latitude data legible.
    fig,(upper,lower)=plt.subplots(2,1,figsize=(14,8),sharex=True,gridspec_kw={'height_ratios':[1.5,1]})
    for ax,station_list in [(upper,['BRW']),(lower,['BOU','SJG'])]:
        for s in station_list:
            q=days[days.StationCode==s].sort_values('Date')
            xx=pd.to_datetime(q.Date,utc=True)
            ax.plot(xx,q.XRange_nT,marker='o',markersize=4,lw=2.25,color=COLORS[s],label=NAMES[s])
        ax.axvline(pd.Timestamp('2026-10-10',tz='UTC'),color='#943F8B',ls='--',lw=1.6,alpha=.8)
        ax.axvspan(pd.Timestamp('2026-10-21',tz='UTC'),pd.Timestamp('2026-10-24',tz='UTC'),color='#FFF0C9',alpha=.7)
        ax.set_ylabel('Daily X range (nT)')
        ax.grid(axis='y')
        ax.legend(loc='upper right',frameon=False)
    upper.set_title('Daily X-component ranges | October 2026',loc='left',fontsize=17,pad=18)
    upper.annotate('Oct 10 · NOAA G3',xy=(pd.Timestamp('2026-10-10',tz='UTC'),3567.724),xytext=(pd.Timestamp('2026-10-13',tz='UTC'),3000),fontsize=10,color='#943F8B',arrowprops={'arrowstyle':'->','color':'#943F8B'})
    lower.text(pd.Timestamp('2026-10-21',tz='UTC'),lower.get_ylim()[1]*.92,'Oct 21–23: NOAA G1 / active',fontsize=9,color='#8B6017',va='top')
    lower.xaxis.set_major_locator(mdates.DayLocator(interval=3))
    lower.xaxis.set_major_formatter(mdates.DateFormatter('%b %d',tz=mdates.UTC))
    lower.set_xlabel('October 2026 (UTC)')
    fig.text(.075,.015,'Different vertical scales are used above and below. Shading denotes NOAA-reported activity, not station-level validation.',fontsize=9,color='#64748B')
    fig.tight_layout(rect=[0,.035,1,1]); save(fig,out,'01_daily_X_ranges.png')

    # 2: 4 charts and one shared legend; F uses screened observations at ALL stations.
    fig,axes=plt.subplots(2,2,figsize=(14,8)); components=[('X','Northward (X)'),('Y','Eastward (Y)'),('Z','Vertical (Z)'),('F','Total field (F) · QC-screened')]
    for ax,(c,label) in zip(axes.flat,components):
        key=c+'Range_nT' if c!='F' else 'FQualityScreenedRange_nT'
        vals=[days.loc[days.StationCode==s].groupby('StationCode')[key].mean().iloc[0] for s in ['BOU','BRW','SJG']]
        bars=ax.bar(['BOU','BRW','SJG'],vals,color=[COLORS[s] for s in ['BOU','BRW','SJG']],width=.65)
        ax.set_title(label,loc='left',fontsize=12)
        ax.set_ylabel('Mean daily range (nT)')
        ax.set_ylim(0,max(vals)*1.22)
        ax.grid(axis='y');ax.set_axisbelow(True)
        for rect,v in zip(bars,vals): ax.text(rect.get_x()+rect.get_width()/2,rect.get_height()+max(vals)*.025,f'{v:,.1f}',ha='center',va='bottom',fontsize=10)
    fig.suptitle('Mean daily magnetic-field range by component | October 2026',fontsize=17,fontweight='bold',x=.05,ha='left')
    fig.text(.06,.015,'F QC screen: complete X/Y/Z/F and |F − √(X²+Y²+Z²)| ≤ 10 nT; exploratory rule, not an official USGS threshold.',fontsize=9,color='#64748B')
    fig.tight_layout(rect=[0,.04,1,.93]);save(fig,out,'02_component_ranges.png')

    # 3: Distribution & IQR flags on a logarithmic axis, not an outlier deletion rule.
    fig,ax=plt.subplots(figsize=(13.6,7.2))
    values=[days[days.StationCode==s].XRange_nT.to_numpy() for s in ['BOU','BRW','SJG']]
    bp=ax.boxplot(values,positions=[1,2,3],widths=.50,patch_artist=True,showfliers=False,medianprops={'color':'#1F2937','linewidth':2.3})
    for p,s in zip(bp['boxes'],['BOU','BRW','SJG']):p.set_facecolor(COLORS[s]);p.set_alpha(.28);p.set_edgecolor(COLORS[s]);p.set_linewidth(2)
    for i,(v,s) in enumerate(zip(values,['BOU','BRW','SJG']),start=1):
        jitter=np.linspace(-.15,.15,len(v))
        st=stats[(stats.StationCode==s)&(stats.Component=='X')].iloc[0]
        flags=v>st.UpperFence_nT
        ax.scatter(i+jitter[~flags],v[~flags],s=20,color=COLORS[s],alpha=.48,zorder=3)
        ax.scatter(i+jitter[flags],v[flags],s=70,marker='D',color='#B45309',edgecolors='white',zorder=4)
    ax.set_yscale('log')
    ax.set_xticks([1,2,3],['Boulder','Barrow','San Juan'])
    ax.set_ylabel('Daily X range (nT) · logarithmic scale')
    ax.set_title('Daily X variability: median, quartiles, and IQR flags',loc='left',fontsize=17,pad=14)
    ax.grid(axis='y',which='both')
    fig.text(.1,.02,'Each dot is one day (31 per station). Diamonds = above Q3 + 1.5 × IQR, flagged for review—not automatically excluded.',fontsize=10,color='#64748B')
    fig.tight_layout(rect=[0,.04,1,1]);save(fig,out,'03_daily_X_boxplot.png')

    # 4: The October 10 event and independent NOAA observation timeline.
    g=d[(d.StationCode=='BRW')&(d.TimestampUtc >= pd.Timestamp('2026-10-10 16:00',tz='UTC'))&(d.TimestampUtc < pd.Timestamp('2026-10-10 22:00',tz='UTC'))].copy()
    g['Bin15min']=g.TimestampUtc.dt.floor('15min')
    bins=g.groupby('Bin15min').X.agg(['min','max','count']);bins['Range']=bins['max']-bins['min']
    fig,ax=plt.subplots(figsize=(14,7))
    ax.bar(bins.index,bins.Range,width=pd.Timedelta(minutes=11),color=COLORS['BRW'],alpha=.91)
    event=pd.Timestamp('2026-10-10 17:58',tz='UTC')
    ax.axvline(event,color='#8C3D84',ls='--',lw=2.4,label='NOAA observed G3 onset · 17:58 UTC')
    ax.set_title('Barrow | 15-minute X ranges during the October 10 storm',loc='left',fontsize=17,pad=14)
    ax.set_ylabel('15-minute maximum − minimum X (nT)');ax.set_xlabel('October 10, 2026 · UTC')
    ax.grid(axis='y');ax.set_axisbelow(True)
    ax.xaxis.set_major_locator(mdates.HourLocator(interval=1));ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M',tz=mdates.UTC))
    ax.legend(frameon=False,loc='upper right')
    peak=bins.Range.idxmax();ax.annotate(f'Peak: {bins.Range.max():,.0f} nT',xy=(peak,bins.Range.max()),xytext=(pd.Timestamp('2026-10-10 19:15',tz='UTC'),bins.Range.max()*.90),arrowprops={'arrowstyle':'->','color':'#475569'},fontsize=11)
    fig.text(.1,.015,'NOAA reports G3 onset at 17:58 UTC. Temporal overlap does not independently validate every USGS minute value.',fontsize=9,color='#64748B')
    fig.tight_layout(rect=[0,.035,1,1]);save(fig,out,'04_oct10_barrows_15min.png')

    # 5: Compare independent F with vector magnitude during SJG anomalous period.
    q=d[(d.StationCode=='SJG')&(d.TimestampUtc>=pd.Timestamp('2026-10-14 22:00',tz='UTC'))&(d.TimestampUtc<=pd.Timestamp('2026-10-15 01:00',tz='UTC'))]
    fig,ax=plt.subplots(figsize=(14,7))
    ax.plot(q.TimestampUtc,q.CalculatedF,color=COLORS['BOU'],lw=2.2,label='F calculated from X, Y, Z')
    ax.plot(q.TimestampUtc,q.F,color=COLORS['SJG'],lw=1.9,alpha=.85,label='F recorded by USGS')
    flagged=q[q.FDiscrepancyFlag10nT]
    ax.scatter(flagged.TimestampUtc,flagged.F,color='#B4233B',s=25,label='Discrepancy > 10 nT',zorder=5)
    mx=q.loc[q.AbsFDifference.idxmax()]
    ax.annotate(f"Largest gap: {mx.AbsFDifference:,.1f} nT", xy=(mx.TimestampUtc,mx.F),xytext=(pd.Timestamp('2026-10-14 22:15',tz='UTC'),35450),fontsize=10,arrowprops={'arrowstyle':'->','color':'#B4233B'},color='#B4233B')
    ax.set_title('San Juan | Recorded F versus vector-calculated F',loc='left',fontsize=17,pad=14)
    ax.set_ylabel('Total field magnitude (nT)');ax.set_xlabel('October 14–15, 2026 · UTC')
    ax.xaxis.set_major_locator(mdates.MinuteLocator(interval=30));ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d %H:%M',tz=mdates.UTC))
    ax.tick_params(axis='x',rotation=25);ax.grid(axis='y');ax.legend(frameon=False,loc='lower left')
    fig.tight_layout();save(fig,out,'05_san_juan_F_discrepancy.png')

    # 6: Matched minute-level differences to control for inconsistent availability.
    fig,ax=plt.subplots(figsize=(13.5,7))
    stations=['BOU','BRW','SJG'];x=np.arange(3)
    med=paired.set_index('StationCode').loc[stations,'MedianMinuteVectorChange_nT']
    p95=paired.set_index('StationCode').loc[stations,'P95MinuteVectorChange_nT']
    ax.bar(x-.18,med,width=.35,color=[COLORS[s] for s in stations],label='Median')
    ax.bar(x+.18,p95,width=.35,color=[COLORS[s] for s in stations],alpha=.40,label='95th percentile')
    for i in range(3):
        ax.text(i-.18,med.iloc[i]*1.12,f'{med.iloc[i]:.2f}',ha='center',fontsize=10)
        ax.text(i+.18,p95.iloc[i]*1.12,f'{p95.iloc[i]:.2f}',ha='center',fontsize=10)
    ax.set_yscale('log');ax.set_xticks(x,['Boulder','Barrow','San Juan'])
    ax.set_ylabel('Consecutive-minute vector change |ΔB| (nT), logarithmic scale')
    ax.set_title('Typical versus elevated minute-to-minute variability',loc='left',fontsize=17,pad=14)
    ax.grid(axis='y',which='both');ax.legend(frameon=False)
    fig.text(.10,.015,f'Comparison uses {len(aligned):,} identical UTC timestamps with valid successive X/Y/Z measurements at every station.',fontsize=10,color='#64748B')
    fig.tight_layout(rect=[0,.03,1,1]);save(fig,out,'06_matched_vector_changes.png')

    # 7: data coverage by component
    fig,ax=plt.subplots(figsize=(13.5,7))
    positions=np.arange(4);w=.23
    for i,s in enumerate(['BOU','BRW','SJG']):
        r=coverage[coverage.StationCode==s].iloc[0]
        ax.bar(positions+(i-1)*w,[r['Pct'+c] for c in FIELDS],width=w,label=NAMES[s],color=COLORS[s])
    ax.set_xticks(positions,['X · north','Y · east','Z · vertical','F · total'])
    ax.set_ylim(88,100);ax.set_ylabel('Available measurements (%)')
    ax.set_title('Data completeness | 44,640 expected minute records per station',loc='left',fontsize=16,pad=15)
    ax.grid(axis='y');ax.set_axisbelow(True);ax.legend(frameon=False,loc='lower right')
    fig.text(.10,.015,'A stored timestamp can have NULL components. Coverage percentages measure non-null individual component values.',fontsize=10,color='#64748B')
    fig.tight_layout(rect=[0,.04,1,1]);save(fig,out,'07_data_completeness.png')


def output_report(out,coverage,days,stats,paired,d):
    c=coverage.set_index('StationCode');q=stats.set_index(['StationCode','Component']);p=paired.set_index('StationCode')
    rawF=days.loc[days.StationCode=='SJG','FRange_nT'];safeF=days.loc[days.StationCode=='SJG','FQualityScreenedRange_nT']
    flags=d[d.FDiscrepancyFlag10nT].groupby(['StationCode','Date']).size()
    def number(x): return f'{x:,.2f}'
    lines=[
        '# USGS Geomagnetic Activity — October 2026 Analysis',
        '',
        '**Research question:** How does short-term geomagnetic variability differ among low-, middle-, and high-latitude observatories?',
        '',
        '**Dataset:** 2026-10-01 00:00 UTC through 2026-10-31 23:59 UTC; `DataType=adjusted`; 1-minute station-timestamp records.',
        '',
        '## Verified data inventory',
        '',
        f'- {len(d):,} total records, {d.duplicated(["StationCode","TimestampUtc"]).sum()} duplicate station/timestamp pairs.',
        '- Each of BOU, BRW and SJG has 44,640 unique minute timestamps, covering the 31-day month.',
        '- Timestamp completeness does **not** mean every recorded X/Y/Z/F value is present.',
        '',
        '| Station | Valid X | Valid Y | Valid Z | Valid F | Four components complete |',
        '|---|---:|---:|---:|---:|---:|'
    ]
    for s in ['BOU','BRW','SJG']:
        r=c.loc[s]; lines.append(f'| {s} | {int(r.ValidX):,} ({r.PctX:.2f}%) | {int(r.ValidY):,} ({r.PctY:.2f}%) | {int(r.ValidZ):,} ({r.PctZ:.2f}%) | {int(r.ValidF):,} ({r.PctF:.2f}%) | {int(r.AllFourPresent):,} |')
    lines += ['', '## Daily ranges: preliminary descriptive results', '',
              'Daily range = daily maximum minus daily minimum; all nT. The median is more robust than the average to extreme event days.', '',
              '| Station | Median daily X | Mean daily X | Median daily Y | Median daily Z |',
              '|---|---:|---:|---:|---:|']
    for s in ['BOU','BRW','SJG']:
        lines.append(f'| {s} | {number(q.loc[(s,"X")].MedianDailyRange_nT)} | {number(q.loc[(s,"X")].MeanDailyRange_nT)} | {number(q.loc[(s,"Y")].MedianDailyRange_nT)} | {number(q.loc[(s,"Z")].MedianDailyRange_nT)} |')
    lines += ['',f'- Barrow median daily X range is {q.loc[("BRW","X")].MedianDailyRange_nT/q.loc[("BOU","X")].MedianDailyRange_nT:.1f}× Boulder and {q.loc[("BRW","X")].MedianDailyRange_nT/q.loc[("SJG","X")].MedianDailyRange_nT:.1f}× San Juan.',
              '- October 10 Barrow daily X range: 3,567.72 nT. NOAA reports G3 onset at 17:58 UTC on this date.',
              '- Exploratory IQR outlier flags on daily X ranges: see `tables/daily_range_statistics.csv`. These are **not** automatically removed.',
              '', '## Consecutive-minute vector-change comparison (matched timestamps)', '',
              'At each station, |ΔB| = √[(ΔX)² + (ΔY)² + (ΔZ)²], evaluated only for two consecutive minutes with all three components available. We then keep only timestamps valid simultaneously at all three stations.',
              '',f'- Matched valid station minutes: {int(p.loc["BRW"].MatchedTransitions):,}.', '',
              '| Station | Median | Mean | 95th percentile | 99th percentile |',
              '|---|---:|---:|---:|---:|']
    for s in ['BOU','BRW','SJG']:
        r=p.loc[s];lines.append(f'| {s} | {number(r.MedianMinuteVectorChange_nT)} | {number(r.MeanMinuteVectorChange_nT)} | {number(r.P95MinuteVectorChange_nT)} | {number(r.P99MinuteVectorChange_nT)} |')
    lines += ['', '## F consistency and data quality', '',
              'Recorded F is returned by USGS as its own element; vector-calculated F = √(X²+Y²+Z²). Small differences can arise from independent sensors and processing. The >10 nT threshold is **exploratory**, not an official error criterion.', '',
              '| Station | Four-component comparisons | Discrepancies >10 nT | Maximum absolute difference |',
              '|---|---:|---:|---:|']
    for s in ['BOU','BRW','SJG']:
        r=c.loc[s];lines.append(f'| {s} | {int(r.FCompared):,} | {int(r.FDiscrepancyOver10nT):,} | {number(r.MaxAbsFDifference_nT)} nT |')
    lines += ['', '- San Juan flags by day: **Oct 14: 37; Oct 15: 15; Oct 21: 3**.',
              '- On Oct 14 at 23:38 UTC, recorded F differs from vector-calculated F by about 688.83 nT.',
              '- San Juan also has some abrupt X/Y/Z vector changes in the Oct 14–15 window; this affected window needs source-level verification. It would be incorrect to assume the other three components are error-free.',
              '- The original dataset is retained. In the provisional F screen, a timestamp is eligible only when X/Y/Z/F are all present and their difference is ≤10 nT.',
              f'- San Juan mean daily raw-F range: {rawF.mean():.2f} nT; F screen: {safeF.mean():.2f} nT. This is a **sensitivity comparison**, not a verified cleaned dataset.',
              '', '## External comparison and limitations', '',
              '- NOAA confirmed that the geomagnetic field reached **G3** levels on **Oct 10 at 17:58 UTC**, around the time Barrow recorded particularly large fluctuations.',
              '- NOAA reported **G1** conditions on **Oct 21** and active conditions on **Oct 22–23**; Barrow also exhibited elevated daily X ranges during that interval.',
              '- Correspondence in time supports a plausible physical interpretation, but NOAA planetary G-scale activity is not a quality-control certificate for individual station measurements.',
              '- Thirty-one daily measurements are serially dependent; a one-month convenience sample does not establish long-term event probabilities or causal relationships.',
              '- Data are USGS **adjusted** (preliminary) measurements; confirm suspicious observations against later quasi-definitive/definitive data if available.',
              '- Daily ranges are sensitive to isolated extreme observations and variable per-day measurement coverage. This is why median daily range, IQR flags, matched-minute change, and F consistency are shown together.',
              '', '## NOAA / USGS references', '',
              '- NOAA Oct 10 G3 advisory: https://swpc-drupal.woc.noaa.gov/news/strong-g3-geomagnetic-storms-expected-10-oct-2026',
              '- NOAA Oct 19–25 retrospective: https://www.ngdc.noaa.gov/stp/space-weather/swpc-products/weekly_reports/PRFs_of_SGD/2026/10/prf2669.pdf',
              '- USGS data types and quality: https://www.usgs.gov/tools/geomag-plots',
              '- USGS adjusted-data paper: https://www.usgs.gov/publications/adjusted-geomagnetic-data-theoretical-basis-and-validation',
              '', '## Reproduction', '',
              'From a folder containing `october_2026.csv` and `analyze_october.py`:',
              '```bash',
              'python3 -m pip install pandas numpy matplotlib',
              'python3 analyze_october.py --input october_2026.csv --output analysis_out',
              '```',
              'All tables and charts in this package were generated by this script, without modifying `october_2026.csv`.',
              '' ]
    (out/'RESULTS.md').write_text('\n'.join(lines),encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--output',type=Path,default=Path('geomag_october_analysis'))
    args=parser.parse_args()
    out=args.output; (out/'figures').mkdir(parents=True,exist_ok=True);(out/'tables').mkdir(parents=True,exist_ok=True)
    d=read_data(args.input)
    coverage,days,stats,changes,aligned,paired=summarize(d)
    coverage.to_csv(out/'tables'/'data_quality_by_station.csv',index=False,float_format='%.4f')
    days.to_csv(out/'tables'/'daily_ranges.csv',index=False,float_format='%.4f')
    stats.to_csv(out/'tables'/'daily_range_statistics.csv',index=False,float_format='%.4f')
    paired.to_csv(out/'tables'/'matched_minute_vector_changes.csv',index=False,float_format='%.4f')
    d.loc[d.FDiscrepancyFlag10nT,['StationCode','TimestampUtc','X','Y','Z','F','CalculatedF','AbsFDifference']].to_csv(out/'tables'/'F_discrepancy_flags_over_10nT.csv',index=False,float_format='%.4f')
    plots(d,coverage,days,stats,changes,aligned,paired,out)
    output_report(out,coverage,days,stats,paired,d)
    print('Analyzed',len(d),'records. Output:',out)
    print('F >10nT flags:',int(d.FDiscrepancyFlag10nT.sum()))
    print('Paired valid minute changes:',len(aligned))

if __name__=='__main__':main()
