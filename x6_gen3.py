# -*- coding: utf-8 -*-
"""X6 Gen3 (Rubi/Zafiro) - convertidor de saves. Funciona en Windows, Linux y Mac con Python 3.
  python x6_gen3.py svg2sav  archivo.svg            -> archivo.sav (128 KB)
  python x6_gen3.py sav2svg  plantilla.svg save.sav -> save_x6.svg
  python x6_gen3.py ring2std save.sa1               -> save_128k.sav   (el .sa1 de 64 KB del hack / VBA chino)
"""
import sys,os,struct
EW=0x8910; IW=0x910
CHUNK=3968
# tamaños reales por perfil: (SB2, SB1, Storage)
PROF={'RS':(3884,0x3D88,0x83D0),'FRLG':(0xF24,0x3D68,0x83D0)}
# Equipo "vivo" que el juego copia desde/hacia SaveBlock1: (offset cuenta en SB1, offset equipo en SB1, [(dir cuenta, dir equipo), ...])
PARTY={'RS':(0x234,0x238,[(0x03004360,0x03004370),(0x03004350,0x03004360)]),
       'FRLG':(0x34,0x38,[(0x02024029,0x02024284),(0x02023F89,0x020241E4)])}
def mon_ok(m):
    if len(m)<100 or not any(m[:8]): return False
    pid,oid=struct.unpack_from('<II',m,0); key=pid^oid
    dec=b''.join(struct.pack('<I',struct.unpack_from('<I',m,0x20+4*i)[0]^key) for i in range(12))
    return (sum(struct.unpack('<24H',dec))&0xFFFF)==struct.unpack_from('<H',m,0x1C)[0] and 1<=m[84]<=100
def mem(d,a): return (IW+a-0x03000000) if a>=0x03000000 else (EW+a-0x02000000)
def live_party(d,prof):
    _,_,cands=PARTY[prof]
    for ca,pa in cands:
        n=d[mem(d,ca)]; o=mem(d,pa)
        if 1<=n<=6 and all(mon_ok(d[o+100*k:o+100*k+100]) for k in range(n)): return ca,pa,n
    return None
def rd(p):
    with open(p,'rb') as f: return f.read()
def wr(p,b):
    with open(p,'wb') as f: f.write(b)
def chk(data):
    data=data+b'\0'*((-len(data))%4)
    s=sum(struct.unpack_from('<%dI'%(len(data)//4),data))&0xFFFFFFFF
    return ((s>>16)+(s&0xFFFF))&0xFFFF
def sizes(prof):
    s2,s1,sp=PROF[prof]; z={0:s2}
    for i in range(1,5): z[i]=min(CHUNK,s1-(i-1)*CHUNK)
    for i in range(5,14): z[i]=min(CHUNK,sp-(i-5)*CHUNK)
    return z
def chk_svg(d):
    if d[:18]!=b'ACTIONS GSVHeader!' or len(d)!=507017: raise SystemExit('Eso no es un .svg de GBA de la X6')
def locate(d):
    """devuelve (perfil, dir SB2, dir SB1, dir Storage)"""
    g=d[0x40:0x50].split(b'\0')[0]
    if b'RUBY' in g or b'SAPP' in g: return 'RS',0x02024EA4,0x02025734,0x020300A0
    if b'FIRE' in g or b'LEAF' in g:
        for i in range(0,0x8000-12,4):
            a,b2,c=struct.unpack_from('<III',d,IW+i)
            if 0x02000000<=a<0x02040000 and c-a==0x3DE8 and 0x02000000<=b2<0x02040000 and b2<a:
                return 'FRLG',b2,a,c
        raise SystemExit('No encontre los punteros de SaveBlock de FireRed/LeafGreen en este .svg')
    raise SystemExit('Juego no soportado todavia: %r (solo Rubi/Zafiro y Rojo Fuego/Verde Hoja)'%g)
def sections(sav,prof):
    z=sizes(prof); best={}
    for o in range(0,len(sav)-0xFFF,0x1000):
        b=sav[o:o+0x1000]; sid,c,sig,cnt=struct.unpack_from('<HHII',b,0xFF4)
        if sig!=0x08012025 or sid>13: continue
        if chk(b[:z[sid]])!=c: continue
        if sid not in best or cnt>=best[sid][0]: best[sid]=(cnt,b[:z[sid]])
    miss=[i for i in range(14) if i not in best]
    if miss: raise SystemExit('Save incompleto o de otro juego, faltan secciones %s'%miss)
    return {k:v[1] for k,v in best.items()}
def block(sid,data,cnt):
    b=bytearray(0x1000); b[:len(data)]=data
    struct.pack_into('<HHII',b,0xFF4,sid,chk(data),0x08012025,cnt); return bytes(b)
def build(secs):
    out=bytearray(b'\xff'*0x20000)
    for sid in range(14):
        out[sid*0x1000:(sid+1)*0x1000]=block(sid,secs[sid],2)
        out[0xE000+sid*0x1000:0xE000+(sid+1)*0x1000]=block(sid,secs[sid],1)
    return bytes(out)
def addrs(prof,sb2,sb1,pks):
    z=sizes(prof); A={0:sb2}
    for i in range(1,5): A[i]=sb1+(i-1)*CHUNK
    for i in range(5,14): A[i]=pks+(i-5)*CHUNK
    return A,z
def svg2sav(svg,out):
    d=rd(svg); chk_svg(d); prof,sb2,sb1,pks=locate(d); A,z=addrs(prof,sb2,sb1,pks)
    d=bytearray(d); lp=live_party(d,prof)
    if lp:
        ca,pa,n=lp; oc,op,_=PARTY[prof]; b1=EW+sb1-0x02000000
        d[b1+oc:b1+oc+4]=struct.pack('<I',n); d[b1+op:b1+op+600]=d[mem(d,pa):mem(d,pa)+600]
    else: print('AVISO: no encontre el equipo vivo; se usa el de SaveBlock1')
    s={i:bytes(d[EW+A[i]-0x02000000:EW+A[i]-0x02000000+z[i]]) for i in range(14)}
    wr(out,build(s)); print('Listo (%s):'%prof,out)
def sav2svg(tpl,sav,out):
    svg=bytearray(rd(tpl)); svg0=bytes(svg); chk_svg(svg); prof,sb2,sb1,pks=locate(bytes(svg)); A,z=addrs(prof,sb2,sb1,pks)
    s=sections(rd(sav),prof)
    for i in (0,1,2,3,4,5,6,7,8,9,10,11,12,13):
        o=EW+A[i]-0x02000000; svg[o:o+z[i]]=s[i]
    lp=live_party(bytes(svg0),prof)
    if lp:
        ca,pa,_=lp; oc,op,_=PARTY[prof]; b1=EW+sb1-0x02000000
        n=struct.unpack_from('<I',svg,b1+oc)[0]
        svg[mem(svg,ca)]=n; svg[mem(svg,pa):mem(svg,pa)+600]=svg[b1+op:b1+op+600]
    else: print('AVISO: no encontre donde esta el equipo vivo en la plantilla; el equipo puede no cambiar')
    wr(out,bytes(svg)); print('Listo (%s):'%prof,out)
def ring2std(sa,out): wr(out,build(sections(rd(sa),'RS'))); print('Listo:',out)
def main(a):
    if len(a)<2: print(__doc__); return
    c,r=a[0],a[1:]; base=os.path.splitext(r[0])[0]
    if c=='svg2sav': svg2sav(r[0],r[1] if len(r)>1 else base+'.sav')
    elif c=='sav2svg': sav2svg(r[0],r[1],r[2] if len(r)>2 else os.path.splitext(r[1])[0]+'_x6.svg')
    elif c=='ring2std': ring2std(r[0],r[1] if len(r)>1 else base+'_128k.sav')
    else: print(__doc__)
if __name__=='__main__': main(sys.argv[1:])
