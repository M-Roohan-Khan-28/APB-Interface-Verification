"""Bounded transformation of the two pinned study_top netlists via Yosys JSON."""
from collections import defaultdict
from copy import deepcopy
import math

BUF = 'sky130_fd_sc_hd__buf_2'
LIMIT = 6


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def loads(module):
    skip = {module['ports'][port]['bits'][0] for port in ('clk', 'reset_n')}
    sinks = defaultdict(list)
    for name, cell in sorted(module['cells'].items()):
        for pin, bits in sorted(cell['connections'].items()):
            if cell['port_directions'][pin] != 'input':
                continue
            bit, = bits
            if isinstance(bit, int) and bit not in skip:
                sinks[bit].append((name, pin))
    return sinks


def check_contraction(original, changed):
    # Remove only the added buffer cells and trace new nets back to their drivers.
    restored = deepcopy(changed)
    cells = restored['cells']
    parent = {}
    old_bits = {b for n in original['netnames'].values() for b in n['bits']}
    for name in sorted(cells.keys() - original['cells'].keys()):
        cell = cells.pop(name)
        require(cell['type'] == BUF and set(cell['connections']) == {'A', 'X'}, 'unexpected edit')
        src, = cell['connections']['A']
        dst, = cell['connections']['X']
        require(dst not in old_bits and dst not in parent, 'reused net')
        parent[dst] = src
    used = set()
    for cell in cells.values():
        for pin, bits in cell['connections'].items():
            bit, = bits
            trail = set()
            while bit in parent:
                require(bit not in trail and cell['port_directions'][pin] == 'input', 'illegal route')
                trail.add(bit)
                bit = parent[bit]
            used.update(trail)
            bits[0] = bit
    require(used == set(parent) and restored == original, 'buffer contraction mismatch')
    return len(used)


def buffer(design):
    original = design['modules']['study_top']
    module = deepcopy(original)
    cells = module['cells']
    next_bit = max(b for n in module['netnames'].values() for b in n['bits'] if isinstance(b, int)) + 1
    buf = design['modules'][BUF]['ports']
    require(buf['A']['direction'] == 'input' and buf['X']['direction'] == 'output', 'buffer pins')

    def drive(src, pins):
        nonlocal next_bit
        if len(pins) <= LIMIT:
            for name, pin in pins:
                cells[name]['connections'][pin] = [src]
            return
        # Equal depths with balanced partitions. Cap every branch at LIMIT.
        width = LIMIT
        while width * LIMIT < len(pins):
            width *= LIMIT
        count = math.ceil(len(pins) / width)
        for i in range(count):
            dst = next_bit
            next_bit += 1
            name = 'apb_fanout_' + str(dst)
            require(name not in cells, 'cell collision')
            cells[name] = dict(type=BUF, hide_name=0, attributes={}, parameters={},
                               port_directions={'A': 'input', 'X': 'output'},
                               connections={'A': [src], 'X': [dst]})
            drive(dst, pins[i*len(pins)//count:(i+1)*len(pins)//count])

    before = loads(original)
    for src, pins in sorted(before.items()):
        if len(pins) > LIMIT:
            drive(src, pins)
    added = check_contraction(original, module)
    peak = max(map(len, loads(module).values()))
    require(added > 0 and peak <= LIMIT, 'fanout limit')
    design['modules']['study_top'] = module
    return dict(added=added, cell=BUF, previous_peak=max(map(len, before.values())), new_peak=peak)
