import argparse, json
from .core import estimate_tokens, optimize_output, search_context, get_memory, get_stats

def main():
    p=argparse.ArgumentParser(prog='uto'); s=p.add_subparsers(dest='cmd',required=True)
    e=s.add_parser('estimate'); e.add_argument('file')
    o=s.add_parser('optimize'); o.add_argument('file'); o.add_argument('--project',default='')
    c=s.add_parser('search'); c.add_argument('workspace'); c.add_argument('query'); c.add_argument('--top',type=int,default=8)
    m=s.add_parser('memory'); m.add_argument('project'); m.add_argument('--scope',default='project'); m.add_argument('--query',default='')
    st=s.add_parser('stats'); st.add_argument('--days',type=int,default=30); st.add_argument('--project',default='')
    a=p.parse_args()
    if a.cmd=='estimate':
        from pathlib import Path
        t=Path(a.file).read_text(encoding='utf-8',errors='replace'); r={'characters':len(t),'estimated_tokens':estimate_tokens(t),'exact':False}
    elif a.cmd=='optimize':
        from pathlib import Path
        t=Path(a.file).read_text(encoding='utf-8',errors='replace'); v,met=optimize_output(t,a.project); r={'optimized_output':v,'metrics':met}
    elif a.cmd=='search': r=search_context(a.workspace,a.query,a.top)
    elif a.cmd=='memory': r=get_memory(a.project,a.scope,a.query)
    else: r=get_stats(a.days,a.project)
    print(json.dumps(r,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
