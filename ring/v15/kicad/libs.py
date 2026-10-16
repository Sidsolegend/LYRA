import sys; sys.path.insert(0,'.')
from sexp import *
import copy
LIB='/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols/'
_cache={}
def libsyms(lib):
    if lib not in _cache:
        root=parse(open(LIB+lib+'.kicad_sym').read())[0]
        _cache[lib]={s[1]:s for s in find(root,'symbol')}
    return _cache[lib]
def get(lib,name):
    syms=libsyms(lib); s=copy.deepcopy(syms[name])
    ext=find1(s,'extends')
    if ext:
        parent=get(lib,ext[1])
        props={p[1]:p for p in find(s,'property')}
        out=[Sym('symbol'),name]
        for it in parent[2:]:
            if isinstance(it,list) and it[0]=='property' and it[1] in props: out.append(props.pop(it[1]))
            elif isinstance(it,list) and it[0]=='symbol':
                sub=copy.deepcopy(it); sub[1]=sub[1].replace(ext[1],name,1); out.append(sub)
            else: out.append(it)
        out+= list(props.values())
        s=out
    return s
def pins(s):
    res=[]
    def walk(x):
        for i in x:
            if isinstance(i,list):
                if i and i[0]=='pin':
                    at=find1(i,'at'); nm=find1(i,'name'); nu=find1(i,'number')
                    res.append(dict(num=nu[1],name=nm[1],x=float(at[1]),y=float(at[2]),rot=float(at[3]) if len(at)>3 else 0.0,etype=str(i[1])))
                else: walk(i)
    walk(s); return res
if False:
    for lib,n in [('MCU_Espressif','ESP32-C3'),('Sensor_Motion','LSM6DS3'),('Regulator_Linear','XC6206PxxxMR'),('Battery_Management','LTC4054ES5-4.2'),('Transistor_FET','AO3400A'),('Device','Antenna_Chip'),('Device','Crystal_GND24')]:
        s=get(lib,n); fp=[p for p in find(s,'property') if p[1]=='Footprint']
        print('##',n,fp[0][2] if fp else '', ' '.join('%s:%s(%s)'%(p['num'],p['name'],p['etype']) for p in pins(s)))
