"""Train a tiny binomial logistic regression from measured link packets.
No synthetic observations. Fixed-point model is exported for the AVR.
"""
import csv,math,json,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
CENTER=54
Q=256

def sigmoid(z):
    if z>=0:return 1/(1+math.exp(-z))
    e=math.exp(z);return e/(1+e)

def load():
    with (ROOT/'ml/link_measurements.csv').open() as f:return [(int(r['rate_kbit']),int(r['ok']),int(r['total']),r['split']) for r in csv.DictReader(f)]

def train(rows):
    a,b=0.0,0.0
    # Newton iterations, small L2 penalty on slope for stable extrapolation.
    for _ in range(50):
        ga=gb=haa=hab=hbb=0.0
        for rate,ok,n,split in rows:
            if split!='train':continue
            x=(rate-CENTER)/4; p=sigmoid(a+b*x);d=ok-n*p;w=n*p*(1-p)
            ga+=d;gb+=d*x;haa+=w;hab+=w*x;hbb+=w*x*x
        gb-=.1*b;hbb+=.1;det=haa*hbb-hab*hab
        da=(ga*hbb-gb*hab)/det;db=(gb*haa-ga*hab)/det
        a+=da;b+=db
        if abs(da)+abs(db)<1e-10:break
    return round(a*Q),round(b*Q/4)

def lut():return [round(1000*sigmoid((i-32)/4)) for i in range(65)]
def infer(rate,a,b,table):
    z=a+b*(rate-CENTER)
    if z<=-2048:return table[0]
    if z>=2048:return table[-1]
    idx=(z+2048)//64;frac=(z+2048)%64
    return (table[idx]*(64-frac)+table[idx+1]*frac+32)//64

def main():
    rows=load();a,b=train(rows);table=lut();
    hdr='// Generated from ml/link_measurements.csv by tools/train_link_model.py.\n#define NLP_ML_CENTER 54\n#define NLP_ML_A_Q8 '+str(a)+'\n#define NLP_ML_B_Q8 '+str(b)+'\n#define NLP_ML_ID 1\nstatic const uint16_t nlp_ml_lut[65] PROGMEM={'+','.join(map(str,table))+'};\n'
    (ROOT/'src/app/link_model.h').write_text(hdr,encoding='ascii')
    model={'model':'binomial logistic regression','input':'D8 rate in integer kbit/s','center':CENTER,'intercept_q8':a,'slope_per_kbit_q8':b,'lut':table,'train_packets':sum(n for _,_,n,s in rows if s=='train'),'validation_packets':sum(n for _,_,n,s in rows if s=='validation'),'predictions':{str(k):infer(k,a,b,table) for k in (12,24,36,48,50,52,54,56,60,64,80,100)}}
    (ROOT/'ml/link_model.json').write_text(json.dumps(model,indent=2),encoding='utf-8');print(json.dumps(model,indent=2))
if __name__=='__main__':main()
