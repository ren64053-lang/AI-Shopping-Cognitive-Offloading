"""Join adjudicated turn codes. Never replace unknown codes with zero."""
from pathlib import Path
from collections import defaultdict,Counter
from prepare import getcsv,savecsv
from decision import TAGS
import argparse
def read_labels(path,ids):
    output={}
    for r in getcsv(path):
        tid=r['turn_id']
        if tid not in ids or tid in output: raise ValueError('Wrong split or duplicate ID: '+tid)
        codes={k:r[k].strip().upper() for k in TAGS}
        if not set(codes.values())<={'0','1','U'}:raise ValueError('Use 0, 1, U for all six tags: '+tid)
        if codes['E']=='0' and '1' in list(codes.values())[1:]:
            raise ValueError('Resolve E=0 with positive task code: '+tid)
        output[tid]=codes
    if set(output)!=ids: raise ValueError('Missing %d labels; complete the split first.'%len(ids-output.keys()))
    return output
def build(sessions,turns,labels,active):
    groups=defaultdict(list)
    for row in turns:groups[row['sid']].append(labels[row['turn_id']])
    counts=Counter(); output=[]
    required=set('EFIR'+active)
    for s in sessions:
        rows=groups[s['sid']]
        if len(rows)!=int(s['n_turn']):raise ValueError('Missing turns: '+s['sid'])
        if not s['sat_share']: counts['no_Y']+=1;continue
        if any(r[k]=='U' for r in rows for k in required):
            counts['unresolved']+=1;continue
        rr=[r for r in rows if r['E']=='1']
        n=len(rr)
        if n==0: counts['no_eligible']+=1;continue
        r=dict(sid=s['sid'],sat_share=s['sat_share'],n_eligible=n)
        for k in 'FIR'+active:
            r[k.lower()+'_rate']=sum(o[k]=='1' for o in rr)/n
        r['a_any']=sum(any(o[k]=='1' for k in 'FIR') for o in rr)/n
        for k in ['agent_good','footwear','outerwear','tops','n_turn','n_valid','n_sat','n_empty','n_conflict','strict_share','found','user_text_id','dialogue_id']:
            r[k]=s[k]
        output.append(r);counts['included']+=1
    return output,counts
def main():
    p=argparse.ArgumentParser()
    p.add_argument('work',type=Path);p.add_argument('split',choices=['dev','test','main','early'])
    p.add_argument('final_labels',type=Path)
    p.add_argument('--extra',choices=['none','M','T','MT'],required=True,help='Select after validation; no outcome-driven variable selection.')
    a=p.parse_args()
    turns=[r for r in getcsv(a.work/'turn_ratings.csv') if r['split']==a.split]
    sessions=[r for r in getcsv(a.work/'sessions.csv') if r['split']==a.split]
    labels=read_labels(a.final_labels,{r['turn_id'] for r in turns})
    extra='' if a.extra=='none' else a.extra
    data,flow=build(sessions,turns,labels,extra)
    print('Mutually exclusive counts, in order: no_Y, unresolved, no_eligible, included',dict(flow))
    if not data:raise SystemExit('No complete sessions. Review labels.')
    columns=['f_rate','i_rate','r_rate']+[k.lower()+'_rate' for k in extra]+['sat_share','agent_good','footwear','outerwear','tops']
    prefix=a.split+'_'+a.extra
    savecsv(a.work/(prefix+'_audit.csv'),data)
    numeric=[{k:r[k] for k in columns} for r in data]
    constants=[k for k in columns if len({float(r[k]) for r in numeric})<2]
    if constants:raise SystemExit('Constant variables: '+','.join(constants)+'. No new SmartPLS table created.')
    savecsv(a.work/(prefix+'_smartpls.csv'),numeric)
    print('SmartPLS rows and audit rows have the same order. Do not treat them as unique people.')
if __name__=='__main__':main()
