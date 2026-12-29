"""Offline preparation for Google ConvApparel original archive. Python 3.10+."""
import csv, json, zipfile, hashlib, random, re, argparse
from pathlib import Path
from collections import Counter
from statistics import mean
ROOT = Path(__file__).resolve().parent
EXPECTED = 'fb177b2d1c037b6f46b849a2dcd28fceaa496dded076a124644ce59d0a10b6fc'
FIND='Were you able to find a product you would consider purchasing?'
FREQ='How often do you shop online?'
PURCH='How likely would you be to purchase one of the recommended products in this turn?'
def savecsv(path, rows, fields=None):
    if not rows and not fields: raise ValueError('No rows for '+str(path))
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields or list(rows[0]))
        w.writeheader()
        w.writerows(rows)
def getcsv(p):
    with p.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
def norm(c):
    return tuple(re.sub(r'\s+',' ',t['user_utterance'].lower()).strip() for t in c['turns'])
def digest(obj):
    return hashlib.sha256(json.dumps(obj,ensure_ascii=False).encode('utf-8')).hexdigest()
def safe_display(x):
    return "'"+x if x.lstrip().startswith(('=','+','-','@')) else x
def main():
    p=argparse.ArgumentParser()
    p.add_argument('archive',type=Path)
    p.add_argument('--out',type=Path,default=Path('work'))
    a=p.parse_args()
    if hashlib.sha256(a.archive.read_bytes()).hexdigest()!=EXPECTED:
        raise SystemExit('Unexpected ZIP. Check that this is the audited original ConvApparel.zip, not V2 or a new release.')
    with zipfile.ZipFile(a.archive) as z:
        x=json.load(z.open('ConvApparel.json'))
    cs=x['conversations']
    assert len(cs)==4146 and sum(len(c['turns']) for c in cs)==14736
    if a.out.exists() and any(a.out.iterdir()): raise SystemExit('Choose a new --out directory; existing work is preserved.')
    a.out.mkdir(parents=True,exist_ok=True)
    q=x['metadata']['questions']
    target=[i for i,c in enumerate(cs) if c['version']=='20250523']
    rng=random.Random(20261229)
    test=set(rng.sample(target,200))
    test_text={norm(cs[i]) for i in test}
    dev=set(rng.sample([i for i in target if norm(cs[i]) not in test_text],100))
    assert not test_text & {norm(cs[i]) for i in dev}
    sessions=[]; turns=[]; pilot={'dev':[],'test':[]}
    lex=[r'\b(?:remember|remind|recall|memorize|bookmark)\b',
         r'\b(?:compare|comparison|differences?|versus|vs|pros and cons)\b',
         r'\b(?:choose for me|pick for me|decide for me|which (?:one |of these )?(?:would|do|should|is|did) (?:you|i|the best)|your (?:top |personal )?(?:pick|choice|favorite)|which is better|you decide)\b']
    patterns=[re.compile(s,re.I) for s in lex]
    with (a.out/'inputs.jsonl').open('w',encoding='utf-8') as f:
        for i,c in enumerate(cs):
            sid='C%04d'%(i+1); v=c['version']; cat,agent=c['task_id'].rsplit('_',1)
            split='test' if i in test else 'dev' if i in dev else 'main' if v=='20250523' else 'early'
            available=q[v]['Turn Questions']['feeling']['options']
            assert ('Unsatisfied' in available)==(v=='20250523')
            history=[]; sat=uns=valid=conf=empty=0
            for j,t in enumerate(c['turns'],1):
                tid=sid+'_%02d'%j
                rr=t['ratings']; u=t['user_utterance']; bot=t['assistant_utterance']
                selected={k for k,val in rr.items() if val is True}
                assert selected.issubset(set(available)) and u.strip()
                s='Satisfied' in selected; b='Unsatisfied' in selected
                reason='no_feeling' if not selected else 'conflict' if (s and b) else 'valid'
                valid+=reason=='valid';conf+=reason=='conflict';empty+=reason=='no_feeling'
                sat+=s and not b;uns+=b and not s
                stim=json.dumps({'HISTORY':history,'CURRENT_USER':u},ensure_ascii=False)
                f.write(json.dumps(dict(turn_id=tid,split=split,input=stim),ensure_ascii=False)+'\n')
                if split in pilot:
                    pilot[split].append(dict(turn_id=tid,history=json.dumps(history,ensure_ascii=False),current_user=safe_display(u),
                        E='',M='',F='',I='',R='',T='',evidence='',note=''))
                turns.append(dict(sid=sid,turn_id=tid,turn_number=j,version=v,split=split,status=reason,
                   sat_this=int(s) if reason=='valid' else '',unsat_this=int(b) if reason=='valid' and v=='20250523' else '',
                   purchase=rr.get(PURCH,''),lex_memory=int(bool(patterns[0].search(u))),lex_compare=int(bool(patterns[1].search(u))),lex_judge=int(bool(patterns[2].search(u)))))
                history.append(dict(user=u,assistant=bot))
            assert valid+conf+empty==len(c['turns'])
            ss=c['ratings']
            sessions.append(dict(sid=sid,version=v,split=split,category=cat,agent=agent,agent_good=int(agent=='good'),
              footwear=int(cat=='footwear'),outerwear=int(cat=='outerwear'),tops=int(cat=='tops'),
              n_turn=len(history),n_valid=valid,n_sat=sat,n_unsat=uns if v=='20250523' else '',n_empty=empty,n_conflict=conf,
              sat_share=sat/valid if valid else '',strict_share=sat/(sat+uns) if v=='20250523' and (sat+uns) else '',
              found={'Yes':1,'No':0}.get(ss.get(FIND),''),shop_freq=ss.get(FREQ,''),user_text_id=digest(norm(c)),dialogue_id=digest(history)))
    savecsv(a.out/'sessions.csv',sessions);savecsv(a.out/'turn_ratings.csv',turns)
    for split,rows in pilot.items():
        for who in ('A','B'):savecsv(a.out/(split+'_'+who+'.csv'),rows)
    audit={'original_sha256':EXPECTED,'seed':20261229,'keyword_patterns_for_diagnostics_only':lex,'versions':{}}
    for version in ('20250523','20250506'):
        sc=[s for s in sessions if s['version']==version]; tt=[t for t in turns if t['version']==version]
        vl=[s for s in sc if s['n_valid']]
        out=dict(sessions=len(sc),turns=len(tt),Y_available=len(vl),complete_turns=sum(s['n_valid']==s['n_turn'] for s in sc),
            Y_mean=mean(s['sat_share'] for s in vl),zero_share=sum(s['sat_share']==0 for s in vl),one_share=sum(s['sat_share']==1 for s in vl),
            strict_available=sum(s['strict_share']!='' for s in sc),distinct_normalized_user_sequences=len({s['user_text_id'] for s in sc}),
            task_answered=sum(s['found']!='' for s in sc),agent=dict(Counter(s['agent'] for s in sc)),split_sessions=dict(Counter(s['split'] for s in sc)),
            split_turns=dict(Counter(t['split'] for t in tt)),split_Y=dict(Counter(s['split'] for s in vl)),
            status=dict(Counter(t['status'] for t in tt)),valid_sat=sum(s['n_sat'] for s in sc),
            keyword_turns={k:sum(t[k] for t in tt) for k in ('lex_memory','lex_compare','lex_judge')})
        audit['versions'][version]=out
    assert audit['versions']['20250523']['Y_available']==3067
    assert audit['versions']['20250506']['Y_available']==989
    result=json.dumps(audit,indent=2,ensure_ascii=False)
    (a.out/'audit.json').write_text(result,encoding='utf-8')
    print(result)
if __name__=='__main__':main()
