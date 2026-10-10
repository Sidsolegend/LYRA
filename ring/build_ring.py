# LYRA ring - builds the modified Guardians of Oa parts and runs the fit check.
# Reads the original MakerWorld .3mf directly, writes STLs + fit_check.png next to this file.
# Needs: pip install trimesh manifold3d shapely matplotlib numpy rtree
import os, re, zipfile
HERE=os.path.dirname(os.path.abspath(__file__))
SRC=os.path.expanduser("~/Desktop/Guardians_Of_Oa's_Green_Lantern_Ring_-_MakerWorld_Upload.3mf")
def load(n):
    import numpy as np, trimesh
    s=zipfile.ZipFile(SRC).read(f'3D/Objects/object_{n}.model').decode()
    v=np.array(re.findall(r'<vertex x="([-\d.e]+)" y="([-\d.e]+)" z="([-\d.e]+)"',s),float)
    t=np.array(re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"',s),int)
    return trimesh.Trimesh(v,t,process=True)
def main_body(n):   # object_2 = US 9 band, object_3 = 02_Logo_Frame; drop degenerate slivers
    return max(load(n).split(only_watertight=False),key=lambda p:len(p.faces))
import numpy as np, trimesh, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
from trimesh.creation import box, cylinder
OUT=HERE+'/'
ENG='manifold'
CZ=-0.87                 # bore centre z
BORE_D=19.8              # US 10
SEAT=-12.63              # band seat top / frame bottom
BAT=(10.0,12.0,3.0)      # x, y, thickness
FLOOR=0.6
bat_bot=CZ-BORE_D/2-FLOOR            # -11.37
bat_top=bat_bot-BAT[2]               # -14.37
PCB=(20.0,22.0,0.8); PARTS_H=1.0
pcb_bot=bat_top; pcb_top=pcb_bot-PCB[2]; parts_top=pcb_top-PARTS_H
CAV=(21.2,27.6,4.75)                 # frame cavity x,y,depth
PEGS=[(-9.0,4.5),(9.0,-4.5)]; POST_R=2.5
CHARGE=[(5.0,9.0),(8.2,9.0)]; CHARGE_D=1.6   # band coords = KiCad x mirrored; matches TP_CHG+/- pads
                                             # 1.5 mm brass rod: FDM holes print ~0.1 small -> 1.6 = snug, glue it
SOCK=(5.5,10.4,-1.5,5.0)        # battery-socket pocket x0,x1,y0,y1 (under PCB, bottom side)
MOTOR=(-8.5,10.6); MOTOR_R=3.3    # 6 mm coin motor pocket (r incl. 0.3 clearance)
MOTOR_FLOOR=-11.55              # thin face plate here, keep ~0.65 mm under it
POCKET_FLOOR=-10.5              # pocket bottom z (gives ~3.9 mm under the PCB)

def bx(x0,x1,y0,y1,z0,z1):
    z0,z1=min(z0,z1),max(z0,z1); b=box(extents=[x1-x0,y1-y0,z1-z0]); b.apply_translation([(x0+x1)/2,(y0+y1)/2,(z0+z1)/2]); return b
def ycyl(r,length=40):
    c=cylinder(radius=r,height=length,sections=256)
    c.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0])); c.apply_translation([0,0,CZ]); return c
def zcyl(x,y,r,z0,z1):
    c=cylinder(radius=r,height=abs(z1-z0),sections=64); c.apply_translation([x,y,(z0+z1)/2]); return c

band=main_body(2)
# floor under the battery: fill old 15 mm opening + new pocket footprint from battery plane to the bore
fill=trimesh.boolean.union([zcyl(0,0,7.6,bat_bot,-3.0),bx(-5.5,5.5,-6.5,6.5,bat_bot,-3.0)],engine=ENG)
fill=trimesh.boolean.difference([fill,ycyl(BORE_D/2)],engine=ENG)
b=trimesh.boolean.union([band,fill],engine=ENG)
cuts=[ycyl(BORE_D/2), bx(-5.5,5.5,-6.5,6.5,SEAT-1,bat_bot)]
cuts+= [zcyl(x,y,CHARGE_D/2,SEAT-1,CZ) for x,y in CHARGE]
cuts+= [zcyl(MOTOR[0],MOTOR[1],MOTOR_R,SEAT-1,MOTOR_FLOOR)]   # budget: socket is on TOP, no socket pocket
band_new=trimesh.boolean.difference([b]+cuts,engine=ENG)

fr=main_body(3)
T=np.eye(4); T[0,0]=-1; T[2,2]=-1; T[2,3]=SEAT-3.5745    # flip onto the seat, gems outward
fr.apply_transform(T)
cav=bx(-CAV[0]/2,CAV[0]/2,-CAV[1]/2,CAV[1]/2,SEAT+0.5,SEAT-CAV[2])
cav=trimesh.boolean.union([cav,bx(-11.3,11.3,8.2,9.2,SEAT+0.5,SEAT-CAV[2]),bx(-12.4,12.4,9.0,CAV[1]/2,SEAT+0.5,SEAT-CAV[2])],engine=ENG)  # wider at the magnet end (thick walls)
cav=trimesh.boolean.difference([cav]+[zcyl(x,y,POST_R,SEAT+1,SEAT-CAV[2]-1) for x,y in PEGS],engine=ENG)
frame_new=trimesh.boolean.difference([fr,cav],engine=ENG)

# --- solid diffuser: fills the air gap PCB -> window so touch works through plastic only,
# clamps PCB onto the battery (ledge above holds it). Print in WHITE/natural PLA.
DIFF_R=6.5                      # base disc radius in the cavity
DIFF_FLAT=4.3                   # flat centre that presses the touch pads; outside it the underside is
POCKET=1.65                     # pocketed 1.65 mm: real 3D models (SOT-23-6 ~1.45 mm) - check_board_3d.py
OPEN=(5.50,6.07)                # plug half-axes: frame ledge opening is 5.70 x 6.27 (0.20 clearance for FDM)
LEDGE_TOP=-18.15                # window rests here
dbase=zcyl(0,0,DIFF_R,pcb_top,SEAT-CAV[2]+0.05)                      # 0.05 mm squeeze-fit slack
plug=zcyl(0,0,1.0,SEAT-CAV[2]+0.06,LEDGE_TOP); plug.apply_scale([OPEN[0],OPEN[1],1.0])
plug.apply_translation([0,0,-(plug.bounds.mean(0)[2])+(SEAT-CAV[2]+0.06+LEDGE_TOP)/2])
led=bx(-0.85,0.85,-1.25,1.25,pcb_top,pcb_top-1.3)                    # 0805 LED pocket, LED runs along Y (rot 90 on the PCB) + margin
pocket=trimesh.boolean.difference([zcyl(0,0,DIFF_R+1,pcb_top+0.1,pcb_top-POCKET),zcyl(0,0,DIFF_FLAT,pcb_top+0.2,pcb_top-POCKET-0.1)],engine=ENG)
diffuser=trimesh.boolean.difference([trimesh.boolean.union([dbase,plug],engine=ENG),led,pocket],engine=ENG)
diffuser.export(OUT+'lyra_diffuser.stl')
_dp=diffuser.copy(); _dp.apply_translation(-_dp.bounds[0]*[0,0,1])
_dp.export(OUT+'lyra_diffuser_PRINT.stl')   # window face (plug) on the bed: the pocketed underside would
                                            # leave a 1.65 mm mid-air ring if printed base-down

for m,n in ((band_new,'band'),(frame_new,'frame'),(diffuser,'diffuser')):
    print(n,'watertight',m.is_watertight,'vol %.0f'%m.volume,'bounds',m.bounds.round(2).tolist())
def clean(m):
    # drop stray slivers (2-10 triangle bits left from the original model's texture) so the STL is one solid
    parts = [p for p in m.split(only_watertight=False) if p.is_watertight and abs(p.volume) > 5.0]
    return trimesh.util.concatenate(parts) if len(parts) > 1 else parts[0]
band_new, frame_new = clean(band_new), clean(frame_new)
band_new.export(OUT+'lyra_band_US10.stl'); frame_new.export(OUT+'lyra_logo_frame_hollow.stl')
_bp=band_new.copy(); _bp.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0])); _bp.apply_translation(-_bp.bounds[0]*[0,0,1])
_bp.export(OUT+'lyra_band_US10_PRINT.stl')  # ring axis vertical: least overhang (print_check), tree supports for the cavity

# --- fit check: every internal part must not collide with plastic
solid=trimesh.boolean.union([band_new,frame_new],engine=ENG)
notch=[zcyl(x,y,POST_R+0.3,pcb_bot+1,parts_top-1) for x,y in PEGS]
parts={
 'battery 301012':bx(-BAT[0]/2,BAT[0]/2,-BAT[1]/2,BAT[1]/2,bat_top,bat_bot),
 'PCB 20x27 + wings (post notches)':trimesh.boolean.difference([trimesh.boolean.union([bx(-10,10,-13.5,13.5,pcb_top,pcb_bot),bx(-12,12,9.4,13.5,pcb_top,pcb_bot)],engine=ENG)]+notch,engine=ENG),
 'top-side parts 1.0mm (+wings)':trimesh.boolean.difference([trimesh.boolean.union([bx(-9.5,9.5,-13.0,13.0,parts_top,pcb_top),bx(-11.7,11.7,9.7,13.2,parts_top,pcb_top)],engine=ENG)]+notch+[zcyl(0,0,DIFF_R+0.2,pcb_top+0.1,parts_top-0.1)],engine=ENG),
 'parts 1.1mm under diffuser rim':trimesh.boolean.difference([zcyl(0,0,DIFF_R+0.2,pcb_top,pcb_top-1.1),zcyl(0,0,4.4,pcb_top+0.1,pcb_top-1.2)],engine=ENG),
 'diffuser vs frame/band':diffuser,
 'finger (US10)':ycyl(BORE_D/2-0.01,length=29),
 'finger +0.6mm skin':ycyl(BORE_D/2+0.6,length=29),
 'battery socket TOP 6x3.5x2.0 (+Y strip)':bx(-6.0,0.0,7.3,10.8,pcb_top,pcb_top-2.0),
 'coin motor 6x2.7':zcyl(MOTOR[0],MOTOR[1],3.0,pcb_bot,pcb_bot+2.7),
}
voids=trimesh.boolean.union([bx(-5.5,5.5,-6.5,6.5,SEAT-1,bat_bot),zcyl(MOTOR[0],MOTOR[1],MOTOR_R,SEAT-1,MOTOR_FLOOR)],engine=ENG)
solid_d=trimesh.boolean.union([solid,diffuser],engine=ENG)   # top-side parts must also clear the diffuser
for k,p in parts.items():
    ref=voids if 'skin' in k else (solid if k.startswith('diffuser') else solid_d)
    i=trimesh.boolean.intersection([ref,p],engine=ENG)
    print('%-26s collision volume %.3f mm3'%(k,i.volume if len(i.faces) else 0.0))
# clearances
print('battery->finger floor %.2f mm'%(CZ-BORE_D/2-bat_bot))
# plastic left under each pocket floor (ray toward the finger side, +z)
def under(x0,x1,y0,y1,zf):
    X,Y=np.meshgrid(np.arange(x0+0.2,x1-0.1,0.2),np.arange(y0+0.2,y1-0.1,0.2)); O=np.c_[X.ravel(),Y.ravel(),np.full(X.size,zf+0.01)]
    loc,idx,_=band_new.ray.intersects_location(O,np.tile([0,0,1],(len(O),1)),multiple_hits=False)
    return (loc[:,2]-zf).min() if len(loc) else float('nan'), len(O)-len(set(idx))
for nm,args in (('battery pocket',(-5.5,5.5,-6.5,6.5,bat_bot)),('motor pocket',(MOTOR[0]-2.9,MOTOR[0]+2.9,MOTOR[1]-2.9,MOTOR[1]+2.9,MOTOR_FLOOR))):
    t,miss=under(*args); print('%-15s min plastic under floor %.2f mm, rays with NO plastic (hole) %d'%(nm,t,miss))
print('parts top -> cavity ceiling %.2f mm'%(parts_top-(SEAT-CAV[2])))
for x,y in CHARGE:
    print('charge hole (%.0f,%.0f): length through plastic to PCB pad gap: pad at z %.2f'%(x,y,pcb_bot))


bat_bot,bat_top,pcb_bot,pcb_top,parts_top,cav_top=(bat_bot,bat_top,pcb_bot,pcb_top,parts_top,SEAT-CAV[2])
band, fr = band_new, frame_new   # verify the MODIFIED parts

# skin thickness above cavity ceiling: rays going -z from just inside cavity ceiling
xs=np.arange(-10.4,10.5,0.25); ys=np.arange(-13.5,13.6,0.25)
X,Y=np.meshgrid(xs,ys); O=np.c_[X.ravel(),Y.ravel(),np.full(X.size,cav_top-0.01)]
loc,idx,_=fr.ray.intersects_location(O,np.tile([0,0,-1],(len(O),1)),multiple_hits=False)
th=np.full(len(O),np.nan); th[idx]=cav_top-loc[:,2]+0.0
T=th.reshape(X.shape)
print('skin above cavity: min %.2f mm, 1st pct %.2f mm (nan = open window hole)'%(np.nanmin(T),np.nanpercentile(T,1)))
thin=np.c_[X.ravel(),Y.ravel()][(th<0.6)]
print('points thinner than 0.6 mm:',len(thin), thin[:5].round(2).tolist())
# side wall thickness of frame at cavity mid-height
z=(cav_top-12.63)/2
s=fr.section(plane_origin=(0,0,z),plane_normal=(0,0,1))
fig,ax=plt.subplots(2,2,figsize=(14,13)); ax=ax.ravel()
for e in s.discrete: ax[0].plot(e[:,0],e[:,1],'k-',lw=.8)
ax[0].add_patch(Rectangle((-10,-11),20,22,fill=False,ec='g',lw=1.5,label='PCB 20x22'))
ax[0].add_patch(Rectangle((-5,-6),10,12,fill=False,ec='orange',lw=1.5,label='battery'))
for x,y in ((-9,4.5),(9,-4.5)): ax[0].add_patch(Circle((x,y),2.8,fill=False,ec='g',ls='--'))
for x,y in CHARGE: ax[0].add_patch(Circle((x,y),0.75,color='gold'))
ax[0].set_title('Frame at cavity mid-height (top view) + PCB/battery/charge holes'); ax[0].set_aspect('equal'); ax[0].legend(loc='upper right'); ax[0].grid(alpha=.3)
im=ax[1].imshow(T,origin='lower',extent=[xs[0],xs[-1],ys[0],ys[-1]],cmap='viridis',vmin=0,vmax=3); plt.colorbar(im,ax=ax[1],label='mm')
ax[1].set_title('Plastic thickness above cavity ceiling (white = window opening)'); ax[1].set_aspect('equal')
for a,(n,cut,idxs,lab) in zip(ax[2:],[((0,1,0),(0,0,0),(0,2),'x'),((1,0,0),(0,0,0),(1,2),'y')]):
    for m,c in ((band,'k'),(fr,'b')):
        sec=m.section(plane_origin=cut,plane_normal=n)
        if sec is not None:
            for e in sec.discrete: a.plot(e[:,idxs[0]],e[:,idxs[1]],c+'-',lw=.8)
    w=10 if lab=='x' else 12
    a.add_patch(Rectangle((-w/2,bat_top),w,bat_bot-bat_top,color='orange',alpha=.6,label='battery'))
    pw=20 if lab=='x' else 22
    a.add_patch(Rectangle((-pw/2,pcb_top),pw,pcb_bot-pcb_top,color='g',alpha=.7,label='PCB'))
    a.add_patch(Rectangle((-pw/2+0.5,parts_top),pw-1,pcb_top-parts_top,color='g',alpha=.25,label='parts'))
    a.add_patch(Circle((0,-0.87),9.9,fill=False,ec='r',ls='--',label='finger US10') if lab=='x' else Rectangle((-14.8,-10.77),29.6,0.01,color='r'))
    a.set_aspect('equal'); a.set_ylim(-21,-4 if lab=='y' else 13); a.grid(alpha=.3); a.legend(loc='upper right',fontsize=8)
    a.set_title('Section through centre, along '+('across finger (y=0)' if lab=='x' else 'along finger (x=0)')+'  black=band blue=frame')
plt.tight_layout(); plt.savefig(OUT+'fit_check.png',dpi=95)

# frame side walls around the cavity (min over the cavity height)
from shapely.geometry import Polygon as _P, box as _sb
from shapely.ops import unary_union as _uu
_cav=_uu([_sb(-CAV[0]/2,-CAV[1]/2,CAV[0]/2,CAV[1]/2),_sb(-11.3,8.2,11.3,9.2),_sb(-12.4,9.0,12.4,CAV[1]/2)]); _w=[]
for _z in np.arange(SEAT-0.2,SEAT-CAV[2],-0.2):
    _s=frame_new.section(plane_origin=(0,0,_z),plane_normal=(0,0,1))
    _w.append(max([_P(e[:,:2]) for e in _s.discrete],key=lambda p:p.area).exterior.distance(_cav))
print('frame min side wall %.2f mm'%min(_w))

# --- size test: plain band with the SAME bore (print flat, ~10 min) to try on before the real ring
st=trimesh.boolean.difference([trimesh.creation.cylinder(radius=BORE_D/2+1.6,height=4.0,sections=256),
                               trimesh.creation.cylinder(radius=BORE_D/2,height=5.0,sections=256)],engine=ENG)
st.apply_translation(-st.bounds[0]*[0,0,1]); st.export(OUT+'ring_size_test_US10.stl')
print('size test ring: bore %.2f mm (US 10), watertight %s'%(BORE_D,st.is_watertight))
