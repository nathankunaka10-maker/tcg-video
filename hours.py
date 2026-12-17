"""Hours reel (added 17 Dec 2026, Nathan liked the "128 hours" test): the week as a grid of 168 hours, one message lands while
the business is closed. Pure code-drawn type and blocks: no people, no AI imagery, no stock, no voice. Shares the Wednesday
explainer slot with explain.py (they take turns, so the two formats can be compared). Same call as render_proof(d, R).
Every number on screen is computed from the scenario; scenarios are labelled "Example" on screen."""
import os, json, shutil, asyncio, random

T = 19.0
WEEK = [0, 1, 2, 3, 4]
# od = open days (0 = Monday), o/c = opening/closing hour, d/h/m = when the message lands (the next day must be an open day).
SCEN = [
    {'id': 'clinic', 'od': WEEK, 'o': 8, 'c': 17, 'd': 2, 'h': 20, 'm': 5, 'who': 'A patient writes.', 'label': 'Example: clinic, Mon to Fri, 8 to 17', 'cap': 'clinic'},
    {'id': 'agent', 'od': WEEK, 'o': 9, 'c': 18, 'd': 1, 'h': 21, 'm': 14, 'who': 'A buyer writes.', 'label': 'Example: estate agent, Mon to Fri, 9 to 18', 'cap': 'estate agent'},
    {'id': 'trades', 'od': WEEK, 'o': 8, 'c': 17, 'd': 0, 'h': 19, 'm': 40, 'who': 'A homeowner writes.', 'label': 'Example: installer, Mon to Fri, 8 to 17', 'cap': 'installer'},
    {'id': 'salon', 'od': [1, 2, 3, 4, 5], 'o': 9, 'c': 18, 'd': 3, 'h': 22, 'm': 10, 'who': 'A new client writes.', 'label': 'Example: salon, Tue to Sat, 9 to 18', 'cap': 'salon'},
    {'id': 'office', 'od': WEEK, 'o': 9, 'c': 17, 'd': 1, 'h': 21, 'm': 14, 'who': 'A customer writes.', 'label': 'Example: open Mon to Fri, 9 to 17', 'cap': 'business'},
]

def facts(s):
    op = len(s['od']) * (s['c'] - s['o'])
    wait = (24 - s['h']) * 60 - s['m'] + s['o'] * 60
    assert s['d'] + 1 in s['od'] and s['h'] >= s['c'], 'message must land after closing, the day before an open day'
    return op, 168 - op, wait

async def shoot(s):
    from playwright.async_api import async_playwright
    shutil.rmtree('frames', ignore_errors=True); os.makedirs('frames')
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('CHROME') or None)
        pg = await b.new_page(viewport={'width': 1080, 'height': 1920})
        await pg.add_init_script('window.CFG=%s' % json.dumps(s))
        await pg.goto('file://' + os.path.abspath('hours_tpl.html'))
        await pg.wait_for_function('window.READY===true', timeout=20000)
        for i in range(int(T * 30)):
            await pg.evaluate('render(%f)' % (i / 30))
            await pg.screenshot(path='frames/f%04d.jpg' % i, type='jpeg', quality=92)
        await b.close()

def turn(recent):
    """True when it is this format's turn in the shared explainer slot."""
    last = [x.get('mode') for x in recent if x.get('mode') in ('explain', 'hours')]
    return not last or last[-1] != 'hours'

def render_hours(d, R):
    os.makedirs('out', exist_ok=True)
    want = os.environ.get('SCENARIO', '').strip()
    seen = [x.get('scenario') for x in R.RECENT if x.get('mode') == 'hours'][-len(SCEN) + 1:]
    pool = [s for s in SCEN if s['id'] == want] or [s for s in SCEN if s['id'] not in seen] or SCEN
    s = random.choice(pool); op, shut, wait = facts(s)
    print('hours reel:', s['id'], op, 'open', shut, 'closed, wait', wait, 'min')
    asyncio.run(shoot(s))
    R.sh(['ffmpeg', '-y', '-framerate', '30', '-i', 'frames/f%04d.jpg', '-i', 'assets/hours/sound.m4a', '-c:a', 'copy', '-t', str(T),
          '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-movflags', '+faststart', 'out/latest.mp4'])
    shutil.copy('frames/f0000.jpg', 'out/cover.jpg')  # the hook is complete on the first frame
    cap = R.clean_caption(
        '%d hours a week, nobody picks up.\n\nTake a %s open %d hours a week. A message that lands in the evening waits %d hours and %d minutes for a first reply, '
        'and the person who sent it can ask someone else in the meantime.\n\nI build the part that has a reply ready a minute later.\n\nExample hours, not a real business.\n\n'
        'Comment AUDIT and I will show you where your enquiries wait.\n\n#thecopygrind3r #smallbusiness #automation #leadgeneration' % (shut, s['cap'], op, wait // 60, wait % 60))
    # audio_mode 'sfx' keeps this video's own sound: the Reel publisher only swaps in a trending track for 'music'.
    json.dump({'date': d.get('date'), 'id': d.get('id'), 'caption': cap, 'caption_l1': cap.split('\n')[0][:120], 'audio_mode': 'sfx', 'duration': T, 'narrated': False,
               'ai_clip': False, 'music': 'hours_sfx', 'mode': 'hours', 'scenario': s['id'], 'hook_style': 'hours', 'point_style': 'grid', 'cover': True, 'word_synced': False}, open('out/meta.json', 'w'))
    print('rendered hours reel', T)
