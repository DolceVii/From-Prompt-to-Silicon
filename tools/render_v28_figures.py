
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import rcParams
rcParams.update({'font.family':'Times New Roman','font.size':10,'axes.labelsize':10,'axes.titlesize':10,'figure.dpi':180})
D=Path(__file__).resolve().parents[1]/'docs'
d=json.loads((D/'NLP_BUS_E11_E13_Validation_20261226.json').read_text(encoding='utf-8'))
# Matched actual useful work, paired by deterministic payload. Both sessions
# preserve the first attempts; no synthetic latency or extrapolated speedup.
fig,axs=plt.subplots(2,1,figsize=(8.1,3.8))
ax=axs[0];x=list(range(1,9))
def seq(rows,mode):return [next(z['elapsed_ms'] for z in p['runs'] if z['mode']==mode) for p in rows]
ax.plot(x,seq(d['copy_pairs'],'host'),color='#999999',marker='o',ms=3,label='Host αρχικό')
ax.plot(x,seq(d['copy_pairs'],'peer'),color='#222222',marker='s',ms=3,label='Peer 25 ms polling')
ax.plot(x,seq(d['optimized_copy_pairs'],'host'),color='#999999',linestyle='--',marker='^',ms=3,label='Host επανάληψη')
ax.plot(x,seq(d['optimized_copy_pairs'],'peer'),color='#222222',linestyle='--',marker='d',ms=3,label='Peer 100 ms')
ax.set_ylabel('SRAM latency (ms)');ax.set_xticks(x);ax.set_xlabel('Ζεύγος 32 B');ax.grid(axis='y',ls=':',color='#c4c4c4');ax.legend(loc='lower left',bbox_to_anchor=(0,1.005),ncol=4,fontsize=8,frameon=False,borderaxespad=0)
ax=axs[1];r=d['cpu_trials'];rates=[z['rate_kbit'] for z in r]
for k,fmt,col in [('local_host_rtt_ms','Τοπικό USB','#aaaaaa'),('host_remote_rtt_ms','Host→Node2','#777777'),('peer_dispatch_rtt_ms','Peer dispatch','#222222')]:
 ax.plot(rates,[z[k] for z in r],marker='o',ms=3,label=fmt,color=col)
ax.set_xlabel('Είσοδος TinyML (kbit/s)');ax.set_ylabel('RTT (ms)');ax.set_xticks(rates);ax.grid(axis='y',ls=':',color='#c4c4c4');ax.legend(loc='lower left',bbox_to_anchor=(0,1.005),ncol=3,fontsize=8,frameon=False,borderaxespad=0)
fig.subplots_adjust(left=.1,right=.98,top=.9,bottom=.15,hspace=.74);fig.savefig(D/'NLP_BUS_v28_Collaboration_20261226.png',dpi=180,facecolor='white');plt.close(fig)
# Actual safe broadcasts. First failed SRAM capture remains counted in data;
# only exact captures with known zero-address decode are plotted.
rows=[z for z in d['raw_captures'] if z.get('exact_match')]+[z for z in d['raw_repeat'] if z.get('exact_match')]
fig,axs=plt.subplots(len(rows),1,figsize=(8.1,3.8),sharex=True,squeeze=False)
axes=axs[:,0]
for ax,z in zip(axes,rows):
 edges=[t/16 for t in z['edges_ticks']];x=[-50]+edges+[edges[-1]+50];y=[1]+[i%2 for i in range(len(edges))]+[(len(edges)-1)%2]
 ax.step(x,y,where='post',color='#171717',linewidth=.75);ax.set_yticks([0,1]);ax.set_yticklabels(['LOW','HIGH']);ax.set_ylim(-.2,1.55)
 ax.set_ylabel(z['word'],rotation=0,labelpad=32,va='center',ha='center');ax.text(.99,.98,f"{z['count']} ακμές | CRC OK",ha='right',va='top',transform=ax.transAxes,fontsize=9);ax.grid(axis='x',ls=':',color='#c4c4c4')
axes[-1].set_xlabel('Χρόνος από πρώτη κατερχόμενη ακμή (μs) | Timer1 16 MHz');axes[-1].set_xlim(-50,max(z['edges_ticks'][-1]/16 for z in rows)+50)
fig.subplots_adjust(left=.18,right=.98,top=.98,bottom=.15,hspace=.22);fig.savefig(D/'NLP_BUS_v28_Waveforms_20261226.png',dpi=180,facecolor='white')
