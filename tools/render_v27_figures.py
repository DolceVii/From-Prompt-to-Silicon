
from pathlib import Path
import json,itertools
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import rcParams
rcParams.update({'font.family':'Times New Roman','font.size':10,'axes.labelsize':10,'axes.titlesize':10,'figure.dpi':180})
D=Path(__file__).resolve().parents[1]/'docs'
d=json.loads((D/'NLP_BUS_E09_Validation_20261226.json').read_text(encoding='utf-8'))
# Same hardware, distinguish static conservative remainder from measured watermark.
fig,ax=plt.subplots(figsize=(8.1,1.95))
x=[0,1];w=.32
bound=[d['compiler_stack_audit'][str(v)]['conservative_unused_ram'] for v in (26,27)]
wm=[d['matched_stress'][f'v{v}']['summary']['min_stack'] for v in (26,27)]
for ds,off,c,label in [(bound,-w/2,'#777777','Υπόλοιπο βάσει compiler'),(wm,w/2,'#d0d0d0','Μετρημένο watermark')]:
 bars=ax.bar([i+off for i in x],ds,w,color=c,edgecolor='#303030',label=label)
 ax.bar_label(bars,fmt='%d B',padding=2)
ax.axhline(200,color='#333333',ls=':',lw=.8,label='Δυναμικό όριο 200 B');ax.set_ylabel('Bytes');ax.set_xticks(x,['v26','v27']);ax.set_ylim(0,max(bound+wm)*1.25)
ax.legend(loc='lower left',bbox_to_anchor=(0,1.005),ncol=3,fontsize=9,frameon=False,borderaxespad=0);ax.grid(axis='y',color='#cccccc',ls=':',lw=.5)
fig.subplots_adjust(left=.085,right=.98,top=.78,bottom=.18);fig.savefig(D/'NLP_BUS_v27_Stack_20261226.png',dpi=180,facecolor='white');plt.close(fig)
# Actual D8 edges, with a separate bounded/truncated capture where verified prefix.
r=d['matched_stress']['v27'];rows=[z for z in r['captures'] if z['kind']=='raw' and z.get('matched')]
cap=next((x for x in r['full_edge_cap'] if x.get('verified_prefix_bytes',0)>0),None)
if cap:rows.append({'word':'0x55 / CAP','count':cap['count'],'edges_ticks':list(itertools.accumulate(cap['deltas_ticks'])),'crc_ok':False})
fig,axs=plt.subplots(len(rows),1,figsize=(8.1,3.8),sharex=True,squeeze=False)
axes=axs[:,0]
for ax,z in zip(axes,rows):
 edges=[t/16 for t in z['edges_ticks']];x=[-50]+edges+[edges[-1]+50];y=[1]+[i%2 for i in range(len(edges))]+[(len(edges)-1)%2]
 ax.step(x,y,where='post',color='#171717',linewidth=.65);ax.set_yticks([0,1]);ax.set_yticklabels(['LOW','HIGH'],fontsize=8);ax.set_ylim(-.12,1.6);ax.set_ylabel(z['word'],rotation=0,labelpad=32,va='center',ha='center',fontsize=8)
 ax.text(.99,.98,f"{z['count']} ακμές | "+('CRC OK' if z['crc_ok'] else 'όριο, μη πλήρες'),ha='right',va='top',transform=ax.transAxes,fontsize=8)
 ax.grid(axis='x',linestyle=':',color='#c4c4c4')
axes[-1].set_xlabel('Χρόνος από πρώτη κατερχόμενη ακμή (μs) | Timer1 16 MHz')
axes[-1].set_xlim(-50,max(z['edges_ticks'][-1]/16 for z in rows)+50)
fig.subplots_adjust(left=.18,right=.98,top=.98,bottom=.15,hspace=.22);fig.savefig(D/'NLP_BUS_v27_Waveforms_20261226.png',dpi=180,facecolor='white')
