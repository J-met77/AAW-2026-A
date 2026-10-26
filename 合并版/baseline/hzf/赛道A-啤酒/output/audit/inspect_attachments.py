# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Read-only independent attachment audit; outputs only audit directory."""
from pathlib import Path
import hashlib,json
import numpy as np
import pandas as pd
from openpyxl import load_workbook
P=Path(__file__).resolve().parents[3]/'题目/初赛赛题/赛道A/附件'
O=Path(__file__).resolve().parent
out={}
for name in ['1.csv','2.csv','3.xlsx','4.csv','5.csv','6.csv','7.csv','8.xlsx','数据说明.txt']:
 out[name]={'sha256':hashlib.sha256((P/name).read_bytes()).hexdigest()}
for i in [1,2,4,5,6,7]:
 d=pd.read_csv(P/('%s.csv'%i));out[str(i)+'.csv'].update(shape=list(d.shape),columns=list(d.columns),missing=int(d.isna().sum().sum()))
a=pd.read_csv(P/'1.csv').set_index('beer');b=pd.read_excel(P/'8.xlsx',sheet_name='Calibrated chemical dataset').set_index('beer')
rows=[]
for c in b.select_dtypes('number').columns:
 if c not in a or c=='beer_id':continue
 x=a[c].astype(float); y=b[c].reindex(a.index).astype(float); m=x.notna()&y.notna()&(y>0)
 rows.append({'column':c,'positive_pairs':int(m.sum()),'max_abs_log10_error':float(np.max(np.abs(x[m]-np.log10(y[m])))),'max_abs_ln_error':float(np.max(np.abs(x[m]-np.log(y[m])))),'max_abs_raw_error':float(np.max(np.abs(x[m]-y[m]))),'calibrated_zero_count':int((y==0).sum()),'calibrated_min':float(y.min()),'calibrated_max':float(y.max())})
pd.DataFrame(rows).to_csv(O/'transform_evidence.csv',index=False)
t=pd.read_excel(P/'8.xlsx',sheet_name='Sensory thresholds');t.to_csv(O/'threshold_reference.csv',index=False)
n=pd.read_excel(P/'8.xlsx',sheet_name='Sensory names');n.to_csv(O/'sensory_names.csv',index=False)
w=load_workbook(P/'3.xlsx',data_only=False)
out['3.xlsx']['sheets']=w.sheetnames
out['3.xlsx']['summary_cells']={str(c.coordinate):c.value for row in w['summary'] for c in row if c.value is not None}
out['3.xlsx']['beer1_nonempty']={str(c.coordinate):c.value for row in w['beer_1'] for c in row if c.value is not None}
for i in [4,7]:
 d=pd.read_csv(P/('%s.csv'%i));out[str(i)+'.csv']['beer_unique']=bool(d.beer.is_unique);out[str(i)+'.csv']['beer_matches_1']=bool(d.beer.tolist()==a.index.tolist())
base={c.coordinate:c.value for row in w['beer_1'] for c in row if c.value is not None and c.coordinate!='S3'}
out['3.xlsx']['all_cards_identical_except_beer_number']=all({c.coordinate:c.value for row in w[s] for c in row if c.value is not None and c.coordinate!='S3'}==base for s in w.sheetnames[:-1])
r2=pd.read_csv(P/'2.csv',index_col=0);r5=pd.read_csv(P/'5.csv',index_col=0);r6=pd.read_csv(P/'6.csv',index_col=0)
x=a.drop(columns=['beer_id','tasting_category_fine']);y=pd.read_csv(P/'4.csv').set_index('beer').loc[a.index].drop(columns=['beer_id','tasting_category_fine'])
# Explicit semantic order: file 5 puts carbonation before aftertaste and body.
y=y[list(y.columns[:46])+['co2','aftertaste','body','overall']]
indices=[list(r2.columns).index(c) for c in r6.index]
checks={}
for method in ['spearman','pearson']:
 for key,actual,ref in [('2',x.corr(method=method).to_numpy(),r2.to_numpy()),('5',y.corr(method=method).to_numpy(),r5.to_numpy()),('6',pd.concat([x.iloc[:,indices],y],axis=1).corr(method=method).iloc[:44,44:].to_numpy(),r6.to_numpy())]:
  err=abs(actual-ref);checks[key+'_'+method]={'max_abs':float(np.nanmax(err)),'mae':float(np.nanmean(err))}
(O/'correlation_checks.json').write_text(json.dumps(checks,indent=2))
(O/'attachment_evidence.json').write_text(json.dumps(out,ensure_ascii=False,indent=2,default=str))
print(pd.DataFrame(rows).to_string(index=False))
print('\nDEFECT REFERENCES\n',t[t.astype(str).apply(lambda x:x.str.contains('diacet|DMS|Dimethyl|nonenal|4VG|vinyl|stale',case=False)).any(axis=1)].to_string(index=False))
print('\nSENSORY sources',n.groupby('dataset').size().to_dict())
print('\n3 summary first cells',list(out['3.xlsx']['summary_cells'].items())[:12])
print('\n3 beer1 nonempty',out['3.xlsx']['beer1_nonempty'])
