import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, numpy as np
from matplotlib.patches import Rectangle, Circle, FancyBboxPatch
fig,(ax,ae)=plt.subplots(2,1,figsize=(14,17),gridspec_kw=dict(height_ratios=[1.25,1]))
def dim(a,p0,p1,txt,off=(0,0),fs=7.5,rot=0):
    a.annotate('',xy=p1,xytext=p0,arrowprops=dict(arrowstyle='<->',lw=0.8))
    a.text((p0[0]+p1[0])/2+off[0],(p0[1]+p1[1])/2+off[1],txt,fontsize=fs,ha='center',va='center',rotation=rot,bbox=dict(fc='w',ec='none',pad=0.5))
ax.set_aspect('equal'); ax.axis('off')
# board: x right, y = distance from BACK (hinge) edge toward FRONT
ax.add_patch(Rectangle((0,0),153,104,fc='#e3f0d8',ec='k',lw=1.5))
ax.text(76.5,-3,'BACK EDGE (hinge line)',ha='center',fontsize=8,weight='bold'); ax.text(76.5,107.5,'FRONT EDGE (lifts ~76 cm)',ha='center',fontsize=8,weight='bold')
# track stadium centerline
t=np.linspace(np.pi/2,3*np.pi/2,60)
L=np.concatenate([np.c_[49+41*np.cos(t),46+41*np.sin(t)],np.c_[101-41*np.cos(t),46-41*np.sin(t)]]); L=np.vstack([L,L[:1]])
for off,lw in [(0,6),(0,1)]: ax.plot(L[:,0],L[:,1],c='#8a6d3b' if lw==6 else 'k',lw=lw,alpha=0.5 if lw==6 else 1)
ax.text(76.5,100.5,'railroad loop, centerline 134 x 82 (1:67)',ha='center',fontsize=7.5)
# buildings approx zone
ax.text(76.5,50,'town buildings (infield)\nwest half -> Tower A, east half -> Tower B',ha='center',fontsize=8,color='gray')
ax.plot([76.5,76.5],[58,80],c='gray',ls=':',lw=1)
# towers + valve houses
for (cx,cy,tag,vh) in [(28.5,46,'T-200\nTower A',(26,32)),(126.5,46,'T-300\nTower B',(110,46))]:
    ax.add_patch(Circle((cx,cy),6.25,fc='#cfe6f7',ec='k',lw=1.2)); ax.text(cx,cy,tag,ha='center',va='center',fontsize=7.5,weight='bold')
    ax.add_patch(Rectangle((vh[0]-5,vh[1]-4),10,8,fc='w',ec='k')); ax.text(vh[0],vh[1],'VH+TF',ha='center',va='center',fontsize=6.5)
    ax.add_patch(Rectangle((cx-7.5,68),15,10,fc='none',ec='#c00',ls='--',lw=1.2))
    ax.text(cx,73,'junction box\nunder board',ha='center',va='center',fontsize=6.5,color='#c00')
    dim(ax,(cx+9,cy),(cx+9,68),'22',rot=90,fs=6.5,off=(1.8,0))
    ax.plot([vh[0],cx],[vh[1]-1,cy-1],c='navy',lw=1.2,zorder=1.5); ax.plot([vh[0],cx],[vh[1]+1,cy+1],c='teal',lw=1.2,zorder=1.5)
dim(ax,(0,46),(22.25,46),'22',fs=7); dim(ax,(132.75,46),(153,46),'20',fs=7)
dim(ax,(16,0),(16,39.75),'40 to tower edge',rot=90,fs=7,off=(-2.5,0))
# fill mains (two parallel tubes from pump stand, over bridge)
fm=[(-14,-6),(10,2),(23,14),(45,11)]
for d in (0,1.2):
    P=np.array(fm)+[0,d]; ax.plot(P[:,0],P[:,1],c='navy',lw=1.6)
ax.plot([45,26],[11,28],c='navy',lw=1.6); ax.plot([45,108,108],[11,11,42],c='navy',lw=1.6)
ax.add_patch(Rectangle((19,9),8,10,fc='none',ec='crimson',lw=1.5,ls='--'))
ax.text(-3,24,'pipe bridge over track\n>= 11 cm above railhead',fontsize=7,color='crimson',ha='right')
ax.text(76,15.5,'2 x fill main 3/8 in OD on surface, ~6 cm inside the back straight, behind the back-row buildings',fontsize=6.5,color='navy',ha='center',va='top')
# under-board return/overflow sleeve
S=[(110,46),(110,18),(70,6),(6,3),(6,0)]; P=np.array(S); ax.plot(P[:,0],P[:,1],c='teal',lw=3,ls='--',alpha=0.8)
ax.plot([26,10,6],[32,9,3],c='teal',lw=3,ls='--',alpha=0.8)
ax.text(85,4.5,'25 mm sleeve UNDER board (returns + overflows), falls >= 3 %',fontsize=7,color='teal')
ax.add_patch(Rectangle((3,-1.5),6,3,fc='teal',ec='k')); ax.text(10,-6.5,'30 mm hole in back rail\n(near hinge, back-left)',fontsize=7,color='teal')
# off-board reservoir
ax.add_patch(Rectangle((-44,-34),40,30,fc='#cfe6f7',ec='k',lw=1.2)); ax.text(-24,-19,'T-100 reservoir\n40 x 30 x 10 tub\non table, lidded',ha='center',va='center',fontsize=7.5,weight='bold')
ax.add_patch(Rectangle((-20,-12),10,7,fc='#ddd',ec='k')); ax.text(-15,-8.5,'pump\nstand',fontsize=6,ha='center',va='center')
ax.add_patch(Rectangle((2,-34),20,15,fc='#f3e1e1',ec='#c00')); ax.text(12,-26.5,'pump station box\non shelf BESIDE\nthe tub, not over it',ha='center',va='center',fontsize=6.5)
ax.text(76.5,112.5,'Dashed red: tower junction boxes under the plywood, >= 20 cm from tower, valve-house and sleeve holes, front side. VH+TF: vented valve cover over a drip tray with a float in the K1 chain.',ha='center',fontsize=6.5,color='#c00')
dim(ax,(0,-40),(153,-40),'board 153 (scan)'); dim(ax,(160,0),(160,104),'104',rot=90,off=(3,0))
ax.set_xlim(-50,170); ax.set_ylim(116,-46)
ax.set_title('Plan (cm), board-local: x from left edge, y from back edge.  Scan conversion: x = X + 15, y = Z + 25 (scan +Z is the front)',fontsize=10,weight='bold')
# ---------- side elevation (cm), schematic along the water path
ae.set_aspect('equal'); ae.axis('off')
ae.add_patch(Rectangle((-60,-2),230,2,fc='#999',ec='k')); ae.text(-58,-5,'table top = 0',fontsize=7.5)
ae.add_patch(Rectangle((0,0),153,17.8,fc='#f3e6cf',ec='k')); ae.text(76,9,'platform frame (2x4s on edge, ~17.8) = control cavity, keep dry',ha='center',fontsize=7.5)
ae.add_patch(Rectangle((0,17.8),153,1.9,fc='#c9e3b5',ec='k')); ae.text(153.5,18.7,' board top 19.7',fontsize=7,va='center')
# reservoir
ae.add_patch(Rectangle((-48,0),40,10,fc='none',ec='k',lw=1.2)); ae.add_patch(Rectangle((-48,0),40,7.4,fc='#cfe6f7',ec='none'))
ae.text(-28,4,'T-100, max water 7.4\n(LSLL trip 3.2)',ha='center',fontsize=7)
ae.add_patch(Rectangle((-44,0.3),3,3,fc='#888',ec='k')); ae.text(-40,1,'P-101',fontsize=7)
# rail
for xr in (12,141): ae.add_patch(Rectangle((xr-2,19.7),4,0.9,fc='#8a6d3b',ec='k'))
ae.text(12,22,'rail ~20.6',fontsize=6.5,ha='center')
# bridge
ae.add_patch(Rectangle((8,31.6),8,1,fc='none',ec='crimson',ls='--')); ae.text(4,35.5,'pipe bridge, underside >= 31.6\n(11 over railhead)',fontsize=6.5,color='crimson',ha='center')
# towers
for xt,tag in [(30,'Tower A'),(128,'Tower B')]:
    ae.add_patch(Rectangle((xt-6,19.7),1.4,8,fc='#ddd',ec='k')); ae.add_patch(Rectangle((xt+4.6,19.7),1.4,8,fc='#ddd',ec='k'))
    ae.add_patch(Rectangle((xt-5.5,28.2),11,15,fc='#eaf3fb',ec='k')); ae.add_patch(Rectangle((xt-4.75,28.4),9.5,10,fc='#cfe6f7',ec='none'))
    ae.fill([xt-6.25,xt+6.25,xt+0.8,xt-0.8],[43.2,43.2,47,47],fc='#bbb',ec='k'); ae.add_patch(Rectangle((xt-0.8,47),1.6,0.8,fc='#999',ec='k'))
    ae.text(xt,36,tag,ha='center',fontsize=7.5,weight='bold')
    ae.add_patch(Rectangle((xt-17,19.7),10,7,fc='w',ec='k')); ae.text(xt-12,23,'VH',ha='center',fontsize=6.5)
    ae.add_patch(Rectangle((xt+8,11.8),14,6,fc='none',ec='#c00',ls='--')); ae.text(xt+15,14.8,'junction box',ha='center',fontsize=6,color='#c00')
ae.text(136.5,47.8,'top ~47.8',fontsize=7); ae.text(136.5,28.2,'jar floor 28.4',fontsize=7); ae.text(136.5,38.4,'fill stop 38.4',fontsize=7)
# fill main
ae.plot([-42,-42,4,12,22,22,30,30],[3,28,30,32.6,32.6,45,45,41.6],c='navy',lw=1.6)
ae.plot([24,24],[32.6,26.7],c='navy',lw=0)
ae.text(-40,26,'fill main riser',fontsize=6.5,color='navy')
# sleeve
ae.plot([128,128,30,6,1],[28.2,17.2,15,12,11],c='teal',lw=3,ls='--',alpha=0.8); ae.plot([30,30],[28.2,15],c='teal',lw=3,ls='--',alpha=0.8)
ae.plot([1,-9,-9],[11,11,9],c='teal',lw=3,ls='--',alpha=0.8)
ae.text(70,12.3,'sleeve under plywood: 17.2 at Tower B -> 11 at back rail (6 cm over ~125 cm = 4.8 %)',fontsize=6.8,color='teal',ha='center')
ae.text(-36,13.2,'return inlet 9, air gap above 7.4 max',fontsize=6.5,color='teal')
dim(ae,(-56,0),(-56,19.7),'19.7',rot=90,off=(-2.5,0),fs=7); dim(ae,(165,19.7),(165,47.8),'28.1 tower',rot=90,off=(2.5,0),fs=7)
ae.set_xlim(-62,175); ae.set_ylim(-8,58)
ae.set_title('Elevation (cm), unfolded along the water path; heights are to scale, horizontal is schematic',fontsize=10,weight='bold')
fig.suptitle('Cyber City water system v0.5: placement plan and elevation',fontsize=13,weight='bold',y=0.995)
plt.tight_layout(); plt.savefig('./water-v0.5-placement-elevation.png',dpi=110,bbox_inches='tight')
