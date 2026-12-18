"""ModelSim differential contract checks and a disposable synchronous-reset control."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
RTL = BASE / 'rtl/design.sv'
SOURCES = [RTL, HERE/'valid_ram.sv', HERE/'top.sv', HERE/'pulse_test.sv',
           BASE/'verification/apb64_monitor.sv', BASE/'tb/tb_portable.sv',
           BASE/'tb/apb64_contract_test.sv', BASE/'tb/apb64_protocol_negative.sv']
MARKERS = {
    'pulse_test': 'PULSE_PASS checks=1926 writes=65 reads=576',
    'tb_apb_portable': 'PORTABLE_TEST_PASS APB checks=1317',
    'apb64_contract_test': 'APB64_CONTRACT_PASS checks=2697 issued=673 accepted=673 writes=153 reads=520 aliases=80 back_to_back=5 resets=3 seed=0x28AB6407',
    'apb64_protocol_negative': 'APB64_NEGATIVE_PASS cases=3 legal=1',
}
EXPECTED = 'PULSE_MISMATCH asserted addr=fd expected=00000000 actual=a561007f ready=1 err=0'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def execute(folder, label, args, steps):
    try:
        p = subprocess.run(args, cwd=folder, capture_output=True, timeout=45)
    except subprocess.TimeoutExpired as exc:
        (folder/(label+'.log')).write_bytes((exc.stdout or b'') + (exc.stderr or b''))
        raise
    raw = p.stdout + p.stderr
    (folder/(label+'.log')).write_bytes(raw)
    steps.append(dict(label=label, args=args, exit=p.returncode))
    log = raw.decode(errors='replace')
    require(p.returncode == 0 and not re.search(r'\*\*\s+(?:Fatal|Error):|Errors: [1-9]', log),
            label + ' failed, see log')
    return log


def run_case(out, mode, steps):
    folder = out / mode
    folder.mkdir()
    for src in SOURCES:
        data = src.read_bytes()
        if mode != 'original' and src.stem in ('tb_portable', 'apb64_contract_test'):
            target = b'apb_ram dut(bus);'
            require(data.count(target) == 1, 'bench binding drift')
            data = data.replace(target, b'valid_ram dut(bus);')
        if mode == 'fault' and src.name == 'valid_ram.sv':
            target = b' or negedge apb.PRESETn'
            require(data.count(target) == 1, 'fault site drift')
            data = data.replace(target, b'')
        (folder/src.name).write_bytes(data)
    steps.append(dict(variant=mode, compiled={s.name: sha(folder/s.name) for s in SOURCES}))
    execute(folder, 'library', ['vlib', 'work'], steps)
    define = [] if mode == 'original' else ['+define+VALID_ONLY']
    compile_log = execute(folder, 'compile', ['vlog', '-sv', *define, *[s.name for s in SOURCES]], steps)
    require('Errors: 0, Warnings: 0' in compile_log, 'compile diagnostics')
    for name, expected in MARKERS.items():
        if mode == 'fault' and name != 'pulse_test':
            continue
        if mode != 'original' and name == 'apb64_protocol_negative':
            continue  # Standalone monitor, no RAM instantiated.
        args = ['vsim', '-c', '-onfinish', 'exit', name, '-do', 'run -all; quit -code 0']
        log = execute(folder, name, args, steps)
        require(log.splitlines().count('# '+expected) == 1 and '$finish' in log
                and '# Errors: 0, Warnings: 0' in log, name + ' incomplete')
        if name == 'apb64_protocol_negative':
            for case in ['access_without_setup', 'address_changed', 'write_data_changed', 'legal_back_to_back']:
                require(log.splitlines().count('# APB64_NEGATIVE_CASE_PASS '+case) == 1, case)
        steps[-1]['marker'] = expected
        print(mode, expected, flush=True)


def main():
    out = Path(sys.argv[1]).resolve()
    out.mkdir()
    report = dict(status='FAIL', inputs={s.name: sha(s) for s in [*SOURCES, Path(__file__)]}, steps=[])
    steps = report['steps']
    try:
        require(sha(RTL) == '7990d218af15cf5573dd7e2e71e3a9a5f6b2fb1061f42828dee13affeb5c56ec', 'RTL drift')
        if sys.argv[2:] == ['--sync-fault']:
            run_case(out, 'fault', steps)
        else:
            require(len(sys.argv) == 2, 'expected a fresh output path')
            report['simulator'] = execute(out, 'version', ['vsim', '-version'], steps).strip()
            for mode in ['original', 'valid']:
                run_case(out, mode, steps)
            child = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), 'control', '--sync-fault'],
                                   cwd=out, capture_output=True, timeout=150)
            report['control_exit'] = child.returncode
            (out/'control.log').write_bytes(child.stdout + child.stderr)
            receipt = json.loads((out/'control/results.json').read_text())
            log = (out/'control/fault/pulse_test.log').read_text(errors='replace')
            require(child.returncode == 1 and receipt.get('error') == 'pulse_test failed, see log'
                    and receipt['steps'][-1]['label'] == 'pulse_test'
                    and log.count('** Fatal:') == 1 and '# ** Fatal: '+EXPECTED in log.splitlines()
                    and '** Error:' not in log and 'PULSE_PASS' not in log, 'wrong control failure')
            report['detected'] = EXPECTED
            print('Detected', EXPECTED)
        report['status'] = 'PASS'
    except Exception as exc:
        report['error'] = str(exc)
        print(exc)
    finally:
        (out/'results.json').write_text(json.dumps(report, indent=2)+'\n')
    return int(report['status'] != 'PASS')


if __name__ == '__main__':
    sys.exit(main())
