"""Package an explicitly approved static inventory. Fail on new unknown tracked paths."""
import argparse,json,os,re,shutil,subprocess
from pathlib import Path,PurePosixPath
from stage_release import allowed
from content_columns import OLD_PATH
def package(root,inventory,out):
    root,inventory,out=[Path(x).resolve() for x in (root,inventory,out)]
    if out.exists() or root in out.parents or root==out: raise ValueError('Use isolated output')
    public=json.loads(inventory.read_text(encoding='utf-8'))
    if not isinstance(public,list) or any(not isinstance(x,str) for x in public) or len(set(public))!=len(public): raise ValueError('Invalid inventory')
    tracked=set(subprocess.check_output(['git','-C',str(root),'ls-files','-z']).decode('utf-8').strip('\0').split('\0'))
    explicit=set(public); dynamic={k for k in tracked if allowed(k) or OLD_PATH.fullmatch(k)}
    selected=explicit|dynamic
    if not {'index.html','news/index.html','podcast/index.html','sitemap.xml'}<=selected: raise ValueError('Missing public entry')
    if (root/'CNAME').exists() and 'CNAME' not in selected: raise ValueError('Custom domain file not inventoried')
    control=lambda k:k.startswith(('site_source/','.github/')) or k in ('.gitignore','.gitattributes','README.md','LICENSE','LICENSE.md')
    unknown={k for k in tracked-selected if not control(k)}
    if unknown: raise ValueError('Unknown tracked files: '+', '.join(sorted(unknown)[:15]))
    for k in selected:
        pp=PurePosixPath(k); p=root/k
        if pp.is_absolute() or '..' in pp.parts or '\\' in k or control(k) or k not in tracked or root not in p.resolve().parents or not p.is_file() or p.is_symlink(): raise ValueError('Unsafe or absent public path: '+k)
        if any(x.startswith('.') for x in pp.parts) and k!='.nojekyll': raise ValueError('Hidden path')
    out.mkdir(parents=True)
    for k in selected:
        q=out/k; q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(root/k,q)
    return len(selected)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--inventory',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    print('Public files packaged:',package(a.root,a.inventory,a.output))

