import schemdraw, schemdraw.elements as elm
schemdraw.config(fontsize=11, unit=2.6, lw=1.3)
GREY='#444'; BLUE='#06c'

def box(d, x0, y0, x1, y1, text, fs=10):
    for a,b in [((x0,y0),(x1,y0)),((x1,y0),(x1,y1)),((x1,y1),(x0,y1)),((x0,y1),(x0,y0))]:
        d.add(elm.Line().at(a).to(b))
    d.add(elm.Label().at(((x0+x1)/2,(y0+y1)/2)).label(text, fontsize=fs))

def rails(d, top, bottom, X, lt, rt='0V'):
    d.add(elm.Line().at((0,top)).to((0,bottom)).color('#b00'))
    d.add(elm.Line().at((X,top)).to((X,bottom)))
    d.add(elm.Label().at((0,top+0.5)).label(lt, color='#b00'))
    d.add(elm.Label().at((X,top+0.5)).label(rt))

def start(d, y, num):
    d.add(elm.Label().at((-0.9,y)).label(num, fontsize=9, color='#666'))
    d.add(elm.Dot().at((0,y))); d.add(elm.Line().at((0,y)).right(0.6))

def finish(d, p, X, y):
    d.add(elm.Line().at(p).to((X,y))); d.add(elm.Dot().at((X,y)))

def tap(d, at, text, dy=-1.0):
    d.add(elm.Dot().at(at))
    d.add(elm.Line().at(at).down(abs(dy)).color(BLUE).linestyle('--'))
    d.add(elm.Label().at((at[0], at[1]-abs(dy)-0.45)).label(text, fontsize=9, color=BLUE))

def note(d, y, text):
    d.add(elm.Label().at((0,y)).label(text, fontsize=9, halign='left', color=GREY))

def pump_station(path):
    X=30
    with schemdraw.Drawing(file=path, show=False) as d:
        d.config(bgcolor='white')
        d.add(elm.Label().at((0,4.4)).label('RTU-100 pump station: 12V power and hardware interlocks (ladder view, budget build)', fontsize=14, halign='left'))
        note(d, 3.5, '12V 10A supply -> F1 10A inline at the supply -> +12V rail. Every load returns to 0V. 1N4007 across every coil and across the pump. Blue = PC817 input taps.')
        top,bottom=2.2,-27.5
        rails(d, top, bottom, X, '+12V (after F1 10A)')
        # 1 K1 chain
        y=0; start(d,y,'1')
        es=d.add(elm.Button(nc=True).right().label('E-stop\n(NC)', loc='top'))
        zs=d.add(elm.Switch(nc=True).right().label('ZS-001\nboard down', loc='top'))
        ll=d.add(elm.Switch(nc=True).right().label('LSLL-100 + tray\nfloats, closed dry', loc='top'))
        k1=d.add(elm.Inductor2(loops=3).right().label('K1 coil', loc='top'))
        finish(d,k1.end,X,y)
        tap(d, zs.end, 'PC817 IN1: E-stop + board down\n-> GPIO39')
        tap(d, k1.start, 'PC817 IN2: K1 chain OK\n-> GPIO35', dy=-2.4)
        # 2 pump
        y=-6.0; start(d,y,'2')
        d.add(elm.Fuse().right().label('F2 3A', loc='top'))
        kc=d.add(elm.Switch().right().label('K1 contact\n30-87', loc='top'))
        nd=kc.end; d.add(elm.Dot().at(nd))
        d.add(elm.Switch().right().label('HOA A: AUTO', loc='top'))
        ch1=d.add(elm.Switch().right().label('Relay CH1 NO\nGPIO25 run', loc='top'))
        d.add(elm.Line().right(2.6))
        pp=(ch1.end[0]+2.6, ch1.end[1]); d.add(elm.Dot().at(pp))
        kfd=d.add(elm.Switch().at(pp).right().label('K-FD contact\n(common feed)', loc='top', fontsize=9))
        m=d.add(elm.Motor().right().label('P-101 pump', loc='bottom'))
        finish(d,m.end,X,y)
        d.add(elm.Dot().at(m.start)); d.add(elm.Line().at(m.start).up(1.4).color(BLUE).linestyle('--'))
        d.add(elm.Label().at((m.start[0]+0.2,y+1.8)).label('PC817 IN3: pump running -> GPIO36', fontsize=9, color=BLUE, halign='left'))
        # HAND branch with diode
        hy=y-2.2
        d.add(elm.Line().at(nd).to((nd[0],hy)))
        h=d.add(elm.Switch().at((nd[0],hy)).right().label('HOA A: HAND\n(spring return)', loc='bottom'))
        hn=h.end; d.add(elm.Dot().at(hn))
        dd=d.add(elm.Diode().right().label('D-HAND\n1N5408', loc='bottom', fontsize=9))
        d.add(elm.Line().at(dd.end).to((pp[0],hy)))
        d.add(elm.Line().at((pp[0],hy)).to(pp))
        # HAND conductor out
        d.add(elm.Line().at(hn).down(1.6))
        d.add(elm.Line().at((hn[0],hy-1.6)).right(1.0))
        d.add(elm.Label().at((hn[0]+1.2,hy-1.6)).label('HAND conductor -> Tank A and Tank B feed cables (drives K-HAND-A / K-HAND-B)', fontsize=9, halign='left'))
        # 3 alarm lamp
        y=-13.4; start(d,y,'3')
        d.add(elm.Fuse().right().label('F3 1A', loc='top'))
        d.add(elm.Switch().right().label('Relay CH2 NO\nGPIO26', loc='top'))
        lp=d.add(elm.Lamp().right().label('XA-100 alarm lamp\n12V LED', loc='top'))
        finish(d,lp.end,X,y)
        # 4/5 feeds: tags, not tied to 0V
        for y,n,f,t,L in [(-16.2,'4','F4 5A','Tank A','about 1.6 m'),(-18.6,'5','F5 5A','Tank B','about 2.6 m')]:
            start(d,y,n)
            fu=d.add(elm.Fuse().right().label(f, loc='top'))
            d.add(elm.Line().right(1.0))
            e=fu.end[0]+1.0; box(d,e,y-0.45,e+3.0,y+0.45,f'{t} +12V',9)
            d.add(elm.Label().at((e+3.4,y)).label(f'4-core 18 AWG feed, {L} (guess): +12V, 0V, HAND, FD', fontsize=9, halign='left'))
        # 6 fill demand input
        y=-21.4; d.add(elm.Label().at((-0.9,y)).label('6', fontsize=9, color='#666'))

        box(d,0.6,y-0.45,3.5,y+0.45,'FD in',9)
        d.add(elm.Label().at((6.2,y+1.2)).label('FD-A and FD-B arrive on the feed cables, already OR-ed by a diode at each tank site', fontsize=9, halign='left', color=GREY))
        d.add(elm.Line().at((3.5,y)).right(3.0))
        opt=6.5; box(d,opt,y-0.7,opt+5,y+0.7,'PC817 IN4 (1k on module)',9)
        d.add(elm.Line().at((opt+5,y)).to((X,y))); d.add(elm.Dot().at((X,y)))
        d.add(elm.Label().at((opt+5.3,y+0.35)).label('-> GPIO13 "a tank wants water"', fontsize=9, color=BLUE, halign='left'))
        d.add(elm.Dot().at((5.0,y)))
        d.add(elm.Line().at((5.0,y)).down(1.6))
        d.add(elm.Line().at((5.0,y-1.6)).right(3.0))
        kf=d.add(elm.Inductor2(loops=3).right().label('K-FD coil (dead-head guard, AUTO and HAND)', loc='bottom', fontsize=9))
        d.add(elm.Line().at(kf.end).to((X,y-1.6))); d.add(elm.Dot().at((X,y-1.6)))
        # 7 logic power
        y=-24.6; start(d,y,'7')
        f6=d.add(elm.Fuse().right().label('F6 1A', loc='top'))
        x0=f6.end[0]; box(d,x0,y-0.7,x0+4.2,y+0.7,'Buck 12V -> 5V')
        d.add(elm.Line().at((x0+4.2,y)).right(1.2))
        d.add(elm.Label().at((x0+5.6,y+0.4)).label('5V -> ESP32 5V pin, relay board DC+, YF-S401 (10k/20k divider to GPIO27)', fontsize=9, halign='left'))
        d.add(elm.Line().at((x0+2.1,y-0.7)).down(1.4))
        d.add(elm.Line().at((x0+2.1,y-2.1)).to((X,y-2.1))); d.add(elm.Dot().at((X,y-2.1)))
        note(d,-29.0,'Dry contacts to 3.3V logic (10k pull-up, 1k series + 3.6V zener to 0V, 100 nF): HOA HAND GPIO32, HOA AUTO GPIO33, Local/Remote GPIO34, LSL-100 float GPIO16. PC817 output side on 3.3V, never 5V.')
        note(d,-29.9,'Any one of E-stop, ZS-001, LSLL-100 or a drip-tray float opening drops K1: pump stops in AUTO and HAND, and the HAND conductor goes dead. AUTO stays off until RESET or HOA to OFF (PLC).')
        note(d,-30.8,'D-HAND stops AUTO from back-feeding the HAND conductor. HAND springs back to OFF (hold-to-run). F4/F5 5A each (tank site draws up to about 3A).')
        note(d,-31.7,'K-FD sits right before the pump in the common feed: in AUTO and HAND the pump runs only while some fill valve has power, so a welded CH1 or hung RTU cannot dead-head it.')

def tank_site(path):
    X=30
    with schemdraw.Drawing(file=path, show=False) as d:
        d.config(bgcolor='white')
        d.add(elm.Label().at((0,4.4)).label('RTU-200 tank site, Tank A (RTU-300 for Tank B is identical with tags 3xx)', fontsize=14, halign='left'))
        note(d,3.5,'Feed cable from F4 (or F5) lands on a 4-way terminal strip in the RTU box: +12V, 0V, HAND, FD. 1N4007 across every coil. Blue = PC817 input taps.')
        top,bottom=2.2,-28.5
        rails(d, top, bottom, X, '+12V feed')
        # 1 LSHH -> K-201
        y=0; start(d,y,'1')
        d.add(elm.Fuse().right().label('Fc 1A', loc='top'))
        d.add(elm.Switch(nc=True).right().label('LSHH-201\nopens when wet', loc='top'))
        kc=d.add(elm.Inductor2(loops=3).right().label('K-201 coil', loc='top'))
        finish(d,kc.end,X,y)
        tap(d,kc.start,'PC817 IN2: LSHH healthy\n-> GPIO35')
        # 2 HAND relay coil
        y=-4.0
        d.add(elm.Label().at((-0.9,y)).label('2', fontsize=9, color='#666'))
        box(d,0.6,y-0.45,2.2,y+0.45,'HAND',9)
        d.add(elm.Line().at((2.2,y)).right(5.0))
        kh=d.add(elm.Inductor2(loops=3).right().label('K-HAND-A coil', loc='top'))
        finish(d,kh.end,X,y)
        d.add(elm.Label().at((2.2,y-0.9)).label('from pump station, live only with HOA in HAND and K1 healthy', fontsize=8, halign='left', color=GREY))
        # 3 fill valve
        y=-8.4; start(d,y,'3')
        d.add(elm.Fuse().right().label('Fa 2A', loc='top'))
        k=d.add(elm.Switch().right().label('K-201 contact\n30-87', loc='top'))
        a=k.end; d.add(elm.Dot().at(a))
        c1=d.add(elm.Switch().right().label('Relay CH1 NO\nGPIO25 fill', loc='top'))
        b=c1.end; d.add(elm.Dot().at(b))
        d.add(elm.Line().at(b).right(1.2))
        vn=(b[0]+1.2,y)
        v1=d.add(elm.Inductor2(loops=4).right().label('XV-201 fill valve', loc='top'))
        finish(d,v1.end,X,y)
        hy=y-2.0
        d.add(elm.Line().at(a).to((a[0],hy)))
        d.add(elm.Switch().at((a[0],hy)).right().label('K-HAND-A contact', loc='bottom'))
        d.add(elm.Line().at((b[0],hy)).to(b))
        # FD branch from valve node
        d.add(elm.Dot().at(vn))
        d.add(elm.Line().at(vn).up(1.6).color(BLUE).linestyle('--'))
        d.add(elm.Label().at((vn[0]+0.2,y+1.9)).label('PC817 IN1: fill valve powered -> GPIO33', fontsize=9, color=BLUE, halign='left'))
        d.add(elm.Line().at(vn).down(4.4))
        fd=d.add(elm.Diode().at((vn[0],y-4.4)).right().label('D-FD 1N4007', loc='bottom', fontsize=9))
        box(d,fd.end[0],y-4.85,fd.end[0]+1.6,y-3.95,'FD',9)
        d.add(elm.Label().at((fd.end[0]+2.0,y-4.4)).label('to pump station IN4 (GPIO13)', fontsize=9, halign='left'))
        # 4 supply valve
        y=-15.0; start(d,y,'4')
        d.add(elm.Fuse().right().label('Fb 2A', loc='top'))
        c2=d.add(elm.Switch().right().label('Relay CH2 NO\nGPIO26 supply', loc='top'))
        d.add(elm.Line().at(c2.end).right(1.2))
        sp=(c2.end[0]+1.2,y)
        v2=d.add(elm.Inductor2(loops=4).right().label('XV-202 supply valve', loc='top'))
        finish(d,v2.end,X,y)
        tap(d,sp,'PC817 IN3 -> GPIO34, and Q1 gate:\n10k / 4.7k divider, 100k pull-down')
        # 5 lights
        y=-19.0; start(d,y,'5')
        d.add(elm.Line().right(2.6).label('after Fc', loc='top', fontsize=9))
        ls=d.add(elm.Switch().right().label('LSL-201\nclosed when wet', loc='top'))
        n=ls.end; d.add(elm.Dot().at(n))
        led=d.add(elm.LED().right().label('XL-202 service\nlights, <0.3A', loc='top'))
        d.add(elm.Line().right(1.0))
        x0=led.end[0]+1.0; box(d,x0,y-0.6,x0+3.8,y+0.6,'Q1 IRLZ44N',9)
        d.add(elm.Line().at((x0+3.8,y)).to((X,y))); d.add(elm.Dot().at((X,y)))
        tap(d,n,'PC817 IN4: above emergency floor\n-> GPIO32')
        # 6 logic
        y=-22.6; start(d,y,'6')
        d.add(elm.Line().right(2.6).label('after Fc', loc='top', fontsize=9))
        x0=3.2; box(d,x0,y-0.7,x0+4.2,y+0.7,'Buck 12V -> 5V')
        d.add(elm.Line().at((x0+4.2,y)).right(1.2))
        d.add(elm.Label().at((x0+5.6,y+0.4)).label('5V -> ESP32, relay board DC+.  LSH-x01 fill stop -> GPIO17 (dry contact, 10k pull-up, 1k series + 3.6V zener)', fontsize=9, halign='left'))
        d.add(elm.Line().at((x0+2.1,y-0.7)).down(1.2))
        d.add(elm.Line().at((x0+2.1,y-1.9)).to((X,y-1.9))); d.add(elm.Dot().at((X,y-1.9)))

        # 7 low-level lamp on LSL-202 (fill start float)
        y=-26.4; start(d,y,'7')
        d.add(elm.Line().right(2.6).label('after Fc', loc='top', fontsize=9))
        lf=d.add(elm.Switch().right().label('LSL-202 (45 mm)\nclosed when BELOW', loc='top'))
        n7=lf.end; d.add(elm.Dot().at(n7))
        r7=d.add(elm.Resistor().right().label('1k', loc='top'))
        l7=d.add(elm.LED().right().label('XL-203 low-level\nlamp (or buzzer)', loc='top'))
        finish(d,l7.end,X,y)
        d.add(elm.Line().at(n7).down(1.2).color(BLUE).linestyle('--'))
        d.add(elm.Label().at((n7[0]+0.2,y-1.6)).label('33k / 10k divider + 3.6V zener -> GPIO16 "below fill start" (2.8V at 12V, 3.1V at 13.2V)', fontsize=9, color=BLUE, halign='left'))
        note(d,-30.2,'LSHH-201 removes power from the fill valve in hardware in AUTO and in HAND, whatever the RTU or the PLC commands.')
        note(d,-31.1,'The service lights stay on only while the tank is above its emergency floor AND the supply valve has power: a lamp the attacker cannot fake from the network.')
        note(d,-32.0,'FD (fill demand) goes high whenever the fill valve has power, so the pump station sees a real fill request without the network.')
        note(d,-33.8,'Lamp path has no relay and no RTU: float -> 1k -> lamp. Load about 15 mA plus 0.3 mA divider, far under the float rating of 0.5A / 10W.')
        note(d,-32.9,'Level is four floats per tower, no analog sensor: LSL-x01 15 mm (lights), LSL-x02 45 mm (fill start), LSH-x01 100 mm (fill stop), LSHH-x01 115 mm (hard trip). Float leads leave through the jar lid and run down one tower leg.')

pump_station('./pump-station-schematic.svg')
tank_site('./tank-site-schematic.svg')
import cairosvg
for n in ['pump-station-schematic','tank-site-schematic']:
    cairosvg.svg2png(url=f'./{n}.svg', write_to=f'./{n}.png', output_width=1800)
print('ok')
