"""Generate an offline comparison from two fully filled TinyPIO DEF files."""
import json
import re
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from tinypio_groups import group


def layout(run, debug):
    data = (run / 'final/def/tt_um_fixel_tinypio.def').read_text()
    assert 'DIEAREA ( 0 0 ) ( 202080 154980 )' in data
    assert 'UNITS DISTANCE MICRONS 1000' in data
    cells = sorted((int(y), int(x), name, kind) for name, kind, x, y in
                   re.findall(r'    - (\S+) sg13cmos5l_(\w+) .*?PLACED \( (\d+) (\d+) \)', data))
    assert len(cells) == int(re.search(r'COMPONENTS (\d+)', data)[1])
    ff = {n for _, _, n, k in cells if k.startswith('dfr')}
    outputs = {}
    consumers = defaultdict(set)
    drivers = defaultdict(set)
    nets = data.split('\nNETS ')[1].split('END NETS')[0]
    for entry in nets.split('\n    - ')[1:]:
        net = entry.split()[0].replace('\\', '')
        header = entry.split(' +')[0]
        pins = re.findall(r'\( (\S+) (\w+) \)', header)
        for cell, pin in pins:
            if pin not in ('X', 'Y', 'Q', 'L_HI', 'L_LO'):
                continue
            outputs[cell] = net
            if ' + USE CLOCK' in entry:
                continue
            for other, port in pins:
                if other != cell and other != 'PIN' and port not in ('CLK', 'RESET_B'):
                    consumers[cell].add(other)
                    drivers[other].add(cell)
    assert ff <= outputs.keys()
    known = {}
    for _, _, n, kind in cells:
        module = n.partition('/')[0]
        if module in ('core', 'spi', 'regs'):
            known[n] = {'core': 4, 'spi': 2, 'regs': 1}[module]
            if outputs.get(n, '').startswith('regs/code_words') and n in ff:
                known[n] = 0
        elif n in ff:
            known[n] = 3 if debug else group(outputs[n])
    assert not debug or all(any(n.startswith(m+'/') for n in ff) for m in ['regs','core','spi'])

    @lru_cache(None)
    def destinations(n):
        if n in known:
            return {known[n]}
        return set().union(*(destinations(c) for c in consumers[n]))

    # Backtrack only through combinational data paths, stopping at source FFs.
    masks = Counter()
    for n in ff:
        if outputs[n].startswith('uio_oe['):
            bit = 1 << int(outputs[n][-2])
            masks[n] |= bit
            todo = list(drivers[n])
            while todo:
                c = todo.pop()
                if masks[c] & bit:
                    continue
                masks[c] |= bit
                if c not in ff:
                    todo.extend(drivers[c])
    assert sum(outputs[n].startswith('uio_oe[') for n in ff) == 4
    rows, widths = [], {}
    for i, (y, x, n, kind) in enumerate(cells):
        end = cells[i+1][1] if i+1 < len(cells) and cells[i+1][0] == y else 199200
        assert widths.setdefault(kind, end-x) == end-x
        dest = destinations(n)
        k = next(iter(dest)) if len(dest)==1 else 6 if dest else 5
        if kind.startswith(('fill','decap')):
            k = 7
        rows.append([x,y,end-x,n,kind,outputs.get(n,''),k,n in known,n in ff,masks[n]])
    print(run, len(rows), 'cells,', len(ff), 'FF,', sum(k != 5 for k in known.values()), 'direct', Counter(r[6] for r in rows))
    return rows


if __name__ == '__main__':
    layouts = [layout(Path('runs/wokwi'), False), layout(Path(sys.argv[1]), True)]
    template = Path(__file__).with_suffix('.html').read_text()
    Path('docs/tinypio-viewer.html').write_text(
        template.replace('/*DATA*/null', json.dumps(layouts, separators=(',', ':')).replace('<', r'\u003c')))
