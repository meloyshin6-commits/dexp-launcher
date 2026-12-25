"""Split Android 12 gfxinfo frame timestamps into intervals, in milliseconds.
Only complete, unflagged rows count. These are app-window timings, not HDMI.
"""
from pathlib import Path
from statistics import median
import math
import re
import sys

# FrameInfo.cpp names. Select by header so additions or OEM column order don't
# change the meaning of a duration. Never treat duration columns as timestamps.
PHASES = ("IntendedVsync", "HandleInputStart", "SyncQueued", "SyncStart",
          "IssueDrawCommandsStart", "SwapBuffersCompleted", "FrameCompleted")
NAMES = ("start_delay", "ui", "render_queue", "sync", "submit", "completion")


def measurements(lines):
    columns = None
    skipped = 0
    rows = []
    for line in lines:
        values = line.strip().rstrip(",").split(",")
        if values[0].startswith("---PROFILEDATA---"):
            columns = None
        elif values[0] == "Flags":
            columns = [values.index(k) for k in PHASES] if set(PHASES).issubset(values) else None
        elif columns and values[0].isdigit():
            try:
                times = [int(values[i]) for i in columns]
                if int(values[0]) or times[0] <= 0 or times != sorted(times):
                    skipped += 1
                    continue
                rows.append([(b-a)/1e6 for a,b in zip(times,times[1:])])
            except (IndexError, ValueError):
                skipped += 1
    return rows, skipped


def show(lines):
    rows, skipped = measurements(lines)
    print(f"Menu intervals complete={len(rows)} excluded={skipped}")
    if not rows:
        print("No complete timestamps available from gfxinfo")
        return
    for name, values in zip(NAMES, zip(*rows)):
        p95 = sorted(values)[math.ceil(len(rows)*.95)-1]
        print(f"Menu interval {name} p50ms={median(values):.2f} p95ms={p95:.2f}")


def compare(directory):
    """Use actual timestamps for percentiles, Android counters for jank.
    Do not average percentiles or select the better of the two runs.
    """
    for version in ('prior','home'):
        files=sorted(directory.glob('frames-'+version+'-*'))
        if len(files)!=2:
            raise ValueError('Two blocks required per variant')
        totals=[]
        late=count=0
        for block in files:
            report=block.read_text()
            measurements_ms,_=measurements(report.splitlines())
            if not measurements_ms:
                raise ValueError('Missing frame timestamps in '+block.name)
            totals.extend(sum(row) for row in measurements_ms)
            late+=int(re.search(r'Janky frames:\s+(\d+)',report).group(1))
            count+=int(re.search(r'Total frames rendered:\s+(\d+)',report).group(1))
        p95=sorted(totals)[math.ceil(.95*len(totals))-1]
        print(f'Paired result {version} samples={len(totals)} p50ms={median(totals):.2f} '
              f'p95ms={p95:.2f} late={late}/{count} ({late*100/count:.1f}%)')


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        # Deliberately reorder columns and include a flagged frame and a
        # missing completion event. Incomplete data cannot improve the result.
        data = [",".join(("Flags",)+PHASES[::-1]),
                "0,10000000,9000000,7000000,5000000,3000000,2000000,1000000,",
                "1,10000000,9000000,7000000,5000000,3000000,2000000,1000000,",
                "0,0,9000000,7000000,5000000,3000000,2000000,1000000,",
                "0,1,2,", "---PROFILEDATA---", "0,1,"]
        assert measurements(data) == ([[1., 1., 2., 2., 2., 1.]], 3)
        print("PASS reordered Android frame times and excluded incomplete rows")
    elif sys.argv[1:2]==['--compare']:
        compare(Path(sys.argv[2]))
    else:
        show(Path(sys.argv[1]).read_text().splitlines())
