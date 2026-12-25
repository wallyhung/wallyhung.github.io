"""把名片上的 logo 图案画成矢量图（圆环＋日出＋山线）。改颜色或粗细后重跑：python site_source/make_logo.py"""
import math, os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', 'img', 'brand')

def taper(P, w, n=48):
    pts = []
    for s in range(len(P)//3):
        a, b, c, d = P[3*s:3*s+4]
        for i in range(n+1):
            t = i/n; u = 1-t
            pts.append(tuple(u**3*a[k]+3*u*u*t*b[k]+3*u*t*t*c[k]+t**3*d[k] for k in (0, 1)))
    L, R, N = [], [], len(pts)
    for i, (x, y) in enumerate(pts):
        a = pts[max(0, i-1)]; b = pts[min(N-1, i+1)]
        dx, dy = b[0]-a[0], b[1]-a[1]; l = math.hypot(dx, dy) or 1; h = w(i/(N-1))/2
        L.append((x-dy/l*h, y+dx/l*h)); R.append((x+dy/l*h, y-dx/l*h))
    return 'M'+'L'.join('%.1f %.1f' % p for p in L+R[::-1])+'Z'

def ring(k=1):
    o, i = [], []
    for j in range(141):
        t = j/140; a = math.radians(72+298*t)
        w = k*40*math.sin(math.pi*t)**.8*(1 if t < .5 else 1-.45*(t-.5)*2)
        for lst, s in ((o, 1), (i, -1)):
            lst.append((910+(350+s*w/2)*math.cos(a), 402+(316+s*w/2)*math.sin(a)))
    return 'M'+'L'.join('%.1f %.1f' % p for p in o+i[::-1])+'Z'

def hump(m, e=2): return lambda t: e+(m-e)*math.sin(math.pi*t)**.7

def svg(ring_c, sun_c, small=False):
    k = 1.75 if small else 1
    d = [ring(1.45 if small else 1),
         taper([(80,706),(300,560),(560,500),(800,550),(960,585),(1110,660),(1268,714)], hump(21*k, 2*k)),
         taper([(885,560),(1090,480),(1400,480),(1712,668)], lambda t: k*(2+15*math.sin(math.pi*min(1,.12+t*.88))**.7))]
    if not small:
        d += [taper([(465,622),(740,560),(900,610),(1165,720)], hump(9)),
              taper([(975,590),(1120,545),(1280,545),(1450,588)], hump(8)),
              taper([(1045,614),(1150,585),(1260,590),(1375,612)], hump(7))]
    sun = 'M766 512A162 162 0 1 1 1088 512Q985 524 895 563Q830 542 766 534Z'
    grad = lambda i, c, v: '<linearGradient id="%s" gradientUnits="userSpaceOnUse" x1="%d" y1="%d" x2="%d" y2="%d"><stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient>' % ((i,)+v+c)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="60 50 1680 700"><defs>'
            + grad('g', ring_c, (60, 50, 1740, 750)) + grad('s', sun_c, (900, 300, 900, 560)) + '</defs>'
            + '<path fill="url(#s)" d="%s"/>' % sun + ''.join('<path fill="url(#g)" d="%s"/>' % x for x in d) + '</svg>')

def lockup(font):
    """页脚用的完整 logo：图案＋ORIENTAL HORIZON＋HOSPITALITY，字已转成图形，不依赖字体。"""
    from fontTools.ttLib import TTFont
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    f = TTFont(font); gs, cm, up = f.getGlyphSet(), f.getBestCmap(), f['head'].unitsPerEm
    def line(s, size, gap, y):
        k = min(size/up, (1640-gap*(len(s)-1))/sum(gs[cm[ord(c)]].width for c in s)); w = sum(gs[cm[ord(c)]].width*k+gap for c in s)-gap; x = 900-w/2; out = ''
        for c in s:
            pen = SVGPathPen(gs, ntos=lambda v: '%.1f' % v); gs[cm[ord(c)]].draw(TransformPen(pen, (k, 0, 0, -k, x, y))); out += pen.getCommands(); x += gs[cm[ord(c)]].width*k+gap
        return '<path fill="url(#t)" stroke="#DDC08A" stroke-width="3" d="%s"/>' % out
    m = svg(('#EBD6A6', '#C9A565'), ('#F8DC92', '#D9B061')).replace('viewBox="60 50 1680 700"', 'viewBox="60 50 1680 966"')
    m = m.replace('</defs>', '<linearGradient id="t" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#F0DCAE"/><stop offset="1" stop-color="#C9A565"/></linearGradient></defs>')
    return m.replace('</svg>', line('ORIENTAL HORIZON', 152, 12, 896)+line('HOSPITALITY', 92, 34, 1010)+'</svg>')

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    pale = (('#EBD6A6', '#C9A565'), ('#F8DC92', '#D9B061')); deep = (('#B98B3E', '#8E6526'), ('#D9A441', '#B07F2E'))
    for name, c, s in (('mark-gold.svg', pale, False), ('mark.svg', deep, False), ('mark-gold-s.svg', pale, True), ('mark-s.svg', deep, True)):
        open(os.path.join(OUT, name), 'w', newline='\n').write(svg(c[0], c[1], s))
    p = r'C:\Windows\Fonts\FELIXTI.TTF'
    if os.path.exists(p):
        open(os.path.join(OUT, 'lockup-gold.svg'), 'w', newline='\n').write(lockup(p))
