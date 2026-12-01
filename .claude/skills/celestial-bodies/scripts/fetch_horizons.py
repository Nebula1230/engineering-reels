"""Fetches heliocentric ecliptic state vectors (AU) from NASA JPL Horizons for Voyager 1 and the planets.
  python3 data/fetch_horizons.py   -> data/<name>.csv  (jd, date, x, y, z)
"""
import json, os, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
API = 'https://ssd.jpl.nasa.gov/api/horizons.api'
BODIES = {  # Horizons ids
    'voyager1': ('-31', '1977-09-06', '2026-12-31', '2 d'),
    'mercury': ('199', '2025-01-01', '2026-01-01', '2 d'),
    'venus':   ('299', '2025-01-01', '2026-01-01', '3 d'),
    'earth':   ('399', '1977-09-06', '2026-12-31', '2 d'),
    'mars':    ('499', '2025-01-01', '2027-01-01', '4 d'),
    'jupiter': ('599', '1977-09-06', '1990-01-01', '5 d'),
    'saturn':  ('699', '1977-09-06', '2007-01-01', '10 d'),
    'uranus':  ('799', '1940-01-01', '2026-12-31', '30 d'),
    'neptune': ('899', '1900-01-01', '2066-01-01', '60 d'),
}
for name, (cmd, start, stop, step) in BODIES.items():
    q = {'format': 'json', 'COMMAND': f"'{cmd}'", 'EPHEM_TYPE': "'VECTORS'", 'CENTER': "'500@10'",
         'START_TIME': f"'{start}'", 'STOP_TIME': f"'{stop}'", 'STEP_SIZE': f"'{step}'", 'VEC_TABLE': "'1'",
         'OUT_UNITS': "'AU-D'", 'REF_PLANE': "'ECLIPTIC'", 'CSV_FORMAT': "'YES'", 'OBJ_DATA': "'NO'"}
    with urllib.request.urlopen(API + '?' + urllib.parse.urlencode(q), timeout=120) as r:
        res = json.load(r)['result']
    body = res.split('$$SOE')[1].split('$$EOE')[0].strip().splitlines()
    with open(os.path.join(HERE, f'{name}.csv'), 'w') as fh:
        fh.write('jd,date,x,y,z\n')
        for line in body:
            p = [c.strip() for c in line.split(',')]
            fh.write(f"{p[0]},{p[1].replace('A.D. ', '').split(' ')[0]},{p[2]},{p[3]},{p[4]}\n")
    print(f'{name:8s} {len(body):6d} rows  {start} -> {stop}')
