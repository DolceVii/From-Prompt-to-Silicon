from pathlib import Path
import json,binascii,itertools,bisect
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import rcParams
rcParams.update({'font.family':'Times New Roman','font.size':10,'axes.labelsize':10,'axes.titlesize':10,'figure.dpi':180})
D=Path(__file__).resolve().parents[1]/'docs'
d=json.loads((D/'NLP_BUS_Review_Validation_20261226.json').read_text(encoding='utf-8'));s=d['summary']['sram'];m=d['summary']['ml']
fig,axs=plt.subplots(1,3,figsize=(8.1,2.7))
ax=axs[0];b=ax.bar(['Host','Peer'],[s['host_median_ms'],s['peer_median_ms']],color=['#ccc','#777'],edgecolor='#222');ax.bar_label(b,fmt='%.1f',padding=3,fontsize=9);ax.set_title('16 ίδια ζεύγη SRAM');ax.set_ylabel('Median RTT (ms)');ax.set_ylim(0,280);ax.grid(axis='y',ls=':',alpha=.4)
ax=axs[1];b=ax.bar(['Host','Peer'],[s['host_wins'],s['peer_wins']],color=['#ccc','#777'],edgecolor='#222');ax.bar_label(b,padding=3,fontsize=9);ax.set_title('24 ανταγωνιστικές CAS');ax.set_ylabel('Νικητές');ax.set_ylim(0,19);ax.grid(axis='y',ls=':',alpha=.4)
ax=axs[2];v=[m['discordant'][k]['first_losses'] for k in ('ml','rule')];b=ax.bar(['TinyML','Κανόνας'],v,color=['#777','#ccc'],edgecolor='#222');ax.bar_label(b,labels=[f'{z}/72' for z in v],padding=3,fontsize=9);ax.set_title('3 ζεύγη διαφορετικής\nαπόφασης, 52 kbit/s');ax.set_ylabel('Πρώτες αστοχίες');ax.set_ylim(0,19);ax.grid(axis='y',ls=':',alpha=.4)
fig.subplots_adjust(left=.095,right=.98,top=.81,bottom=.18,wspace=.50);fig.savefig(D/'NLP_BUS_Review_Experiments_20261226.png',dpi=180,facecolor='white');plt.close(fig)
rows=[z for z in d['ml']['raw_captures'] if z.get('exact_match')];assert len(rows)==3
fig,axs=plt.subplots(len(rows),1,figsize=(8.1,3.8),sharex=True)
for ax,z in zip(axs,rows):
 edges=list(itertools.accumulate(z['deltas_ticks']));assert edges==z['edges_ticks']
 def level(t):return 1-(bisect.bisect_right(edges,t)&1)
 ticks=z['ticks_per_bit']; data=bytes(sum(level(t+(1.5+i)*ticks)<<i for i in range(8)) for t in z['byte_start_ticks'])
 assert data==bytes.fromhex(z['frame_hex']) and data[3:14]==bytes(11) and binascii.crc_hqx(data[1:-2],0xffff)==int.from_bytes(data[-2:],'little')
 e=[t/16 for t in edges];x=[-40]+e+[e[-1]+40];y=[1]+[i%2 for i in range(len(e))]+[(len(e)-1)%2]
 ax.step(x,y,where='post',color='#171717',linewidth=.75);ax.set_yticks([0,1],['LOW','HIGH']);ax.set_ylim(-.2,1.55)
 ax.set_ylabel(z['word'],rotation=0,labelpad=32,va='center',ha='center');ax.text(.99,.97,f"{z['count']} ακμές | CRC OK",ha='right',va='top',transform=ax.transAxes,fontsize=9);ax.grid(axis='x',ls=':',color='#c4c4c4')
axs[-1].set_xlabel('Χρόνος από πρώτη ακμή (μs) | Timer1 16 MHz, D8 48 kbit/s');axs[-1].set_xlim(-40,max(z['edges_ticks'][-1]/16 for z in rows)+40)
fig.subplots_adjust(left=.18,right=.98,top=.98,bottom=.15,hspace=.22);fig.savefig(D/'NLP_BUS_Review_Waveforms_20261226.png',dpi=180,facecolor='white');plt.close(fig)
print('3/3 reconstructed exact broadcast frames and CRC; review figures generated')

