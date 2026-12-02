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
    """2 Dec 2026 fix (Nathan: audio choppy and cut off, e.g. "drafted in s-"): each line is spoken IN FULL at its
    natural speed, silence trimmed, then laid end to end with natural pauses. Nothing is sped up or cut.
    The animation is time-warped to the voice instead (see warp()).
    Returns (starts, T_real) in seconds, or None if no voice could be made."""
    # Preferred: ONE take of the whole narration (natural flow and breathing between lines), then real word timings
    # (faster-whisper, same helper the proof/story reels use) tell us where each line starts.
    try:
        full = ' '.join(l.strip() for l in lines)
        if R.edge_tts(full, 'vo_full.wav'):
            R.sh(['ffmpeg', '-y', '-i', 'vo_full.wav', '-af', 'silenceremove=start_periods=1:start_threshold=-50dB,aresample=24000',
                  '-ac', '1', 'vo_full_c.wav'])
            d = dur('vo_full_c.wav'); Treal = round(BEATS[0][0] + d + 1.6, 2)
            al = R.align_words('vo_full_c.wav', lines, d + 0.5)
            if al:
                _, wts = al
                starts = [round(BEATS[0][0] + max(0.0, (w[0] if w else 0) - 0.06), 3) for w in wts]
                starts[0] = BEATS[0][0]
                if all(b > a + 0.3 for a, b in zip(starts, starts[1:])):
                    a0 = int(BEATS[0][0] * 1000)
                    R.sh(['ffmpeg', '-y', '-i', 'vo_full_c.wav', '-af', 'adelay=%d,apad=whole_dur=%.2f' % (a0, Treal),
                          '-t', '%.2f' % Treal, '-ar', '24000', '-ac', '1', out])
                    print('voice: one take, line starts from word timings', starts)
                    return starts, Treal
            print('voice: one-take alignment not usable, falling back to per-line clips')
    except Exception as e:
        print('voice: one-take failed, falling back to per-line clips:', e)
    clips = []
    for i, say in enumerate(lines):
        raw = 'beat%d.wav' % i
        if not R.edge_tts(say, raw):
            return None
        clean = 'beat%d_c.wav' % i
        R.sh(['ffmpeg', '-y', '-i', raw, '-af',
              'silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-55dB:start_silence=0.12,areverse,aresample=44100',
              '-ac', '1', clean])
        clips.append((clean, dur(clean)))
    # pause before each line: short inside a story, longer where the story turns ("Too late." and "Same enquiry.")
    gaps = [0.25, 0.35, 0.3, 0.3, 0.6, 0.35, 0.55]
    starts, cur = [], BEATS[0][0]
    for i, (_, d) in enumerate(clips):
        if i:
            # never squash a scene below 60% of its designed length, so the picture does not rush
            cur = max(cur + gaps[i], starts[-1] + 0.6 * (BEATS[i - 1][1] - BEATS[i - 1][0]))
        starts.append(round(cur, 3)); cur += d
    Treal = round(cur + 1.4, 2)  # let the CTA card breathe after the last word
    inputs, filt, labels = [], [], []
    for i, ((c, _), a) in enumerate(zip(clips, starts)):
        inputs += ['-i', c]
        filt.append('[%d:a]adelay=%d|%d[b%d]' % (i, int(a * 1000), int(a * 1000), i)); labels.append('[b%d]' % i)
    fc = ';'.join(filt) + ';' + ''.join(labels) + 'amix=inputs=%d:normalize=0:duration=longest,apad=whole_dur=%.2f[a]' % (len(labels), Treal)
    R.sh(['ffmpeg', '-y'] + inputs + ['-filter_complex', fc, '-map', '[a]', '-t', '%.2f' % Treal, '-ar', '24000', '-ac', '1', out])
    return starts, Treal

def warp(starts, Treal):
    """Real time -> animation time. Knots: each beat's designed start maps to where its line really starts in the voice."""
    kx = [0.0] + list(starts) + [Treal]
    ky = [0.0] + [a for a, b in BEATS] + [T]
    def f(x):
        for j in range(len(kx) - 1):
            if x <= kx[j + 1]:
                span = kx[j + 1] - kx[j]
                return ky[j] + (ky[j + 1] - ky[j]) * ((x - kx[j]) / span if span > 0 else 0)
        return T
    return f

async def shoot_with(cfg, tw=None, Tr=T):
    from playwright.async_api import async_playwright
    shutil.rmtree('frames', ignore_errors=True); os.makedirs('frames')
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={'width': 1080, 'height': 1920})
        await pg.add_init_script('window.CFG=%s' % json.dumps(cfg))
        await pg.goto('file://' + os.path.abspath('explain_tpl.html'))
        fps = 30
        for i in range(int(Tr * fps)):
            await pg.evaluate('render(%f)' % (tw(i / fps) if tw else i / fps))
            await pg.screenshot(path='frames/f%04d.jpg' % i, type='jpeg', quality=90)
        await b.close()

async def shoot_safe(cfg):
    clean = {k: v for k, v in cfg.items() if not k.startswith('_')}
    await shoot_with(clean, cfg.get('_warp'), cfg.get('_T', T))

def render_explain(d, R):
    os.makedirs('out', exist_ok=True)
    seen = [x.get('scenario') for x in R.RECENT[-6:] if x.get('scenario')]
    pool = [s for s in SCEN if s['id'] not in seen] or SCEN
    s = random.choice(pool); hook = random.choice(HOOKS)
    sc = script(s, hook)
    beats = [{'a': a, 'b': b, 'cap': c[0]} for (a, b), c in zip(BEATS, sc)]
    cfg = {'msg': s['msg'], 'm0': s['m0'], 'm2': s['m2'], 'beats': beats}
    print('explainer reel:', s['id'], '|', hook)
    vo = build_voice(R, [c[1] for c in sc], 'narr.wav')  # voice first, so the picture follows the voice
    aud = 'narr.wav' if vo else None
    if vo:
        st0, Tr = vo
        print('voice-led timing: starts', st0, 'length', Tr)
    else:
        st0, Tr = [a for a, b in BEATS], T
    run_cfg = dict(cfg); run_cfg['_T'] = Tr
    if vo: run_cfg['_warp'] = warp(st0, Tr)
    asyncio.run(shoot_safe(run_cfg))
    if aud:
        try:
            R.mix_voice_music(aud, Tr, 'mix.wav', st0); aud = 'mix.wav'
        except Exception as e:
            print('music under voice failed, voice only:', e)
    else:
        R.pick_music(Tr, 'music.wav'); aud = 'music.wav'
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
               'duration': Tr, 'narrated': aud == 'mix.wav', 'ai_clip': False, 'music': globals().get('MUSIC_USED') or getattr(R, 'MUSIC_USED', None), 'mode': 'explain', 'scenario': s['id'],
               'hook_style': 'explain', 'point_style': 'diagram', 'cover': os.path.exists('out/cover.jpg'), 'word_synced': False}, open('out/meta.json', 'w'))
    print('rendered explainer', Tr)
