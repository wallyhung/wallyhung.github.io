"""Prepare a patch directory, never deploy or overwrite unrelated pages."""
from pathlib import Path
import json, shutil, xml.etree.ElementTree as ET
from urllib.parse import urlsplit

NS = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
LEGACY_NS = '{http://www.sitemaps.org/schemas/sitemap/0.0}'


def sitemap_rows(path):
    root = ET.parse(path).getroot()
    if root.tag not in (NS + 'urlset', LEGACY_NS + 'urlset'):
        raise ValueError(f'Invalid sitemap root: {path}')
    for node in root.iter():
        if node.tag.startswith(LEGACY_NS):
            node.tag = NS + node.tag[len(LEGACY_NS):]
    rows = {}
    for row in root:
        loc = row.findtext(NS + 'loc')
        if row.tag != NS + 'url' or not loc or not loc.strip():
            raise ValueError(f'Invalid sitemap URL: {path}')
        rows[loc] = row
    if not rows:
        raise ValueError(f'Empty sitemap: {path}')
    return rows

def export(preview,latest_public,output):
    preview=Path(preview).resolve();latest_public=Path(latest_public).resolve();output=Path(output).resolve()
    if output.exists(): raise ValueError('Choose a new output directory')
    if output in (preview,latest_public) or preview in output.parents or latest_public in output.parents:
        raise ValueError('Output must be isolated')
    rows = sitemap_rows(latest_public / 'sitemap.xml')
    preview_rows = sitemap_rows(preview / 'sitemap.xml')
    for loc, row in preview_rows.items():
        path = urlsplit(loc).path
        if path.startswith(('/news/', '/podcast/')):
            rows[loc] = row
    manifest=[];output.mkdir(parents=True)
    for section in ('news','podcast'):
        for page in (preview/section).rglob('index.html'):
            rel=page.relative_to(preview)
            target=output/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(page,target);manifest.append(rel.as_posix())
    merged = ET.Element(NS + 'urlset')
    merged.extend(rows.values())
    ET.register_namespace('', NS[1:-1])
    ET.ElementTree(merged).write(output/'sitemap.xml',encoding='utf-8',xml_declaration=True)
    manifest.append('sitemap.xml')
    (output/'content-overlay-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    return manifest

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--preview',required=True);p.add_argument('--latest-public',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    print(json.dumps(export(a.preview,a.latest_public,a.output)))
