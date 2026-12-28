"""Build demo/tossim_data.js for the TOSSIM tab of the live demo (demo/index.html).

Replays seed 42 of the TinyOS/TOSSIM experiments (60 s, D = 1 s, Q = 4) from
the raw event logs. Nothing in tossim/ is changed.

    QDA V1          reproduction/tossim/results_batch/seed_42/<traffic>/policy_3.log
                    (V1 reproduction logs, kept outside Git)
    QDA V2,         reproduction/tossim/results_v2_seed42/{core,extra}/seed_42/<traffic>/
    Always-on,      (seed 42 rerun of the unchanged V2 code with run_v2.py in the
    Fixed 250 ms     recorded TinyOS image, kept outside Git)

Every run is parsed with the same rules as validate_traffic.py, analyze_results.py,
run_v2.py and analyze_energy.py, and the totals are checked against the published
seed-42 rows (tossim/v2_analysis/data/*.csv) before anything is written.

    python demo/build_tossim_data.py
"""
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V1_DIR = ROOT / 'reproduction/tossim/results_batch/seed_42'
V2_DIR = ROOT / 'reproduction/tossim/results_v2_seed42'
PUB = ROOT / 'tossim/v2_analysis/data'
OUT = ROOT / 'demo/tossim_data.js'

SEED = 42
HORIZON_NS = 60 * 10**9
DEADLINE_NS = 10**9
TICKS = 1024                                    # TMilli ticks per second
P_ON_MW, P_OFF_MW, E_WAKE_MJ = 60.0, 0.06, 0.1  # analyze_energy.py
N_SENSORS, Q_CAP = 20, 4
TRAFFIC = ['low', 'high', 'bursty']

# key: (label, log path per traffic, published csv, published policy name)
POLICIES = {
    'qda_v1':   ('QDA V1', lambda tr: V1_DIR / tr / 'policy_3.log',
                 'tossim_main_fixed.csv', 'Proposed'),
    'qda_v2':   ('QDA V2', lambda tr: V2_DIR / 'core/seed_42' / tr / 'qda_v2.log',
                 'experiments_v2_core.csv', 'QDA V2'),
    'always_on': ('Always-on', lambda tr: V2_DIR / 'core/seed_42' / tr / 'always-on.log',
                  'experiments_v2_core.csv', 'Always-on'),
    'fixed_250': ('Fixed 250 ms', lambda tr: V2_DIR / 'extra/seed_42' / tr / 'fixed_250_ms.log',
                  'experiments_v2_extra.csv', 'Fixed 250 ms'),
}
# 20-seed means shown as a reference under each panel
MEAN_SRC = {'qda_v1': ('tossim_main_fixed.csv', 'Proposed'),
            'qda_v2': ('experiments_v2_core.csv', 'QDA V2'),
            'always_on': ('experiments_v2_core.csv', 'Always-on'),
            'fixed_250': ('experiments_v2_extra.csv', 'Fixed 250 ms')}

LINE = re.compile(r'^(\d+):(\d+):(\d+)\.(\d+)\s+DEBUG \((\d+)\): (\w+): ?(.*)')
FIELDS = re.compile(r'(\w+)=(\d+)')


def ns(h, m, s, frac):
    return ((int(h) * 3600 + int(m) * 60 + int(s)) * 10**9) + int(frac.ljust(9, '0'))


def parse(path):
    gen, dropped, rx, leave = {}, set(), {}, {}
    boot, toggles, decisions, advances = {}, defaultdict(list), defaultdict(list), []
    continuations = 0
    with open(path) as f:
        for line in f:
            if 'booted.' in line:
                m = re.match(r'^(\d+):(\d+):(\d+)\.(\d+)\s+DEBUG \((\d+)\): Node', line)
                t = ns(*m.groups()[:4])
                if t < HORIZON_NS:
                    boot[int(m.group(5))] = t
                continue
            m = LINE.match(line)
            if not m:
                continue
            t = ns(*m.groups()[:4])
            if t >= HORIZON_NS:
                continue
            node, ev = int(m.group(5)), m.group(6)
            fd = {k: int(v) for k, v in FIELDS.findall(m.group(7))}
            if ev in ('ENQUEUE', 'OVERFLOW'):
                key = (fd['node'], fd['seq'])
                assert key not in gen, 'duplicate generation %s' % (key,)
                gen[key] = t
                if ev == 'OVERFLOW':
                    dropped.add(key)
            elif ev == 'RX':
                rx.setdefault((fd['source'], fd['seq']), t)
            elif ev == 'DEQUEUE':
                leave.setdefault((fd['node'], fd['seq']), t)
            elif ev in ('RADIO_ON', 'RADIO_OFF') and node != 0:
                toggles[node].append((t, ev == 'RADIO_ON'))
            elif ev == 'SLEEP_DECISION':
                decisions[node].append((t, t + fd['sleep'] * 10**9 // TICKS))
            elif ev == 'WAKE_ADVANCE':
                advances.append((node, t, t + fd['old_remaining'] * 10**9 // TICKS,
                                 t + fd['new_delay'] * 10**9 // TICKS))
            elif ev == 'SERVICE_CONTINUE':
                continuations += 1
    return dict(gen=gen, dropped=dropped, rx=rx, leave=leave, boot=boot, toggles=toggles,
                decisions=decisions, advances=advances, continuations=continuations)


def energy(boot, toggles, until_ns=HORIZON_NS):
    """analyze_energy.py, evaluated up to until_ns. Returns mJ for the 20 sensors."""
    on = off = 0.0
    starts = 0
    for n in range(1, N_SENSORS + 1):
        if n not in boot or boot[n] > until_ns:
            continue
        last, state = boot[n], False
        for t, to_on in toggles[n]:
            if t > until_ns:
                break
            assert state != to_on, 'duplicate radio state'
            d = (t - last) / 1e9
            on, off = (on + d, off) if state else (on, off + d)
            starts += to_on
            last, state = t, to_on
        d = (until_ns - last) / 1e9
        on, off = (on + d, off) if state else (on, off + d)
    return P_ON_MW * on + P_OFF_MW * off + E_WAKE_MJ * starts


def published(csv_name, policy, traffic, seed=None):
    rows = [r for r in csv.DictReader(open(PUB / csv_name))
            if r['policy'] == policy and r['traffic'] == traffic
            and (seed is None or int(r['seed']) == seed)]
    assert rows, (csv_name, policy, traffic, seed)
    return rows


def build_run(key, tr):
    label, path_of, csv_name, pub_name = POLICIES[key]
    p = parse(path_of(tr))
    gen, rx, leave, dropped = p['gen'], p['rx'], p['leave'], p['dropped']

    eligible = [k for k in gen if gen[k] + DEADLINE_NS < HORIZON_NS]
    ontime = sum(1 for k in eligible if k in rx and rx[k] - gen[k] <= DEADLINE_NS)
    missed = len(eligible) - ontime
    e_mj = energy(p['boot'], p['toggles'])

    # Check against the published seed-42 row before using the run.
    row = published(csv_name, pub_name, tr, SEED)[0]
    assert int(row['generated']) == len(gen), (key, tr, 'generated')
    assert int(row['delivered']) == len(rx), (key, tr, 'delivered')
    assert int(row['overflow']) == len(dropped), (key, tr, 'overflow')
    assert int(row['eligible_packets']) == len(eligible), (key, tr, 'eligible')
    assert int(row['eligible_missed']) == missed, (key, tr, 'missed')
    assert abs(float(row['total_energy_mj']) - e_mj) < 1e-3, (key, tr, 'energy', row['total_energy_mj'], e_mj)

    # Packet records: [node, gen_ms, fate, end_ms, late]
    #   fate 0 delivered (end = arrival at sink), 1 dropped on a full queue (end = gen),
    #        2 sent but never received (end = left the queue), 3 still queued at 60 s (end = -1)
    #   late: 1 if eligible and not delivered within D, 0 otherwise
    pk = []
    for k in sorted(gen, key=lambda k: (gen[k], k)):
        if k in rx:
            fate, end = 0, rx[k]
        elif k in dropped:
            fate, end = 1, gen[k]
        elif k in leave:
            fate, end = 2, leave[k]
        else:
            fate, end = 3, -1
        late = int(gen[k] + DEADLINE_NS < HORIZON_NS and not (k in rx and rx[k] - gen[k] <= DEADLINE_NS))
        pk.append([k[0], round(gen[k] / 1e6), fate, round(end / 1e6) if end >= 0 else -1, late])

    radio = {n: [round(t / 1e6) for t, _ in p['toggles'][n]] for n in range(1, N_SENSORS + 1)}
    first_on = {n: bool(p['toggles'][n]) and p['toggles'][n][0][1] for n in radio}
    assert all(first_on.values()), 'expected every sensor to start with RADIO_ON'
    plan = {n: [[round(a / 1e6), round(b / 1e6)] for a, b in p['decisions'][n]] for n in radio}
    adv = [[n, round(t / 1e6), round(o / 1e6), round(w / 1e6)] for n, t, o, w in p['advances']]
    curve = [round(energy(p['boot'], p['toggles'], i * 10**8) / 1e3, 4) for i in range(601)]  # J every 0.1 s
    assert abs(curve[-1] * 1e3 - e_mj) < 0.5

    m = published(MEAN_SRC[key][0], MEAN_SRC[key][1], tr)
    mean = lambda c: sum(float(r[c]) for r in m) / len(m)
    summary = dict(generated=len(gen), delivered=len(rx), dropped=len(dropped),
                   lost=sum(1 for x in pk if x[2] == 2), eligible=len(eligible), missed=missed,
                   pdr=100.0 * len(rx) / len(gen), dmr=100.0 * missed / len(eligible),
                   energy_J=e_mj / 1e3, advances=len(p['advances']), continuations=p['continuations'],
                   mean=dict(pdr=mean('delivery_rate_pct'), dmr=mean('deadline_miss_rate_pct'),
                             energy_J=mean('total_energy_mj') / 1e3, seeds=len(m)))
    boot = {n: round(p["boot"][n] / 1e6) for n in radio}
    return dict(label=label, pk=pk, radio=radio, boot=boot, plan=plan, adv=adv, eJ=curve, s=summary)


def main():
    runs = {}
    for tr in TRAFFIC:
        for key in POLICIES:
            r = build_run(key, tr)
            runs[key + '_' + tr] = r
            s = r['s']
            print('%-7s %-13s PDR %6.2f%%  DMR %6.2f%%  E %6.2f J  dropped %4d  lost %3d  advances %4d  '
                  '| 20-seed mean DMR %6.2f%%  E %6.2f J'
                  % (tr, r['label'], s['pdr'], s['dmr'], s['energy_J'], s['dropped'], s['lost'],
                     s['advances'], s['mean']['dmr'], s['mean']['energy_J']))
    # Sensor followed by default: the first one whose wake-up QDA V2 pulls forward
    # after 3 s under low traffic (QDA V1 sends that packet late on the same seed).
    default_node = next(a[0] for a in runs['qda_v2_low']['adv'] if a[1] >= 3000)
    meta = dict(seed=SEED, duration=60, D=1.0, Q=Q_CAP, n=N_SENSORS, ticks=TICKS,
                p_on_mW=P_ON_MW, p_off_mW=P_OFF_MW, e_wake_mJ=E_WAKE_MJ,
                labels={k: v[0] for k, v in POLICIES.items()}, defaultNode=default_node)
    print('default sensor:', default_node)
    OUT.write_text('window.TOSSIM = ' + json.dumps(dict(meta=meta, runs=runs), separators=(',', ':')) + ';\n')
    print('wrote %s (%.0f KB)' % (OUT.relative_to(ROOT), OUT.stat().st_size / 1024))


if __name__ == '__main__':
    main()
