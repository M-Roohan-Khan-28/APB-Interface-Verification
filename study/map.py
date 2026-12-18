"""Compare SKY130 HD cell areas and replay the reset bench on mapped logic."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import os
import re
import subprocess
import sys

here = Path(__file__).resolve().parent
out = Path(sys.argv[1]).resolve()
out.mkdir()
lib = Path(os.environ['SKY130A'])/'libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib'
inputs = [here.parent/'rtl/design.sv', here/'valid_ram.sv', here/'top.sv', here/'pulse_test.sv']


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


report = dict(status='FAIL', steps=[], inputs={p.name: sha(p) for p in [*inputs, lib, Path(__file__)]})


def run(label, args):
    try:
        p = subprocess.run(args, cwd=out, capture_output=True, timeout=120)
    except subprocess.TimeoutExpired as exc:
        (out/(label+'.log')).write_bytes((exc.stdout or b'') + (exc.stderr or b''))
        raise
    raw = p.stdout + p.stderr
    (out/(label+'.log')).write_bytes(raw)
    report['steps'].append(dict(name=label, args=args, exit=p.returncode))
    require(p.returncode == 0, label + ' failed, see log')
    return raw.decode(errors='replace')


def measure(name, define):
    script = f"""read_slang --top study_top {define} design.sv valid_ram.sv top.sv
synth -top study_top -noabc
dfflibmap -liberty {lib}
abc -liberty {lib}
read_liberty -lib -ignore_miss_dir {lib}
clean
check -assert
stat -liberty {lib}
write_verilog -noexpr -noattr {name}.v
"""
    (out/(name+'.ys')).write_text(script)
    log = run(name+'-map', ['yosys', '-m', 'slang', '-s', name+'.ys'])
    area = float(re.findall(r'Chip area for module .*?:\s+([\d.]+)', log)[-1])
    net = out/(name+'.v')
    cells = Counter(re.findall(r'^\s*sky130_fd_sc_hd__(\w+)\s+', net.read_text(), re.M))
    counts = (cells['dfrtp_1'], cells['edfxtp_1'])
    report[name] = dict(area_um2=area, cells=sum(cells.values()), breakdown=dict(sorted(cells.items())),
                        netlist_sha256=sha(net))
    print(name, area, counts, flush=True)
    require(area > 0 and '$_' not in net.read_text() and
            counts == ((2048, 0) if name == 'original' else (64, 2048)), 'unexpected mapping')
    # Generate a zero-delay executable cell model from the same Liberty file.
    sim = f"""read_liberty -ignore_miss_func -ignore_miss_dir {lib}
read_verilog {name}.v
hierarchy -top study_top
flatten
opt_clean
write_verilog -noattr {name}-sim.v
"""
    (out/(name+'-sim.ys')).write_text(sim)
    run(name+'-model', ['yosys', '-s', name+'-sim.ys'])
    run(name+'-compile', ['iverilog', '-g2012', '-s', 'pulse_test', '-o', name, name+'-sim.v', 'pulse_test.sv'])
    replay = run(name+'-pulse', ['vvp', name])
    marker = 'PULSE_PASS checks=1926 writes=65 reads=576'
    require(replay.splitlines().count(marker) == 1 and 'FATAL:' not in replay, 'missing mapped checks')
    report[name]['marker'] = marker
    print(name, marker, flush=True)


try:
    require(sha(inputs[0]) == '7990d218af15cf5573dd7e2e71e3a9a5f6b2fb1061f42828dee13affeb5c56ec', 'RTL drift')
    for source in inputs:
        (out/source.name).write_bytes(source.read_bytes())
    report['yosys'] = run('yosys', ['yosys', '-V']).strip()
    report['iverilog'] = run('iverilog', ['iverilog', '-V']).splitlines()[0]
    measure('original', '')
    measure('valid', '-DVALID_ONLY')
    report['status'] = 'PASS'
finally:
    (out/'results.json').write_text(json.dumps(report, indent=2)+'\n')
