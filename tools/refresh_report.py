"""Compare the live data feeds against events.json and report drift.

Run:  python tools/refresh_report.py   (from the site root)

Checks the two machine-readable sources:
  - Visit Patrick County tourism feed (ImGoing)
  - Reynolds Homestead calendar (VT calendar widget)

Reports feed events with no counterpart on the site (NEW), site
entries sourced from a feed whose dates no longer line up (CHANGED),
and weekly/monthly series on the site that end within 30 days
(ENDING SOON). Purely read-only: prints a report, changes nothing.
See tools/SWEEP.md for the full weekly procedure.
"""
import json
import re
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

NY = ZoneInfo('America/New_York')
ENDING_SOON_DAYS = 30
ROOT = Path(__file__).resolve().parent.parent

IMGOING = ('https://api.imgoingcalendar.com/api/visitors/PatrickCoVA/events'
           '?page=1&limit=100&category=All&source=google&useFuzzyQuery=true&searchFields=name,address')
REYNOLDS = ('https://pamplinstorage.blob.core.windows.net/calendarwidget-v2/'
            'ec5e9b88-6d92-42e9-b794-0c87cdb5dab8.json')


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'patrickcounty.life refresh'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode('utf-8-sig'))


def norm(name):
    name = name.lower()
    name = re.sub(r'[^a-z0-9 ]+', ' ', name)
    drop = {'the', 'a', 'an', 'at', 'of', 'and', 'with', 'on', 'in', 'for', 'to'}
    return ' '.join(w for w in name.split() if w not in drop)


# Known feed titles -> site event ids (None = deliberately not listed:
# out-of-county, registered camps, or vendor-booth appearances)
ALIASES = {
    'willis gap open jam': 'willis-gap-open-jam',
    'rotary tap pints teachers': 'rotary-on-tap-2026-07-15',
    'third thursday stagecoach coffee home porch leaner interchangeable o': 'stagecoach-third-thursday-2026-07-16',
    'joint meeting patrick county chamber rotary club stuart connecting communities': 'rural-everywhere-2026-07-27',
    'wills gap golden oldies': 'willis-gap-golden-oldies',
    'patrick county fairgrounds': 'demolition-derby-2026',
    'homestead artisan series indigo shabori': 'indigo-shibori-2026-08-30',
    'indigo shabori homestead artisan series': 'indigo-shibori-2026-08-30',
    'storytime spencer penn centre': None,
    'build bot science camp': None,
    'art camp grace helms': None,
    'art camp reception': None,
    'career trailblazers': None,
    'superhero camp': None,
    'reynolds homestead market': None,
    'heritage sunday tours porch culture pickin porch': 'heritage-sunday-porch-2026-07-19',
    'little historians story activity historic porch': 'little-historians',
    'painting grace homestead artisan series': 'painting-with-grace-2026-07-26',
    'we impact virginia role community succession transition': 'we-impact-virginia-2026-07-08',
    'book bedazzing': 'book-bedazzled-2026-07-18',
    'employee handbook workforce law update lunch learn': 'lunch-and-learn-2026-08-18',
    'movies park i c dehart park': 'movies-at-the-park-2026-07-18',
    'coming home evening storytelling appalachian superstitions': 'coming-home-storytelling',
    'object permanence': 'object-permanence',
    'sunset market presents summer meadow summer celebration': 'summer-in-the-meadow-2026-08-15',
    'college older adults launch': 'coa-launch-2026-08-31',
    'patrick county nonprofit summit': 'nonprofit-summit-2026-11-07',
    'holiday arts crafts show': 'holiday-arts-crafts-2026-11-14',
    'victorian christmas open house': 'victorian-christmas-2026-12-13',
    'reynolds homestead advisory board meeting': None,
    '1 year celebration ribbon cutting naan stop': 'naan-stop-anniversary-2026-12-03',
    '2026 grand illumination': 'grand-illumination-2026-12-04',
    'friends fairy stone s new year s eve party': 'friends-fairy-stone-nye-2026',
    'lakeshore trail hike': 'lakeshore-trail-hike-2027-01',
    'pop up ornament gift tag workshop': 'ornament-workshop-2026-12-23',
}


def to_local_date(ts):
    dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo('UTC'))
    return dt.astimezone(NY).strftime('%Y-%m-%d')


def site_events():
    return json.load(open(ROOT / 'events.json', encoding='utf-8'))['events']


def site_dates(e):
    if 'date' in e:
        start = datetime.strptime(e['date'], '%Y-%m-%d')
        end = datetime.strptime(e.get('endDate', e['date']), '%Y-%m-%d')
        return {(start + timedelta(days=i)).strftime('%Y-%m-%d')
                for i in range((end - start).days + 1)}
    r = e.get('recurs', {})
    if 'dates' in r:
        return set(r['dates'])
    return None  # weekly/monthly rules: skip date comparison


def main():
    site = site_events()
    site_by_norm = {}
    for e in site:
        site_by_norm.setdefault(norm(e['title']), []).append(e)
    today = datetime.now(NY).strftime('%Y-%m-%d')

    feeds = []
    try:
        ig = fetch(IMGOING)
        feeds.append(('ImGoing/VisitPatrickCounty', [
            (ev.get('name', '').strip(),
             sorted({to_local_date(t['startTime']) for t in ev.get('eventTimes') or [] if t.get('startTime')}),
             (ev.get('eventLink') or '').strip())
            for ev in ig]))
    except Exception as ex:
        print('!! ImGoing feed failed:', ex)
    try:
        rh = fetch(REYNOLDS)
        feeds.append(('Reynolds Homestead', [
            (ev.get('title', '').strip(), sorted({to_local_date(ev['start'])}) if ev.get('start') else [], '')
            for ev in rh]))
    except Exception as ex:
        print('!! Reynolds feed failed:', ex)

    for src, items in feeds:
        print(f'=== {src} ===')
        for name, dates, link in items:
            future = [d for d in dates if d >= today]
            if not future:
                continue
            n = norm(name)
            if n in ALIASES:
                sid = ALIASES[n]
                if sid is None:
                    continue
                matches = [e for e in site if e['id'] == sid]
            else:
                matches = site_by_norm.get(n)
            if not matches:
                # fuzzy: try containment either way
                matches = [e for k, es in site_by_norm.items() for e in es
                           if norm(name) and (norm(name) in k or k in norm(name))]
            if not matches:
                print(f'  NEW: {name!r} on {", ".join(future[:6])}{" ..." if len(future) > 6 else ""} {link[:60]}')
                continue
            # A program can be split across several entries (e.g. one per
            # start time), so check the feed dates against all of them.
            all_dates = [site_dates(e) for e in matches]
            if None in all_dates:
                continue  # weekly/monthly rule: skip date comparison
            sd = set().union(*all_dates)
            missing = [d for d in future if d not in sd]
            if missing:
                ids = ', '.join(e['id'] for e in matches)
                print(f'  CHANGED: {name!r} feed has dates not on site: {", ".join(missing[:6])} (site id {ids})')
        print()

    # Weekly/monthly series whose end date is coming up: extend them if the
    # group still meets, so the calendar doesn't go quiet when they lapse.
    soon = (datetime.now(NY) + timedelta(days=ENDING_SOON_DAYS)).strftime('%Y-%m-%d')
    ending = sorted((e['recurs']['until'], e['id'], e['title']) for e in site
                    if 'until' in e.get('recurs', {}) and today <= e['recurs']['until'] <= soon)
    print(f'=== Series ending in the next {ENDING_SOON_DAYS} days ===')
    for until, sid, title in ending:
        print(f'  ENDING SOON: {title!r} last date {until} (site id {sid})')
    print()

    print('Done. NEW = consider adding; CHANGED = verify with the organizer;'
          ' ENDING SOON = extend if the group still meets.')


if __name__ == '__main__':
    main()
