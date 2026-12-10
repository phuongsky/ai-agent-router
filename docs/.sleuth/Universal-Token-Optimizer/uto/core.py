from __future__ import annotations
import fnmatch, json, math, os, re, sqlite3, time
from pathlib import Path
from typing import Iterable

TEXT_EXTS={'.cs','.cshtml','.razor','.csproj','.sln','.json','.xml','.config','.md','.txt','.py','.ps1','.sql','.js','.ts','.tsx','.jsx','.yml','.yaml','.toml','.ini','.sh','.bat','.cmd','.resx','.gitignore'}
SKIP_DIRS={'.git','.vs','bin','obj','node_modules','.venv','venv','packages','dist','build','__pycache__','.next'}
SECRET_NAMES={'.env','.env.local','secrets.json','credentials.json','id_rsa','id_ed25519'}
CRITICAL=re.compile(r'(?i)(\b(error|exception|fatal|failed|failure|traceback|assert|warning|warn|denied|timeout|timed out|deadlock|stack trace|build failed|test failed)\b|\b\d+\s+(failed|errors?)\b|\bFAIL\b|\[ERR\])')
STACK=re.compile(r'(?i)(^\s*at\s+.+\(.+\)|^\s*---\s*End of stack trace|^Traceback|^\s*File ".+", line \d+)')
PROGRESS=re.compile(r'(?i)(^\s*(restore|determining projects|checking|downloading|progress|compiling|building)\.\.\.|^\s*\d{1,3}%\s|^\s*\[\s*\d+%\s*\])')

def estimate_tokens(text:str)->int:
    # Heuristic only. Actual tokenization depends on provider/model/language.
    return math.ceil(len(text)/4)

def data_home()->Path:
    base=os.environ.get('LOCALAPPDATA') or str(Path.home()/'.local'/'share')
    p=Path(base)/'UTO'/'data'; p.mkdir(parents=True,exist_ok=True); return p

def stats_db()->Path:
    p=data_home()/'uto_stats.sqlite3'
    with sqlite3.connect(p) as c:
        c.execute("CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts REAL, tool TEXT, project TEXT, input_chars INTEGER, output_chars INTEGER, input_tokens INTEGER, output_tokens INTEGER, saved_tokens INTEGER, details TEXT)")
    return p

def record_stat(tool:str, project:str, original:str, optimized:str, details:dict|None=None):
    db=stats_db(); it=estimate_tokens(original); ot=estimate_tokens(optimized)
    with sqlite3.connect(db) as c:
        c.execute('INSERT INTO events(ts,tool,project,input_chars,output_chars,input_tokens,output_tokens,saved_tokens,details) VALUES(?,?,?,?,?,?,?,?,?)',
          (time.time(),tool,project,len(original),len(optimized),it,ot,max(0,it-ot),json.dumps(details or {},ensure_ascii=False)))
    return {'input_tokens_estimate':it,'output_tokens_estimate':ot,'saved_tokens_estimate':max(0,it-ot),'reduction_percent':round((1-len(optimized)/max(1,len(original)))*100,2)}

def safe_workspace(root:str)->Path:
    p=Path(root).expanduser().resolve()
    if not p.exists() or not p.is_dir(): raise ValueError(f'Workspace does not exist or is not a directory: {p}')
    allowed=os.environ.get('UTO_WORKSPACES','').strip()
    if allowed:
        roots=[Path(x.strip()).expanduser().resolve() for x in allowed.split(os.pathsep) if x.strip()]
        if not any(p==r or r in p.parents for r in roots):
            raise PermissionError(f'Workspace is outside UTO_WORKSPACES allow-list: {p}')
    return p

def is_skipped(p:Path)->bool:
    relparts={x.lower() for x in p.parts}
    return bool(relparts & SKIP_DIRS) or p.name.lower() in SECRET_NAMES or p.is_symlink()

def optimize_output(text:str, project:str=''):
    if not text: return '', {'reason':'empty input','preserved_critical_lines':0,'removed_lines':0}
    lines=text.splitlines(); seen=set(); out=[]; removed=0; critical_count=0
    for idx,line in enumerate(lines):
        stripped=line.strip()
        if not stripped:
            # Collapse runs of blank lines without removing all separation.
            if out and out[-1] != '': out.append('')
            else: removed += 1
            continue
        critical=bool(CRITICAL.search(line) or STACK.search(line))
        if critical:
            out.append(line); critical_count += 1; continue
        if PROGRESS.search(line): removed += 1; continue
        # Collapse repeated non-critical lines, but never deduplicate critical evidence.
        key=stripped
        if key in seen:
            removed += 1; continue
        seen.add(key); out.append(line)
    while out and not out[-1].strip(): out.pop()
    optimized='\n'.join(out)
    # Fail safe: if output appears to contain critical indicators not retained, return original.
    original_critical=[x for x in lines if CRITICAL.search(x) or STACK.search(x)]
    retained=optimized.splitlines()
    if any(x not in retained for x in original_critical):
        optimized=text
        return optimized, {'reason':'fail-safe: critical line preservation check failed; returned original','preserved_critical_lines':len(original_critical),'removed_lines':0}
    metrics=record_stat('optimize_output',project,text,optimized,{'removed_lines':removed,'critical_lines':critical_count})
    return optimized, {'reason':'safe line filtering and duplicate collapse','preserved_critical_lines':critical_count,'removed_lines':removed,**metrics}

def search_context(workspace:str, query:str, max_results:int=8, max_chars:int=1800, include_globs:list[str]|None=None):
    root=safe_workspace(workspace)
    terms=[t.lower() for t in re.findall(r'[\w.-]{2,}',query) if t.strip()]
    if not terms: raise ValueError('Query must contain at least one searchable term.')
    results=[]; scanned=0
    for p in root.rglob('*'):
        if not p.is_file() or is_skipped(p) or p.suffix.lower() not in TEXT_EXTS: continue
        rel=p.relative_to(root).as_posix()
        if include_globs and not any(fnmatch.fnmatch(rel,g) for g in include_globs): continue
        try:
            if p.stat().st_size>1_000_000: continue
            content=p.read_text(encoding='utf-8',errors='ignore')
            if '\x00' in content[:2000]: continue
        except OSError: continue
        scanned+=1; lines=content.splitlines()
        for i,line in enumerate(lines):
            low=line.lower(); score=sum(low.count(t) for t in terms)
            if score:
                start=max(0,i-3); end=min(len(lines),i+4)
                snippet='\n'.join(f'{j+1}: {lines[j]}' for j in range(start,end))
                results.append({'path':rel,'line':i+1,'score':score,'snippet':snippet[:max_chars]})
    results.sort(key=lambda x:(-x['score'],x['path'],x['line']))
    selected=results[:max(1,min(max_results,30))]
    record_stat('search_context',str(root),query, query, {'files_scanned':scanned,'matches':len(results),'savings_not_applicable':True})
    return {'workspace':str(root),'query':query,'files_scanned':scanned,'matches_found':len(results),'results':selected,'note':'Read-only lexical search; snippets are references, not a complete semantic analysis.'}

def get_memory(project:str, scope:str='project', query:str='', limit:int=10):
    base=data_home()/'memory'; base.mkdir(parents=True,exist_ok=True)
    # project name is treated as a label, never as a path.
    safe=re.sub(r'[^A-Za-z0-9_.-]+','_',project).strip('._') or 'default'
    candidates=[base/f'{safe}.jsonl']
    if scope in ('session','all'): candidates += sorted(base.glob(f'{safe}.session.*.jsonl'),reverse=True)
    if scope=='all': candidates=sorted(base.glob(f'{safe}*.jsonl'))
    rows=[]; q=query.lower().strip()
    for f in candidates:
        if not f.exists(): continue
        try:
            for raw in f.read_text(encoding='utf-8').splitlines():
                if not raw.strip(): continue
                item=json.loads(raw)
                hay=' '.join(str(item.get(k,'')) for k in ('content','tags','title')).lower()
                if not q or q in hay or any(t in hay for t in q.split()): rows.append(item)
        except (OSError,json.JSONDecodeError): continue
    rows.sort(key=lambda x:str(x.get('updated_at','')),reverse=True)
    return {'project':project,'scope':scope,'count':min(len(rows),max(1,min(limit,50))),'items':rows[:max(1,min(limit,50))],
            'memory_directory':str(base),'note':'Read-only retrieval. Add/edit memory JSONL manually; secrets must never be stored.'}

def get_stats(days:int=30, project:str=''):
    db=stats_db(); since=time.time()-max(1,min(days,3650))*86400
    with sqlite3.connect(db) as c:
        c.row_factory=sqlite3.Row
        sql='SELECT tool,COUNT(*) calls,SUM(input_tokens) input_tokens,SUM(output_tokens) output_tokens,SUM(saved_tokens) saved_tokens,SUM(input_chars) input_chars,SUM(output_chars) output_chars FROM events WHERE ts>=?'
        args=[since]
        if project: sql+=' AND project=?'; args.append(project)
        sql+=' GROUP BY tool ORDER BY saved_tokens DESC'
        rows=[dict(r) for r in c.execute(sql,args)]
        totals=c.execute('SELECT COUNT(*),COALESCE(SUM(input_tokens),0),COALESCE(SUM(output_tokens),0),COALESCE(SUM(saved_tokens),0) FROM events WHERE ts>=?'+(' AND project=?' if project else ''),args).fetchone()
    return {'period_days':days,'project_filter':project or None,'calls':totals[0],'input_tokens_estimate':totals[1],'output_tokens_estimate':totals[2],'saved_tokens_estimate':totals[3],'by_tool':rows,'database':str(db),'note':'Estimates based on chars/4; these are not provider billing records.'}
