"""Validate three-way turn codes against an adjudicated reference set."""
from collections import Counter
from prepare import getcsv
from decision import TAGS
from pathlib import Path
import argparse
def read(path):
    result={}
    for r in getcsv(path):
        tid=r['turn_id']
        if not tid or tid in result:raise ValueError('Empty or duplicate ID: '+tid)
        result[tid]={k:r[k].strip().upper() for k in TAGS}
        if not set(result[tid].values())<={'0','1','U'}:raise ValueError('Expected 0, 1, U at '+tid)
    if not result:raise ValueError('No records')
    return result
def alpha(pairs):
    n=2*len(pairs)
    c=Counter(x for pair in pairs for x in pair)
    if n<4 or len(c)<2:return None
    de=1-sum(v*(v-1) for v in c.values())/(n*(n-1))
    return 1-sum(a!=b for a,b in pairs)/len(pairs)/de
def ratio(a,b):return a/b if b else None
def show(x):return 'NA' if x is None else f'{x:.3f}'
def main():
    p=argparse.ArgumentParser()
    for k in ['coder_A','coder_B','consensus','model']:p.add_argument(k,type=Path)
    a=p.parse_args(); A,B,G,P=[read(v) for v in vars(a).values()]
    if not (A.keys()==B.keys()==G.keys()==P.keys()):raise SystemExit('ID sets differ')
    print('Rows = gold 0/1/U, columns = model 0/1/U. Unclear model answers on gold 1 count as missed positives.')
    for k in TAGS:
        pairs=[(A[t][k],B[t][k]) for t in G]
        matrix=Counter((G[t][k],P[t][k]) for t in G)
        tp=matrix['1','1'];fp=matrix['0','1'];fn=matrix['1','0']+matrix['1','U']
        print(k,'N',len(G),'alpha',show(alpha(pairs)),'gold_yes',tp+fn,'P',show(ratio(tp,tp+fp)),
              'R',show(ratio(tp,tp+fn)),'F1',show(ratio(2*tp,2*tp+fp+fn)),
              'model_U',sum(P[t][k]=='U' for t in G),'matrix',[[matrix[i,j] for j in '01U'] for i in '01U'])
if __name__=='__main__':main()
