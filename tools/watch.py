#!/usr/bin/env python3
"""Has every scheduled job saved since its last planned time?

    python3 -I tools/watch.py <clone> [--now 2026-12-24T08:26]

Reads status.json in the clone. Prints one line per job, starting OK or STOPPED, and ends with exit code 1 when a job is
STOPPED. The site audit runs this: it is another task than the runner, so it still speaks up when the runner is silent.
--now is the time in the place's time zone, for testing.
"""
import datetime as dt, json, os, sys
from zoneinfo import ZoneInfo

# job: (hours of the day it runs, weekday or None (Monday = 0), minutes it may take). Every run starts at minute 17.
JOBS = {'events sync': ((6, 9, 11, 14, 17, 19, 21), None, 60),
        'web scan': ((6, 14, 19), None, 90),
        'daily review': ((11,), None, 120),
        'weekly improvement': ((21,), 2, 180)}


def main():
    root = sys.argv[1]
    with open(os.path.join(root, 'place.json'), encoding='utf-8') as f:
        tz = ZoneInfo(json.load(f).get('tz') or 'America/Guatemala')
    now = dt.datetime.fromisoformat(sys.argv[sys.argv.index('--now') + 1]).replace(tzinfo=tz) if '--now' in sys.argv else dt.datetime.now(tz)
    try:
        with open(os.path.join(root, 'status.json'), encoding='utf-8') as f:
            runs = json.load(f)['runs']
    except Exception as e:
        print('STOPPED | all jobs | the save record cannot be read: ' + type(e).__name__)
        return 1
    bad = 0
    for job, (hours, weekday, allow) in JOBS.items():
        due = [t for back in range(9) for h in hours
               for t in [dt.datetime.combine(now.date() - dt.timedelta(days=back), dt.time(h, 17), tz)]
               if (weekday is None or t.weekday() == weekday) and t + dt.timedelta(minutes=allow) <= now]
        plan = max(due)
        try:
            last = dt.datetime.fromisoformat(str(runs[job]['at']).replace('Z', '+00:00')).astimezone(tz)
        except Exception:
            last = None
        ok = last is not None and last >= plan - dt.timedelta(minutes=5)
        bad += not ok
        said = last.strftime('%a %d %b %H:%M') if last else 'never'
        print(f"{'OK' if ok else 'STOPPED'} | {job} | last save {said} | planned {plan:%a %d %b %H:%M}")
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
