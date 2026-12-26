from pathlib import Path
import json,bisect
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import rcParams
rcParams.update({'font.family':'Times New Roman','font.size':10,'axes.labelsize':10,'axes.titlesize':10,'figure.dpi':180})
D=Path(__file__).resolve().parents[1]/'docs'
d=json.loads((D/'NLP_BUS_Correction_Validation_20261226.json').read_text(encoding='utf-8'))
fig,axes=plt.subplots(3,1,figsize=(8.1,3.8),sharex=True)
for ax,z in zip(axes,d['trace']['raw_edge_regression']):
    # Actual falling/rising Timer1 capture; the first falling edge establishes t=0.
    edges=[x/16 for x in z['edges_ticks']]
    x=[-50]+edges+[edges[-1]+50]; y=[1]+[i%2 for i in range(len(edges))]+[(len(edges)-1)%2]
    ax.step(x,y,where='post',color='#171717',linewidth=.75)
    ax.set_yticks([0,1]);ax.set_yticklabels(['LOW','HIGH']);ax.set_ylim(-.2,1.55)
    ax.set_ylabel(z['word'],rotation=0,labelpad=32,va='center',ha='center')
    ax.text(.99,.98,f"{z['count']} ακμές | CRC OK",ha='right',va='top',transform=ax.transAxes,fontsize=9)
    ax.grid(axis='x',linestyle=':',color='#c4c4c4')
axes[-1].set_xlabel('Χρόνος από πρώτη κατερχόμενη ακμή (μs) • Timer1 16 MHz')
axes[-1].set_xlim(-50,max(z['edges_ticks'][-1]/16 for z in d['trace']['raw_edge_regression'])+50)
fig.subplots_adjust(left=.18,right=.98,top=.98,bottom=.15,hspace=.22)
fig.savefig(D/'NLP_BUS_v25_Waveforms_20261226.png',dpi=180,facecolor='white')
