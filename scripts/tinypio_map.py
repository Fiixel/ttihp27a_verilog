"""Run from repository root after hardening TinyPIO with the SG13 flow."""
from pathlib import Path
import re
from tinypio_groups import group
from collections import Counter

data = Path('runs/wokwi/final/def/tt_um_fixel_tinypio.def').read_text()
nets = {cell: net.replace(chr(92), '') for net, cell in
        re.findall(r'    - (\S+) .*?\( (\S+) Q \)', data)}
cells = sorted((int(y), int(x), name, kind) for name, kind, x, y in
               re.findall(r'    - (\S+) sg13cmos5l_(\w+) .*?PLACED \( (\d+) (\d+) \)', data))
assert len(cells) == int(re.search(r'COMPONENTS (\d+)', data)[1])
assert 'DIEAREA ( 0 0 ) ( 202080 154980 )' in data
assert 'DO 409 BY 1 STEP 480 0' in data
colors = ['#52d7bc','#79afff','#ffbd62','#c6a0ff','#ff718b','#f4f6ff']
labels = ['Programmspeicher','Register & Steuerung','SPI','Synchronisation','PIO-Kern','Ohne RTL-Namen']

svg = ['''<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="916" viewBox="0 0 1280 916">
<style>text{font-family:DejaVu Sans,sans-serif;fill:#edf3ff}g:hover rect{stroke:white;stroke-width:2}</style>
<rect width="100%" height="100%" fill="#101825"/>''']
def label(x,y,s,size=15,color='#edf3ff',anchor='start'):
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" style="fill:{color}" text-anchor="{anchor}">{s}</text>')

label(36,50,'TinyPIO   /   Physische Registerkarte',30)
label(36,82,'SG13   ·   202,08 × 154,98 µm   ·   Ursprung unten links   ·   Maus über einer Zelle zeigt Netz und Position',15,'#afc1da')
counts = Counter()
widths = {}
for i,(y,x,name,kind) in enumerate(cells):
    # Filler cells complete each row up to the last site.
    end = cells[i+1][1] if i+1<len(cells) and cells[i+1][0]==y else 2880+409*480
    assert widths.setdefault(kind,end-x)==end-x
    left, top = 36+x*.004, 106+(154980-y-3780)*.004
    net = nets.get(name,'')
    color = '#1c293b' if kind.startswith(('fill','decap')) else '#34465d'
    caption = ''
    if kind.startswith('dfr'):
        assert net
        k = group(net)
        counts[k]+=1
        color = colors[k]
        if net.startswith('uio_oe'):
            caption = 'DIR'+net[-2]
            print(caption,name,x/1000,y/1000)
        elif k==0:
            caption = '.'.join(re.findall(r'\d+',net))
    svg.append(f'<g><title>{name}  {kind}  {net}  ({x/1000}, {y/1000}) µm</title><rect x="{left:.2f}" y="{top:.2f}" width="{(end-x)*.004-.6:.2f}" height="14.3" rx=".7" fill="{color}"/>')
    if caption:
        label(left+25,top+11,caption,11,'#101825','middle')
    svg.append('</g>')
assert sum(counts.values())==len(nets)
label(880,136,f'{len(nets)} Flipflops',23)
for k,title in enumerate(labels):
    y = 176+34*k
    svg.append(f'<rect x="880" y="{y-13}" width="15" height="15" rx="3" fill="{colors[k]}"/>')
    label(907,y,title.replace('&','&amp;'),16)
    label(1230,y,counts[k],16,colors[k],'end')
label(880,397,'Beschriftung',20)
for i,line in enumerate(['DIR0–3   directions → uio_oe','7.0          code_words[7][0]','Dunkelgrau   Füll- und Entkoppelzellen','Blaugrau   übrige Standardzellen']):
    label(880,431+i*28,line,15,'#bccce0')
label(880,572,'Zuordnung',20)
for i,line in enumerate(['Die Farbe zeigt, welches RTL-Modul','das Register schreibt. Die Synthese','mischt die Zellen der Module und','kann Signalnamen ändern.']):
    label(880,605+i*25,line,15,'#bccce0')
label(36,768,'Datenfluss im RTL',22)
for x,w,k,a,b in [(36,194,3,'Eingänge','2 Synchronstufen'),(301,146,2,'SPI','16 Bit'),(521,258,1,'Registerbank','inkl. 8 × 8 Bit Programm'),(850,165,4,'PIO-Kern','PC, ISR, OSR, X'),(1085,155,4,'GPIO','pins, directions')]:
    svg.append(f'<rect x="{x}" y="790" width="{w}" height="66" rx="7" fill="#1c293b" stroke="{colors[k]}"/>')
    label(x+w/2,816,a,17,colors[k],'middle')
    label(x+w/2,840,b,13,'#c1cee0','middle')
for x,s in [(265,'→'),(484,'⇄'),(814,'⇄'),(1050,'→')]:
    label(x,831,s,26,'#edf3ff','middle')
label(36,891,'Direkt zum Kern gehen auch run, step und sync2 aus der Synchronisation sowie payload aus dem SPI-Modul.',15,'#afc1da')
Path('docs/tinypio-map.svg').write_text('\n'.join(svg+['</svg>']))
print(counts)
