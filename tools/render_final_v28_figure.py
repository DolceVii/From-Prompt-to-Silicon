from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
R=Path(__file__).resolve().parents[1];D=R/'docs';d=json.loads((D/'NLP_BUS_v28_Final_150min_20261226.json').read_text(encoding='utf-8'));rows=d['samples'];t=[r['elapsed_s']/60 for r in rows]
plt.rcParams.update({'font.family':'Times New Roman','font.size':10,'figure.dpi':180})
fig,axs=plt.subplots(3,1,figsize=(8.1,4.6),sharex=True)
axs[0].plot(t,[sum(r['host_received'].values()) for r in rows],label='Host',color='#333333');axs[0].plot(t,[sum(n['peer_completed'] for n in r['nodes'].values()) for r in rows],label='Peer',color='#777777',ls='--');axs[0].set_ylabel('Σύνολο');axs[0].legend(loc='upper left',frameon=False,ncol=2)
axs[1].plot(t,[r['host_recovered'] for r in rows],label='Ανακτήσεις host',color='#555555');axs[1].plot(t,[r['host_terminal'] for r in rows],label='Τελικές απώλειες',color='black',ls='--');axs[1].set_ylabel('Σύνολο');axs[1].legend(loc='upper left',frameon=False,ncol=2)
for n,style,col in [('Node1','-','#333333'),('Node2','--','#777777'),('Node3','-.','#111111')]:
 axs[2].plot(t,[r['nodes'][n]['stack_watermark_B'] for r in rows],label=n,ls=style,color=col)
axs[2].axhline(200,color='#999999',ls=':',label='Όριο 200 B');axs[2].set_ylabel('Watermark (B)');axs[2].set_ylim(180,365);axs[2].legend(loc='lower left',bbox_to_anchor=(0,0.12),ncol=4,frameon=False,fontsize=8)
for ax in axs:ax.grid(axis='y',color='#dddddd',ls=':');ax.set_xlim(0,150)
axs[2].set_xlabel('Χρόνος (min)');fig.subplots_adjust(left=.1,right=.98,top=.96,bottom=.12,hspace=.22);fig.savefig(D/'NLP_BUS_v28_Final_150min_20261226.png',dpi=180,facecolor='white')
