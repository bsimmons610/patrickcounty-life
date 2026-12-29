# Weekly sweep

How the calendar is kept current. A scheduled Claude Code session runs this
every Wednesday morning (after The Enterprise's Tuesday paper), starting from
`main`. It commits to its own working branch; the owner reviews the summary
and decides whether to merge into `main` (which publishes the site).

**Window:** today through the end of next month.

**Network:** the sources below need the "patrickcounty-life" cloud
environment, which allows exactly these hosts. If a host is refused, say so
in the summary - don't change environment settings.

## 1. Run the drift report

```
python3 tools/refresh_report.py
```

It reads the Visit Patrick County tourism feed and the Reynolds Homestead
feed, and prints:

- **NEW** - feed events not on the site
- **CHANGED** - site entries whose feed dates moved
- **ENDING SOON** - weekly/monthly series on the site that end within 30 days

## 2. Sweep the sources

| Source | Where | Notes |
|---|---|---|
| Fairy Stone State Park | `https://www.dcr.virginia.gov/state-parks/events?park=2013-10-18-21-10-41-00007&start=MM/DD/YYYY&end=MM/DD/YYYY` | Ranger programs. Each event page (`state-parks/event?id=...`) lists its other dates. |
| Patrick County Chamber | `https://www.patrickchamber.com/events.cfm`; detail pages `extra.cfm?eventID=N` | Main source for library, clubs, businesses, Hometown Christmas. "Normally occurs" listings have no year - check the pattern. |
| The Enterprise | `https://theenterprise.net/feed/` (also `/feed/?s=term`) | Excerpts only: full articles are behind a login. Don't try to get around it. "Community Calendar" posts come out Tuesdays. |
| Town of Stuart | `https://stuartva.org/wp-json/tribe/events/v1/events?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD` | Town Council and Town events. |
| Patrick County government | iCal `https://www.co.patrick.va.us/common/modules/iCalendar/iCalendar.aspx?feed=calendar&catID=23`; RSS `https://www.co.patrick.va.us/RSSFeed.aspx?ModID=58&CID=All-calendar.xml` | Board of Supervisors, Planning Commission, EDA, Tourism Council, CPMT. |
| Public schools | `https://www.patrick.k12.va.us/ICalendarHandler?calendarId=18378`; School Board page `.../division_information/patrick_county_school_board/<YEAR>_meeting_calendar` | Breaks, early dismissals, School Board. If the two disagree, the School Board's own schedule wins. |
| PCHS sports | `https://www.maxpreps.com/va/stuart/patrick-county-cougars/<sport>/schedule/` (girls: `<sport>/girls/schedule/`) | In-season sports, home games only (football also lists away games). |
| Reynolds Homestead | `https://reynoldshomestead.vt.edu/calendar.html` | Mostly covered by the feed. |

Not readable from here: Facebook, villaappalaccia.com, auberge.com
(Primland), individual school websites.

## 3. Rules

- **Patrick County only.** Skip Spencer/Henry County, Martinsville, Floyd,
  and North Carolina events, even when a Patrick County source lists them.
  One exception: **Mabry Mill** stays on the calendar. It's on the Blue Ridge
  Parkway just over the Floyd County line, with a Meadows of Dan address
  (the owner decided this in December 2026).
- **Check the weekday.** Organizers recycle last year's text ("Sunday,
  December 14" on a 2026 event that is really Sunday, Dec 13). Trust the
  structured date, and confirm the weekday matches.
- **Public meetings:** add only dates the body has posted, or that follow a
  published standing rule (Town Council: third Wednesday, 6 PM). The Board of
  Supervisors adopts its year's schedule in January.
- **Cancellations:** keep the entry, prefix the title `CANCELED: `, and say
  why and per whom.
- **Conflicting sources:** keep what's there and mention it in the summary.
- **ENDING SOON series:** extend about a month when a source still lists the
  group, or its standing schedule is clear; otherwise list it in the summary.
- **Volunteers:** add `volunteer` only when the organizer asked for help.
- **Featured:** reserve `featured: true` for the biggest upcoming events
  (parade, festivals); past ones drop off on their own.

## 4. Edit events.json

Load and save with Python so the diff stays clean:

```python
data = json.load(open('events.json', encoding='utf-8'))
...
open('events.json', 'w', encoding='utf-8').write(
    json.dumps(data, indent=2, ensure_ascii=False) + '\n')
```

- Field order: `id, title, category, date, endDate, recurs, time, endTime,
  venue, town, description, link, volunteer, volunteerLink, featured`.
- Use `date` (with optional `endDate`) **or** `recurs`: `{"dates": [...]}`,
  `{"freq": "weekly", "day", "from", "until"}`, or
  `{"freq": "monthly", "week": 1-4 or "last", "day", "from", "until"}`.
- Each entry has one start time, so split a program whose time varies by date
  into separate entries.
- Categories: Community, Sports, Family, Arts & Culture, Live Music, Outdoors,
  Food & Farm, Festivals, Holiday.
- Write descriptions from the source; don't add facts it doesn't state.
- When a site title differs from a feed title, add it to `ALIASES` in
  `tools/refresh_report.py` so it doesn't show as NEW next week.

## 5. Validate

- Unique ids; every entry has `date` or `recurs`, not both; valid dates and
  `HH:MM` times; known categories; `https://` links.
- Expand any new monthly rule and check it lands on the intended weekdays.
- Re-run `tools/refresh_report.py`: no NEW or CHANGED left unexplained.
- Delete `tools/__pycache__/` before committing.

## 6. Commit and report

Commit to the session's working branch and push it. **Do not push to
`main`** - the owner merges after reviewing.

The owner reads the summary on a phone, so keep it short:

- how many entries were added and updated, with the highlights
- anything flagged: conflicts, guesses, cancellations
- sources that couldn't be read
- ENDING SOON series that weren't extended, and why
- end by asking whether to merge into `main`
