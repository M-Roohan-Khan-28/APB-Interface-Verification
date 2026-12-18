"""Analyze pinned APB mappings, limit fanout in copies and replay the pulse test."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from fanout import buffer, check_contraction, require

here = Path(__file__).resolve().parent
mapped = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2]).resolve()
out.mkdir()
record = here/'evidence/mapped/results.json'
ref = json.loads(record.read_text())
libs = Path(os.environ['SKY130A'])/'libs.ref/sky130_fd_sc_hd/lib'
corners = ('tt_025C_1v80', 'ss_100C_1v60', 'ff_n40C_1v95')
lib = {k: libs/f'sky130_fd_sc_hd__{k}.lib' for k in corners}
tt = lib[corners[0]]
report = dict(status='INCOMPLETE', hashes={}, tools={}, commands=[], variants={})


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(label, args, **env):
    try:
        p = subprocess.run(args, capture_output=True, cwd=out, timeout=120, env={**os.environ, **env})
    except subprocess.TimeoutExpired as exc:
        (out/(label+'.log')).write_bytes((exc.stdout or b'') + (exc.stderr or b''))
        raise
    raw = p.stdout + p.stderr
    (out/(label+'.log')).write_bytes(raw)
    report['commands'].append(dict(label=label, args=args, exit=p.returncode,
                                   env={k: Path(v).name for k, v in env.items()}))
    require(p.returncode == 0, label+' failed')
    return raw.decode()


def script(name, text):
    (out/(name+'.ys')).write_text(text)
    return run(name, ['yosys', '-s', name+'.ys'])


def single(pattern, text):
    values = re.findall(pattern, text, re.M)
    require(len(values) == 1, 'missing or ambiguous '+pattern)
    return values[0]


def analyze(net, corner, regs):
    label = net+'-'+corner
    log = run(label, ['sta', '-no_init', '-no_splash', '-exit', 'timing.tcl'],
              APB_NET=net+'.v', APB_LIB=str(lib[corner]))
    require(log.strip().endswith('APB_TIMING_COMPLETE') and not re.search(r'^(?:Error|Warning):', log, re.M),
            label+' diagnostics')
    require(f'PORTS 43 32 {regs} {2*regs}\n' in log and 'time 1ns' in log and 'capacitance 1pF' in log,
            'pin count or unit mismatch')
    row = {}
    for mode in ['max', 'min']:
        paths = {}
        for group in ['pin_read', 'reg_read', 'pin_store', 'feedback']:
            section = single(rf'^BEGIN {group} {mode}\n([\s\S]*?)^END {group} {mode}$', log)
            slack = float(single(r'^\s*(-?\d+\.\d+)\s+slack \((?:MET|VIOLATED)\)', section))
            paths[group] = dict(slack_ns=slack, start=single(r'^Startpoint: (\S+)', section),
                                end=single(r'^Endpoint: (\S+)', section))
        worst = float(single(rf'^worst slack {mode} (-?\d+\.\d+)', log))
        require(worst == min(p['slack_ns'] for p in paths.values()), 'unaccounted path')
        row[mode] = dict(worst_ns=worst, paths=paths)
    for rule in ['max_capacitance', 'max_slew']:
        section = single(rf'^BEGIN {rule}\n([\s\S]*?)^END {rule}$', log)
        row[rule] = section.count('(VIOLATED)')
    row['within_limits'] = (min(row[m]['worst_ns'] for m in ['max','min']) >= 0
                            and row['max_capacitance'] == row['max_slew'] == 0)
    print(label, row['max']['worst_ns'], row['min']['worst_ns'], row['max_capacitance'], row['max_slew'], flush=True)
    return row


def transform(name):
    net = name+'-tree'
    script(name+'-read', f"""read_liberty -lib -ignore_miss_dir {tt}
read_verilog {name}.v
hierarchy -top study_top
check -assert
write_json {name}.json
""")
    design = json.loads((out/(name+'.json')).read_text())
    info = buffer(design)
    (out/(net+'.json')).write_text(json.dumps(design))
    # Prove the contraction check rejects a miswire on a disposable in-memory graph.
    bad = design['modules']['study_top']
    wrong = next(c for n,c in bad['cells'].items() if n.startswith('apb_fanout_'))
    wrong['connections']['A'] = bad['ports']['clk']['bits']
    try:
        check_contraction(json.loads((out/(name+'.json')).read_text())['modules']['study_top'], bad)
    except ValueError as exc:
        require(str(exc) == 'buffer contraction mismatch', 'unexpected control error')
        info['miswire_detected'] = str(exc)
    else:
        raise ValueError('buffer miswire escaped')
    log = script(net+'-write', f"""read_json {net}.json
hierarchy -top study_top
check -assert
stat -liberty {tt}
write_verilog -noexpr -noattr {net}.v
""")
    info['area_um2'] = float(single(r'Chip area for module .*?:\s+([\d.]+)', log))
    require(info['area_um2'] > ref[name]['area_um2'], 'missing buffer cost')
    require((out/(net+'.v')).read_text().count(info['cell']+' ') == info['added'], 'buffer count drift')
    script(net+'-model', f"""read_liberty -ignore_miss_func -ignore_miss_dir {tt}
read_verilog {net}.v
hierarchy -top study_top
flatten
opt_clean
write_verilog -noattr {net}-sim.v
""")
    run(net+'-compile', ['iverilog', '-g2012', '-s', 'pulse_test', '-o', net, net+'-sim.v', 'pulse_test.sv'])
    log = run(net+'-pulse', ['vvp', net])
    info['marker'] = ref[name]['marker']
    require(log.splitlines().count(info['marker']) == 1 and 'FATAL:' not in log, 'pulse replay failed')
    return info


try:
    require(json.loads((mapped/'results.json').read_text()) == ref, 'mapping provenance mismatch')
    require(sha(tt) == ref['inputs'][tt.name], 'wrong mapping library')
    for src in [here/'pulse_test.sv', here/'timing.tcl', here/'timing.py', here/'fanout.py', record, *lib.values()]:
        report['hashes'][src.name] = sha(src)
    for src in [here/'pulse_test.sv', here/'timing.tcl']:
        (out/src.name).write_bytes(src.read_bytes())
    require(sha(out/'pulse_test.sv') == ref['inputs']['pulse_test.sv'], 'bench drift')
    for name in ['original','valid']:
        src = mapped/(name+'.v')
        (out/src.name).write_bytes(src.read_bytes())
        require(sha(out/src.name) == ref[name]['netlist_sha256'], 'netlist drift')
    for tool, flag in [('sta','-version'), ('yosys','-V'), ('iverilog','-V')]:
        report['tools'][tool] = run(tool, [tool,flag]).splitlines()[0]
    for name, regs in [('original',2048), ('valid',2112)]:
        for tree in [False, True]:
            net = name+'-tree' if tree else name
            row = transform(name) if tree else dict(area_um2=ref[name]['area_um2'])
            report['variants'][net] = row
            row['sha256'] = sha(out/(net+'.v'))
            row['corners'] = {}
            for corner in corners:
                row['corners'][corner] = analyze(net, corner, regs)
    report['status'] = 'MEASURED'
finally:
    (out/'timing.json').write_text(json.dumps(report, indent=2)+'\n')
