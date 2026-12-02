"""Explainer reel (added 1 Dec 2026): animated motion-graphics diagram, no people, no AI imagery, no stock footage.
Voice: Edge TTS per beat (free, does not touch the Gemini quota), each beat padded/sped to its fixed window so captions and voice stay in sync.
If the voice fails the reel goes out music-only (the captions carry the story). Same call as render_proof(d, R)."""
import os, json, shutil, subprocess, asyncio, random

BEATS = [(0.2, 3.9), (4.2, 6.6), (6.7, 8.8), (8.9, 9.9), (10.0, 12.4), (12.5, 14.8), (15.0, 18.9)]
T = 19.0

def fmt(m):
    m = int(m); return '%02d:%02d' % ((m // 60) % 24, m % 60)

# Illustrative scenarios (labelled EXAMPLE SCENARIO on screen). No statistics, no claims about real businesses.
SCEN = [
    {'id': 'viewing', 'msg': 'Can I book a viewing?', 'who': 'agents', 'm0': 19 * 60 + 42, 'm2': 9 * 60 + 15},
    {'id': 'dentist', 'msg': 'Any appointment this week?', 'who': 'clinics', 'm0': 18 * 60 + 5, 'm2': 8 * 60 + 30},
    {'id': 'physio', 'msg': 'Do you have a slot Thursday?', 'who': 'clinics', 'm0': 21 * 60 + 15, 'm2': 8 * 60 + 50},
    {'id': 'quote', 'msg': 'Can you quote a boiler repair?', 'who': 'trades', 'm0': 17 * 60 + 50, 'm2': 8 * 60},
]
HOOKS = ['Watch one enquiry die.', 'This is how enquiries go cold.', 'Where one enquiry goes.']

def script(s, hook):
    t0, t1, t2 = fmt(s['m0']), fmt(s['m0'] + 2), fmt(s['m2'])
    # (caption html, spoken line) per beat; caption None = voice only
    return [
        (hook.upper().replace('.', '') + '.', '%s It arrives at %s.' % (hook, t0)),
        ('A competitor replies <span class=hl>two minutes later</span>.', 'A competitor replies two minutes later.'),
        ('You reply at <span class=hl>%s</span>.' % t2, 'You reply at %s.' % t2),
        ('Too late.', 'Too late.'),
        ('Same enquiry. Reply <span class=hl>drafted in seconds</span>.', 'Same enquiry. The reply is drafted in seconds.'),
        ('You press approve. <span class=hl>Booked.</span>', 'You press approve. Booked.'),
        (None, 'Comment audit, and I will show you where your enquiries get stuck.'),
    ]

def dur(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]).decode().strip())

def build_voice(R, lines, out):
    """One TTS clip per beat, fitted into its window; returns True if a voice track was made."""
    inputs, filt, labels = [], [], []
    for i, ((a, b), say) in enumerate(zip(BEATS, lines)):
        raw = 'beat%d.wav' % i
        if not R.edge_tts(say, raw):
            return False
        d, w = dur(raw), b - a
        tempo = min(max(d / w, 1.0), 1.4) if d > w else 1.0
        inputs += ['-i', raw]
        filt.append('[%d:a]aresample=44100,atempo=%.3f,atrim=0:%.2f,adelay=%d|%d[b%d]' % (i, tempo, w, int(a * 1000), int(a * 1000), i))
        labels.append('[b%d]' % i)
    fc = ';'.join(filt) + ';' + ''.join(labels) + 'amix=inputs=%d:normalize=0:duration=longest[a]' % len(labels)
    R.sh(['ffmpeg', '-y'] + inputs + ['-filter_complex', fc, '-map', '[a]', '-t', '%.2f' % T, '-ar', '24000', '-ac', '1', out])
    return True

async def shoot(cfg):
    from playwright.async_api import async_playwright
    shutil.rmtree('frames', ignore_errors=True); os.makedirs('frames')
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={'width': 1080, 'height': 1920})
        await pg.add_init_script('window.CFG=%s' % json.dumps(cfg))
        await pg.goto('file://' + os.path.abspath('explain_tpl.html'))
        fps = 30
        for i in range(int(T * fps)):
            await pg.evaluate('render(%f)' % (i / fps))
            await pg.screenshot(path='frames/f%04d.jpg' % i, type='jpeg', quality=90)
        await b.close()

def render_explain(d, R):
    os.makedirs('out', exist_ok=True)
    seen = [x.get('scenario') for x in R.RECENT[-6:] if x.get('scenario')]
    pool = [s for s in SCEN if s['id'] not in seen] or SCEN
    s = random.choice(pool); hook = random.choice(HOOKS)
    sc = script(s, hook)
    beats = [{'a': a, 'b': b, 'cap': c[0]} for (a, b), c in zip(BEATS, sc)]
    cfg = {'msg': s['msg'], 'm0': s['m0'], 'm2': s['m2'], 'beats': beats}
    print('explainer reel:', s['id'], '|', hook)
    asyncio.run(shoot(cfg))
    aud = 'narr.wav' if build_voice(R, [c[1] for c in sc], 'narr.wav') else None
    st0 = [a for a, b in BEATS]
    if aud:
        try:
            R.mix_voice_music(aud, T, 'mix.wav', st0); aud = 'mix.wav'
        except Exception as e:
            print('music under voice failed, voice only:', e)
    else:
        R.pick_music(T, 'music.wav'); aud = 'music.wav'
    cmd = ['ffmpeg', '-y', '-framerate', str(R.FPS), '-i', 'frames/f%04d.jpg', '-i', aud, '-c:a', 'aac', '-b:a', '160k', '-shortest',
           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', '-movflags', '+faststart', 'out/latest.mp4']
    R.sh(cmd)
    title = hook
    dd = dict(d); dd.update({'hook': title, 'points': ['A customer messages at %s' % fmt(s['m0']), 'The competitor answers first', 'A reply drafted in seconds, you approve'], 'title': title, 'series': 'BUILT IT', 'cover_title': title})
    R.make_post_cover(dd)
    fallback = (title + '\n\nSame enquiry, two outcomes. In the first, it waits until the morning. In the second, the reply is drafted in seconds and you approve it.\n\n'
                'Example scenario, not a real business.\n\nComment AUDIT and I will show you where your enquiries get stuck.\n\n#thecopygrind3r #automation #smallbusiness #aiautomation')
    cap = R.clean_caption(fallback)  # 2 Dec 2026: the generic caption writer ignored the scenario and invented claims; this caption is fixed and true
    json.dump({'date': d.get('date'), 'id': d.get('id'), 'caption': cap, 'caption_l1': cap.split('\n')[0][:120], 'audio_mode': 'voice' if aud == 'mix.wav' else 'music',
               'duration': T, 'narrated': aud == 'mix.wav', 'ai_clip': False, 'music': globals().get('MUSIC_USED') or getattr(R, 'MUSIC_USED', None), 'mode': 'explain', 'scenario': s['id'],
               'hook_style': 'explain', 'point_style': 'diagram', 'cover': os.path.exists('out/cover.jpg'), 'word_synced': False}, open('out/meta.json', 'w'))
    print('rendered explainer', T)
