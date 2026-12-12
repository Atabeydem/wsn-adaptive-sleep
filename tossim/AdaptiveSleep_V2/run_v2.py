from __future__ import print_function
import argparse
import csv
import os
import re
import subprocess
import sys

import validate_traffic as validation

# name, policy id, fixed sleep ticks, service cap, arrival deadline flag
CORE = [
    ('Always-on', 0, 2048, 3, 0),
    ('Fixed 2000 ms', 1, 2048, 3, 0),
    ('Queue-aware', 2, 2048, 3, 0),
    ('QDA V2', 3, 2048, 3, 1),
]
EXTRA = [
    ('Fixed 125 ms', 1, 128, 3, 0),
    ('Fixed 250 ms', 1, 256, 3, 0),
    ('Fixed 500 ms', 1, 512, 3, 0),
    ('Fixed 1000 ms', 1, 1024, 3, 0),
    ('QDA arrival only', 3, 2048, 1, 1),
    ('QDA batch only', 3, 2048, 3, 0),
]
TRAFFIC = ['low', 'high', 'bursty']
# Same tolerance as the previously recovered V1 experiments. Declared before V2.
TOLERANCE = validation.TOLERANCE_NS + 20
CONFIG_PATTERN = re.compile(r'V2_CONFIG: node=(\d+) policy=(\d+) traffic=(\d+) fixed=(\d+) batch=(\d+) arrival=(\d+)')
RX_PATTERN = re.compile(r'^(\d+:\d+:\d+\.\d+).*?RX: sink=0 source=(\d+) seq=(\d+)')
ADVANCE_PATTERN = re.compile(r'WAKE_ADVANCE: node=(\d+) old_remaining=(\d+) new_delay=(\d+) age=(\d+)')
CONTINUE_PATTERN = re.compile(r'SERVICE_CONTINUE: node=(\d+) completed=(\d+) queued=(\d+)')
STAMP = re.compile(r'^(\d+:\d+:\d+\.\d+)')
HEADERS = ['seed','traffic','policy_id','policy','fixed_sleep_ticks','batch_limit','arrival_reschedule','duration_s','deadline_s','queue_capacity','generated','delivered','overflow','delivery_rate_pct','mean_latency_s','p95_latency_s','deadline_violation_pct','on_time_delivery_pct','eligible_packets','eligible_on_time','eligible_missed','deadline_miss_rate_pct','radio_on_time_s','radio_off_time_s','duty_cycle_pct','wakeups','total_energy_mj','energy_per_packet_mj','energy_saving_pct','wake_advances','batch_continuations','max_traffic_diff_ns','max_v1_traffic_diff_ns']


def slug(name):
    return name.lower().replace(' ', '_')


def config(tr, spec):
    _, pid, fixed, batch, arrival = spec
    return ('#ifndef POLICY_CONFIG_H\n#define POLICY_CONFIG_H\n'
            '#define SCHED_POLICY %d\n#define TRAFFIC_SCENARIO %d\n'
            '#define FIXED_SLEEP_TICKS %d\n#define MAX_PACKETS_PER_SERVICE %d\n'
            '#define ENABLE_DEADLINE_RESCHEDULE %d\n#endif\n') % (pid,tr,fixed,batch,arrival)


def command(args, path):
    with open(path, 'w') as log:
        subprocess.check_call(args, stdout=log, stderr=subprocess.STDOUT)


def filter_log(raw, path, horizon):
    finished = False
    with open(raw) as src, open(path, 'w') as dst:
        for line in src:
            if 'Radio simulation finished' in line:
                finished = True
            m = STAMP.match(line)
            if m and validation.parse_time_ns(m.group(1)) >= horizon:
                continue
            dst.write(line)
    if not finished:
        raise RuntimeError('Incomplete run: ' + raw)


def compare_traffic(a, b):
    if not a or set(a) != set(b):
        raise RuntimeError('Traffic packet identity mismatch')
    delta = max(abs(a[k]-b[k]) for k in a)
    if delta > TOLERANCE:
        raise RuntimeError('Traffic timing mismatch: %d ns (limit %d)' % (delta,TOLERANCE))
    return delta


def inspect(path, tr, spec, horizon):
    _, pid, fixed, batch, arrival = spec
    gen = validation.get_generated(path)
    received = {}
    configs = {}
    advances = continuations = 0
    with open(path) as log:
        for line in log:
            m = CONFIG_PATTERN.search(line)
            if m:
                node, p, t, f, b, a = map(int,m.groups())
                if node in configs or (p,t,f,b,a) != (pid,tr,fixed,batch,arrival):
                    raise RuntimeError('Wrong or duplicate build config: ' + path)
                configs[node] = True
            m = RX_PATTERN.search(line)
            if m:
                ts = validation.parse_time_ns(m.group(1))
                key = (int(m.group(2)),int(m.group(3)))
                if key not in received:
                    received[key] = ts
            m = ADVANCE_PATTERN.search(line)
            if m:
                node, old, new, age = map(int,m.groups())
                if not arrival or pid != 3 or not (1 <= new < old):
                    raise RuntimeError('Invalid wake advance: ' + line)
                advances += 1
            m = CONTINUE_PATTERN.search(line)
            if m:
                node, completed, queued = map(int,m.groups())
                if not (1 <= completed < batch and queued > 0):
                    raise RuntimeError('Invalid batch continuation: ' + line)
                continuations += 1
            if 'ERROR: Radio start' in line or 'ERROR: Radio stop' in line:
                raise RuntimeError('Radio state error: ' + line)
    if set(configs) != set(range(21)):
        raise RuntimeError('Expected 21 configured nodes: ' + path)
    if not gen or not set(received).issubset(gen):
        raise RuntimeError('Invalid packet accounting: ' + path)
    if any(received[k] < gen[k] for k in received):
        raise RuntimeError('Negative latency: ' + path)
    eligible = [k for k in gen if gen[k] + 1000000000 < horizon]
    ontime = sum(1 for k in eligible if k in received and received[k]-gen[k] <= 1000000000)
    missed = len(eligible)-ontime
    if not eligible:
        raise RuntimeError('No eligible packets: ' + path)
    return gen, len(received), len(eligible), ontime, missed, 100.0*missed/len(eligible), advances, continuations


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('num_seeds',type=int)
    ap.add_argument('duration',type=int)
    ap.add_argument('output')
    ap.add_argument('--mode',choices=['core','extra'],default='core')
    ap.add_argument('--core-dir')
    args=ap.parse_args()
    if not 1 <= args.num_seeds <= 20 or args.duration not in (15,60):
        ap.error('Use 1..20 seeds and duration 15 or 60 seconds.')
    if args.mode == 'extra' and not args.core_dir:
        ap.error('--core-dir is required for extra mode')
    if os.path.exists(args.output):
        ap.error('Output already exists; use a new directory.')
    os.environ['SIM_SECONDS']=str(args.duration)
    import analyze_results as performance
    import analyze_energy as energy
    specs=CORE if args.mode=='core' else EXTRA
    seeds=range(42,42+args.num_seeds)
    horizon=args.duration*1000000000
    old='../AdaptiveSleep_Experiments/results_batch'
    if args.duration==60 and not os.path.isdir(old):
        ap.error('V1 reference directory required for 60 s cross-check: '+old)
    if args.mode=='extra':
        for seed in seeds:
            for scenario in TRAFFIC:
                ref=os.path.join(args.core_dir,'seed_%d'%seed,scenario,'always-on.log')
                if not os.path.isfile(ref):
                    ap.error('Missing core reference: '+ref)
    os.makedirs(args.output)
    builds=os.path.join(args.output,'builds'); os.makedirs(builds)
    total=len(specs)*len(TRAFFIC)*args.num_seeds
    completed=0; total_advances=0; total_continuations=0
    low_qda_advances=0
    mode='wb' if sys.version_info[0]==2 else 'w'
    with open(os.path.join(args.output,'experiments_v2.csv'),mode) as f:
        writer=csv.writer(f); writer.writerow(HEADERS); f.flush()
        for tr,scenario in enumerate(TRAFFIC):
            for spec in specs:
                name,pid,fixed,batch,arrival=spec
                with open('PolicyConfig.h','w') as cf:
                    cf.write(config(tr,spec))
                # Force clean build so header parameter changes cannot be missed.
                command(['make','clean'],os.path.join(builds,scenario+'_'+slug(name)+'_clean.log'))
                command(['make','micaz','sim'],os.path.join(builds,scenario+'_'+slug(name)+'.log'))
                for seed in seeds:
                    directory=os.path.join(args.output,'seed_%d'%seed,scenario)
                    if not os.path.isdir(directory): os.makedirs(directory)
                    os.environ['SIM_SEED']=str(seed)
                    raw=os.path.join(directory,slug(name)+'_raw.log')
                    path=os.path.join(directory,slug(name)+'.log')
                    command([sys.executable,'run_sim.py'],raw)
                    filter_log(raw,path,horizon)
                    gen, delivered, eligible, ontime, missed, dmr, advances, continuations = inspect(path,tr,spec,horizon)
                    refdir=directory if args.mode=='core' else os.path.join(args.core_dir,'seed_%d'%seed,scenario)
                    ref=os.path.join(refdir,'always-on.log')
                    if args.mode=='extra':
                        inspect(ref,tr,CORE[0],horizon)
                    delta=compare_traffic(validation.get_generated(ref),gen)
                    old_delta=''
                    if args.duration==60:
                        v1=os.path.join(old,'seed_%d'%seed,scenario,'policy_0.log')
                        old_delta=compare_traffic(validation.get_generated(v1),gen)
                    p=performance.analyze(path,1.0); e=energy.analyze(path)
                    if int(p[0])!=len(gen) or int(p[1])!=delivered or e['delivered']!=delivered:
                        raise RuntimeError('Delivery count disagreement: '+path)
                    base_energy=energy.analyze(ref)['total_energy']
                    saving=100.0*(1.0-e['total_energy']/base_energy)
                    writer.writerow([seed,scenario,pid,name,fixed,batch,arrival,args.duration,1.0,4]+list(p)+[eligible,ontime,missed,dmr,e['on_time'],e['off_time'],e['duty_cycle'],e['wakeups'],e['total_energy'],e['energy_per_packet'],saving,advances,continuations,delta,old_delta])
                    f.flush(); completed+=1; total_advances+=advances; total_continuations+=continuations
                    if scenario=='low' and name=='QDA V2': low_qda_advances+=advances
                    print('[%d/%d] %s | %s | seed=%d | PDR=%s | DMR=%.2f | advances=%d | batch=%d | PASS'%(completed,total,scenario,name,seed,p[3],dmr,advances,continuations)); sys.stdout.flush()
    if args.mode=='core' and (low_qda_advances==0 or total_continuations==0):
        raise RuntimeError('New mechanisms were not exercised in pilot; inspect logs.')
    print('===== V2 EXPERIMENTS COMPLETED =====')
    print('Completed simulations: %d'%completed)
    print('Wake advances: %d'%total_advances)
    print('Batch continuations: %d'%total_continuations)
    print('CSV: '+os.path.join(args.output,'experiments_v2.csv'))

if __name__=='__main__': main()
