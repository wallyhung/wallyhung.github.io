"""Build in staging; failed builds cannot replace a previous good preview."""
from pathlib import Path
import os, subprocess, tempfile, shutil, sys, json, xml.etree.ElementTree as ET

def build(source,destination,preview=True):
    source=Path(source).resolve(); destination=Path(destination).resolve()
    if destination==source or source in destination.parents: raise ValueError('Output must be outside source')
    destination.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix='build-stage-',dir=destination.parent))
    try:
        shutil.copytree(source/'assets',stage/'assets')
        env=dict(os.environ,OH_BUILD_OUT=str(stage),OH_PREVIEW='1' if preview else '0')
        process=subprocess.run([sys.executable,str(source/'build_site.py')],env=env,capture_output=True,text=True,encoding='utf-8')
        if process.returncode: raise RuntimeError(process.stderr)
        for path in ('news/index.html','podcast/index.html','sitemap.xml','login/index.html'):
            if not (stage/path).is_file(): raise ValueError('Incomplete build: '+path)
        sitemap=ET.parse(stage/'sitemap.xml')
        namespace = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
        locations = sitemap.findall('.//' + namespace + 'loc')
        if sitemap.getroot().tag != namespace + 'urlset' or not locations:
            raise ValueError('Invalid or empty sitemap')
        for loc in locations:
            from urllib.parse import urlsplit
            path=urlsplit(loc.text).path
            if path.endswith('/') and not (stage/path.lstrip('/')/'index.html').is_file():
                raise ValueError('Sitemap page missing: '+path)
        if destination.exists():
            # Never delete the prior good output. Preserve it next to the replacement.
            prior=destination.with_name(destination.name+'-previous')
            if prior.exists(): raise ValueError('Prior backup already exists; choose a fresh validation output')
            destination.rename(prior)
        stage.rename(destination)
        return destination
    except Exception:
        shutil.rmtree(stage)
        raise

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('--output',required=True); p.add_argument('--production-filter',action='store_true'); a=p.parse_args()
    print(build(Path(__file__).resolve().parents[1],a.output,not a.production_filter))
