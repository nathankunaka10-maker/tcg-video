"""Re-render pin.png (current design) for kits built earlier, from their spec.json.

python tools/repin.py <folder with spec.json files> <product-assets checkout>
Writes <asset folder>/pin.png plus pin.json with pin text that names what is really in the file.
"""
import json, os, shutil, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import product_factory as f

src, dst = sys.argv[1:3]
done, missing = [], []
seen = set()
for root, _, files in sorted(os.walk(src)):
    if 'spec.json' not in files or os.path.basename(root) == 'free': continue
    slug = os.path.basename(root)
    if slug in seen: continue
    seen.add(slug)
    spec = json.load(open(os.path.join(root, 'spec.json')))['spec']
    for s, name in ((spec, slug), (f.sampler_spec(spec), slug + '-free')):
        out = os.path.join(dst, name)
        if not os.path.isdir(out): missing.append(name); continue
        with tempfile.TemporaryDirectory() as t:
            pdf = os.path.join(t, 'x.pdf'); f.build_pdf(s, pdf); f.build_images(s, pdf, t)
            shutil.copy(os.path.join(t, 'pin.png'), os.path.join(out, 'pin.png'))
        pages = [p.get('title', '') for p in s['pages']]
        if name.endswith('-free'):
            meta = {'pin_title': ('Free Printable ' + pages[1])[:100], 'free': True, 'pages': pages[:2]}
        else:
            meta = {'pin_title': s['title'][:100], 'free': False, 'pages': pages}
        json.dump(meta, open(os.path.join(out, 'pin.json'), 'w'), indent=1); done.append(name)
print('re-rendered', len(done), '| no asset folder', len(missing), missing[:5])
