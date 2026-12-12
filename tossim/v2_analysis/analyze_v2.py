"""Reproduce V2 validation, paired statistics, LaTeX tables and English figures from supplied CSVs."""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import t
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
R=Path(__file__).resolve().parent
D=R/'data'; F=R/'figures'; T=R/'tables'
for folder in [D,F,T]: folder.mkdir(exist_ok=True)
traffic=['low','high','bursty']
core=['Always-on','Fixed 2000 ms','Queue-aware','QDA V2']
extra=['Fixed 125 ms','Fixed 250 ms','Fixed 500 ms','Fixed 1000 ms','QDA arrival only','QDA batch only']
order=['Always-on','Fixed 125 ms','Fixed 250 ms','Fixed 500 ms','Fixed 1000 ms','Fixed 2000 ms','Queue-aware','QDA V2']
config={'Always-on':(0,2048,3,0),'Queue-aware':(2,2048,3,0),'QDA V2':(3,2048,3,1),'QDA arrival only':(3,2048,1,1),'QDA batch only':(3,2048,3,0)}
config.update({f'Fixed {x*1000//1024} ms':(1,x,3,0) for x in [128,256,512,1024,2048]})
def check(x,policies,seeds,duration):
    expected={(s,tr,p) for s in seeds for tr in traffic for p in policies}
    assert len(x)==len(expected) and set(zip(x.seed,x.traffic,x.policy))==expected
    assert set(x.duration_s)=={duration} and set(x.deadline_s)=={1} and set(x.queue_capacity)=={4}
    if duration==15: assert x.max_v1_traffic_diff_ns.isna().all(); x=x.drop(columns='max_v1_traffic_diff_ns')
    else: assert x.max_v1_traffic_diff_ns.between(0,976583).all()
    assert not x.isna().any().any()
    for p in policies:
        z=x[x.policy==p]; assert set(map(tuple,z[['policy_id','fixed_sleep_ticks','batch_limit','arrival_reschedule']].values))=={config[p]}
    assert (x.eligible_packets==x.eligible_on_time+x.eligible_missed).all()
    assert (x.eligible_packets<=x.generated).all() and (x.eligible_on_time<=x.delivered).all() and (x.delivered+x.overflow<=x.generated).all()
    assert np.allclose(x.deadline_miss_rate_pct,100*x.eligible_missed/x.eligible_packets,rtol=0,atol=1e-9)
    assert np.allclose(x.delivery_rate_pct,100*x.delivered/x.generated,rtol=0,atol=.000051)
    assert np.allclose(x.energy_per_packet_mj,x.total_energy_mj/x.delivered)
    assert np.allclose(x.total_energy_mj,60*x.radio_on_time_s+.06*x.radio_off_time_s+.1*(x.wakeups+20))
    assert x.max_traffic_diff_ns.between(0,976583).all()
    assert (x.loc[x.arrival_reschedule==0,'wake_advances']==0).all() and (x.loc[x.batch_limit==1,'batch_continuations']==0).all()
    assert (x.groupby('traffic').generated.nunique()==1).all()
a=pd.read_csv(D/'experiments_v2_core.csv'); b=pd.read_csv(D/'experiments_v2_extra.csv'); smoke=pd.read_csv(D/'experiments_v2_smoke.csv'); old=pd.read_csv(D/'tossim_main_fixed.csv')
check(a,core,range(42,62),60); check(b,extra,range(42,62),60); check(smoke,core,range(42,44),15)
v=pd.concat([a,b],ignore_index=True); v['energy_j']=v.total_energy_mj/1000
assert (v.groupby('traffic').generated.first().to_dict()=={'low':580,'high':2380,'bursty':4540})
assert len(old)==480 and not old.duplicated(['seed','traffic','policy']).any()
ref=old[old.policy=='Always-on'].set_index(['seed','traffic'])
assert (v.set_index(['seed','traffic']).generated==ref.generated.reindex(v.set_index(['seed','traffic']).index)).all()
energy_ref=v[v.policy=='Always-on'].set_index(['seed','traffic']).total_energy_mj
assert np.allclose(v.energy_saving_pct,100*(1-v.total_energy_mj/energy_ref.reindex(v.set_index(['seed','traffic']).index).to_numpy()))
old['policy']=old.policy.replace({'Proposed':'QDA V1'}); old['energy_j']=old.total_energy_mj/1000
v.to_csv(D/'v2_combined.csv',index=False)
metrics={'deadline_miss_rate_pct':'Deadline miss rate (%)','delivery_rate_pct':'Packet delivery rate (%)','mean_latency_s':'Mean latency (s)','p95_latency_s':'P95 latency (s)','energy_j':'Estimated radio energy (J)','overflow':'Queue overflow (packets)','wake_advances':'Wake advances','batch_continuations':'Batch continuations','energy_per_packet_mj':'Energy per delivered packet (mJ)','energy_saving_pct':'Energy saving (%)'}
def stats(x):
    assert len(x)==20
    m=x.mean(); sd=x.std(ddof=1); h=t.ppf(.975,19)*sd/np.sqrt(20)
    return dict(n=20,mean=m,std=sd,ci95_lower=m-h,ci95_upper=m+h)
rows=[]; pairs=[]; ab=[]
for tr in traffic:
    o=old[old.traffic==tr].set_index(['policy','seed']); z=v[v.traffic==tr].set_index(['policy','seed'])
    for p in order+extra[-2:]:
        for m in metrics: rows.append(dict(traffic=tr,policy=p,metric=m,**stats(z.loc[p,m])))
    for p in order[:-1]+extra[-2:]+['QDA V1']:
        for m in list(metrics)[:6]+['energy_per_packet_mj','energy_saving_pct']:
            x=o.loc[p,m] if p=='QDA V1' else z.loc[p,m]
            delta=z.loc['QDA V2',m]-x
            pairs.append(dict(traffic=tr,baseline=p,metric=m,**stats(delta)))
    for m in list(metrics)[:6]:
        y00=o.loc['QDA V1',m]; y10=z.loc['QDA arrival only',m]; y01=z.loc['QDA batch only',m]; y11=z.loc['QDA V2',m]
        for name,x in [('arrival_at_batch1',y10-y00),('arrival_at_batch3',y11-y01),('batch_without_arrival',y01-y00),('batch_with_arrival',y11-y10),('interaction',y11-y10-y01+y00)]: ab.append(dict(traffic=tr,metric=m,contrast=name,**stats(x)))
s=pd.DataFrame(rows); s.to_csv(D/'v2_statistics.csv',index=False); pd.DataFrame(pairs).to_csv(D/'v2_paired_comparisons.csv',index=False); pd.DataFrame(ab).to_csv(D/'v2_ablation_contrasts.csv',index=False)
M=v.groupby(['traffic','policy']).mean(numeric_only=True); O=old.groupby(['traffic','policy']).mean(numeric_only=True)
def table(name,cols,headers,rows):
    (T/(name+'.tex')).write_text('\\begin{tabular}{'+cols+'}\n\\toprule\n'+' & '.join(headers)+r' \\'+'\n\\midrule\n'+'\n'.join(' & '.join(map(str,r))+r' \\' for r in rows)+'\n\\bottomrule\n\\end{tabular}\n')
for tr in traffic:
    table('v2_'+tr,'lrrrrrr',['Policy','PDR (\\%)','Mean (s)','P95 (s)','DMR (\\%)','Energy (J)','Overflow'],[[p,f'{r.delivery_rate_pct:.2f}',f'{r.mean_latency_s:.4f}',f'{r.p95_latency_s:.4f}',f'{r.deadline_miss_rate_pct:.3f}',f'{r.energy_j:.3f}',f'{r.overflow:.1f}'] for p in order for r in [M.loc[(tr,p)]]])
abl=['QDA V1','QDA arrival only','QDA batch only','QDA V2']
table('v2_ablation','llrrrr',['Traffic','Variant','DMR (\\%)','Energy (J)','PDR (\\%)','Mean (s)'],[[tr.capitalize(),p,f'{r.deadline_miss_rate_pct:.3f}',f'{r.energy_j:.3f}',f'{r.delivery_rate_pct:.2f}',f'{r.mean_latency_s:.4f}'] for tr in traffic for p in abl for r in [(O if p=='QDA V1' else M).loc[(tr,p)]]])
pa=pd.DataFrame(pairs); table('v2_paired','llrr',['Traffic','Metric','V2 $-$ V1','95\\% CI'],[[tr.capitalize(),label,f'{r["mean"]:.4f}',f'[{r.ci95_lower:.4f}, {r.ci95_upper:.4f}]'] for tr in traffic for m,label in [('deadline_miss_rate_pct','DMR (pp)'),('energy_j','Energy (J)'),('delivery_rate_pct','PDR (pp)'),('mean_latency_s','Mean (s)')] for r in [pa[(pa.traffic==tr)&(pa.baseline=='QDA V1')&(pa.metric==m)].iloc[0]]])
plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':120})
colors=['#64748b','#007f86','#d28a39']; short=['Always-on','125 ms','250 ms','500 ms','1000 ms','2000 ms','Queue-aware','QDA V2']
def save(fig,name):
    fig.savefig(F/(name+'.png'),dpi=220,bbox_inches='tight'); fig.savefig(F/(name+'.svg'),bbox_inches='tight'); plt.close(fig)
for m in list(metrics)[:6]:
    fig,ax=plt.subplots(figsize=(10,4.8)); x=np.arange(8)
    for i,tr in enumerate(traffic):
        z=s[(s.traffic==tr)&(s.metric==m)].set_index('policy').loc[order]; ax.bar(x+(i-1)*.25,z['mean'],.25,color=colors[i],label=tr.capitalize(),yerr=z.ci95_upper-z['mean'],capsize=2)
    ax.set_xticks(x,short,rotation=20,ha='right'); ax.set_ylabel(metrics[m]); ax.set_title('V2: '+metrics[m]+' across eight policies'); ax.grid(axis='y',alpha=.2); ax.legend(frameon=False,ncol=3); ax.set_ylim(bottom=0)
    fig.text(.5,.01,'20 seeds per group; 95% Student-t confidence intervals; D = 1 s, Q = 4.',ha='center',fontsize=9); fig.tight_layout(rect=[0,.045,1,1]); save(fig,'v2_'+m)
for m in ['deadline_miss_rate_pct','energy_j','delivery_rate_pct','mean_latency_s']:
    fig,ax=plt.subplots(figsize=(8,4.5)); x=np.arange(3)
    for i,p in enumerate(abl):
        vals=[(O if p=='QDA V1' else M).loc[(tr,p),m] for tr in traffic]; ci=[]
        for tr in traffic:
            z=(old if p=='QDA V1' else v); h=stats(z[(z.traffic==tr)&(z.policy==p)][m]); ci.append(h['ci95_upper']-h['mean'])
        ax.bar(x+(i-1.5)*.20,vals,.20,label=['V1','Arrival only','Batch only','V2'][i],color=['#64748b','#77b9b4','#d28a39','#087e83'][i],yerr=ci,capsize=2)
    ax.set_xticks(x,[tr.capitalize() for tr in traffic]); ax.set_ylabel(metrics[m]); ax.set_title('QDA ablation: '+metrics[m]); ax.set_ylim(bottom=0); ax.grid(axis='y',alpha=.2); ax.legend(frameon=False,ncol=4,loc='upper center',bbox_to_anchor=(.5,-.09)); fig.tight_layout(); save(fig,'ablation_'+m)
for tr in traffic:
    fig,ax=plt.subplots(figsize=(7.8,4.8));
    for p,lab in zip(order,short):
        r=M.loc[(tr,p)]; ax.scatter(r.energy_j,r.deadline_miss_rate_pct,marker='*' if p=='QDA V2' else 'o',s=180 if p=='QDA V2' else 55,label=lab)
    ax.set(xlabel='Estimated radio energy (J)',ylabel='Deadline miss rate (%)',title='V2 energy–deadline trade-off: '+tr.capitalize()+' traffic',ylim=(-4,105)); ax.grid(alpha=.2); ax.legend(frameon=False,bbox_to_anchor=(1.02,1),loc='upper left'); fig.tight_layout(); save(fig,'v2_tradeoff_'+tr)
print('Validation passed: 24 smoke, 600 final; 300 group statistics, 240 paired comparisons, 90 ablation contrasts, 13 figures.')
