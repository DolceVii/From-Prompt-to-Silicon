
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import rcParams
rcParams.update({'font.family':'Times New Roman','font.size':10,'axes.labelsize':10,'axes.titlesize':10,'figure.dpi':180})
D=Path(__file__).resolve().parents[1]/'docs'
d=json.loads((D/'NLP_BUS_E14_Validation_20261226.json').read_text(encoding='utf-8'));a=d['primary_summary'];sp=d['stress_summary'];rates=sorted(int(k) for k in a['by_rate']);x=list(range(len(rates)));w=.32
fig,axs=plt.subplots(2,1,figsize=(8.1,3.8))
for ax,key,label in [(axs[0],'first_losses','Πρώτες αστοχίες (%)'),(axs[1],'goodput_Bps','Useful B/s')]:
 for mode,off,col,label2 in [('ml',-w/2,'#777777','TinyML frozen'),('rule',w/2,'#d0d0d0','Κανόνας')]:
  vals=[a['by_rate'][str(r)][mode] for r in rates]
  y=[100*z[key]/z['requests'] if key=='first_losses' else z[key] for z in vals]
  b=ax.bar([j+off for j in x],y,w,color=col,edgecolor='#333333',label=label2)
  ax.bar_label(b,labels=[f"{z['first_losses']}/{z['requests']}" if key=='first_losses' else f'{v:.1f}' for z,v in zip(vals,y)],padding=2,fontsize=8)
 ax.set_ylabel(label);ax.set_xticks(x,[str(r) for r in rates]);ax.grid(axis='y',ls=':',color='#c4c4c4')
 ymax=max([p.get_height() for p in ax.patches] or [0]);ax.set_ylim(0,max(1.5 if key=='first_losses' else 1,ymax*1.25))
axs[0].legend(loc='lower left',bbox_to_anchor=(0,1.005),frameon=False,ncol=2,fontsize=9,borderaxespad=0)
axs[1].set_xlabel('Ρυθμός D8 (kbit/s)');fig.subplots_adjust(left=.1,right=.98,top=.88,bottom=.15,hspace=.35);fig.savefig(D/'NLP_BUS_E14_Policy_20261226.png',dpi=180,facecolor='white');plt.close(fig)
fig,axs=plt.subplots(1,2,figsize=(8.1,2.4))
names=['model','rule','online'];labels=['Frozen ML','Κανόνας','Online shadow'];colors=['#555555','#aaaaaa','#dddddd']
for ax,metric,title in [(axs[0],'brier','Brier'),(axs[1],'log_loss_clipped','Log loss')]:
 h=[a['prediction_scores']['heldout'][k][metric] for k in names];st=[sp['prediction_scores_complete_pairs_only'][k][metric] for k in names]
 b=ax.bar([0,1,2],h,.35,color=colors,edgecolor='#222222',label='Held-out')
 ax.bar_label(b,labels=[f'{v:.5f}' for v in h],fontsize=7,padding=2)
 if all(v is not None for v in st):
  b2=ax.bar([.38,1.38,2.38],st,.30,color=colors,edgecolor='#222222',hatch='///',label='Stress (πλήρη ζεύγη)')
  ax.bar_label(b2,labels=[f'{v:.5f}' for v in st],fontsize=7,padding=2)
  ax.set_xticks([.19,1.19,2.19],labels,fontsize=8)
 else:ax.set_xticks([0,1,2],labels,fontsize=8)
 ymax=max([z.get_height() for z in ax.patches]);ax.set_ylim(0,max(1e-5,ymax*1.35));ax.set_title(title);ax.grid(axis='y',ls=':',color='#ccc')
 handles,leg=ax.get_legend_handles_labels()
 if ax is axs[0]:ax.legend(loc='lower left',bbox_to_anchor=(0,1.12),fontsize=8,ncol=2,frameon=False,borderaxespad=0)
fig.subplots_adjust(left=.095,right=.98,top=.72,bottom=.18,wspace=.31);fig.savefig(D/'NLP_BUS_E14_Forecast_20261226.png',dpi=180,facecolor='white');plt.close(fig)
# Actual D8 safe probes. One exact waveform for each word, full records in dataset.
seen=set();rows=[]
for run in (d['primary'],d['stress']):
 for z in run.get('raw_captures',[]):
  if z.get('exact_match') and z['word'] not in seen:seen.add(z['word']);rows.append(z)
if rows:
 fig,axs=plt.subplots(len(rows),1,figsize=(8.1,3.8),sharex=True,squeeze=False);axes=axs[:,0]
 for ax,z in zip(axes,rows):
  edges=[t/16 for t in z['edges_ticks']];x=[-50]+edges+[edges[-1]+50];y=[1]+[i%2 for i in range(len(edges))]+[(len(edges)-1)%2]
  ax.step(x,y,where='post',color='#171717',linewidth=.75);ax.set_yticks([0,1]);ax.set_yticklabels(['LOW','HIGH']);ax.set_ylim(-.2,1.55)
  ax.set_ylabel(z['word'],rotation=0,labelpad=32,va='center',ha='center');ax.text(.99,.98,f"{z['count']} ακμές | CRC OK",ha='right',va='top',transform=ax.transAxes,fontsize=9);ax.grid(axis='x',ls=':',color='#c4c4c4')
 axes[-1].set_xlabel('Χρόνος από πρώτη κατερχόμενη ακμή (μs) | Timer1 16 MHz');axes[-1].set_xlim(-50,max(z['edges_ticks'][-1]/16 for z in rows)+50)
 fig.subplots_adjust(left=.18,right=.98,top=.98,bottom=.15,hspace=.22);fig.savefig(D/'NLP_BUS_E14_Waveforms_20261226.png',dpi=180,facecolor='white')
