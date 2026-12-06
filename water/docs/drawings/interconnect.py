import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch
import numpy as np
fig=plt.figure(figsize=(16,13.5),dpi=120)
ax=fig.add_axes([0.04,0.40,0.92,0.55])
# board, cm, scan frame (X right, Z back)
bx0,bx1,bz0,bz1=-16.5,136.5,-31,73
ax.add_patch(Rectangle((bx0,bz0),bx1-bx0,bz1-bz0,fc='#e8f3e1',ec='#333',lw=1.5))
ax.text((bx0+bx1)/2,bz0-3,'FRONT (lifts about 76 cm)',ha='center',fontsize=10)
ax.plot([bx0,bx1],[bz1,bz1],color='#333',lw=4); ax.text((bx0+bx1)/2,bz1+2,'HINGE / BACK RAIL',ha='center',fontsize=10)
# track stadium centerline X -7..127, Z -20..62
r=41; cx0,cx1,cz=-7+r,127-r,21
t=np.linspace(np.pi/2,3*np.pi/2,60)
xs=np.r_[cx0+r*np.cos(t), cx1+r*np.cos(t+np.pi), cx0]; zs=np.r_[cz+r*np.sin(t), cz+r*np.sin(t+np.pi), cz+r]
ax.plot(xs,zs,color='#8a6d3b',lw=3,alpha=.6); ax.text(60,cz+r+1.5,'railroad (1:67) centerline',ha='center',color='#8a6d3b',fontsize=9)
def tank(x0,z0,name,rtu):
    ax.add_patch(Rectangle((x0,z0),15,16,fc='#cfe3f7',ec='#1f5fa8',lw=1.5))
    ax.text(x0+7.5,z0+8,name,ha='center',va='center',fontsize=9)
    ax.add_patch(Rectangle((x0+16,z0+3),7,7,fc='#fff4d6',ec='#a87b00'))
    ax.text(x0+19.5,z0+6.5,'VH',ha='center',va='center',fontsize=8)
    ax.add_patch(Rectangle((x0,z0-24),15,10,fc='none',ec='#c00',ls='--',lw=1.2))
    ax.text(x0+7.5,z0-19,rtu+'\n15x10x6 cm\nunder board',ha='center',va='center',fontsize=6.5,color='#c00')
    ax.plot(x0+21.5,z0+4.5,marker='v',color='#e07000',ms=7); ax.text(x0+24,z0+1.5,'TF',fontsize=7,color='#e07000')
tank(6,13,'Tank A\ntower','RTU-200')
tank(104,13,'Tank B\ntower','RTU-300')
# pump station off board back-left
ax.add_patch(Rectangle((-16,80),20,15,fc='#f3e1e1',ec='#c00'))
ax.text(-6,87.5,'Pump station\nRTU-100 box\n20x15x7.5 cm\n(shelf beside the tub,\nnot over it)',ha='center',va='center',fontsize=8)
ax.add_patch(Rectangle((-42,76),24,20,fc='#cfe3f7',ec='#1f5fa8')); ax.text(-30,86,'Reservoir\n40x30x10 tub\n(table)',ha='center',va='center',fontsize=8)
# grommet
g=(-6,73); ax.plot(*g,'ko',ms=8); ax.annotate('grommet in back rail\n20 cm service loop, clamp <10 cm from hinge',g,(18,92),fontsize=8,arrowprops=dict(arrowstyle='->'))
# cables
ax.plot([-6,-6],[80,73],color='#c00',lw=2.5)
ax.plot([-6,-6,6],[73,-6,-6],color='#c00',lw=2.5)
ax.plot([-6,-2,-2,111.5,111.5],[73,73,-16,-16,-11],color='#7a00c0',lw=2.5)
# K1 loop pairs out to the drip-tray floats and back (hardware leak stop)
ax.plot([-4,-4,26.5,26.5],[73,40,40,17.5],color='#e07000',lw=1.3,ls='--')
ax.plot([0,0,124.5,124.5],[73,44,44,17.5],color='#e07000',lw=1.3,ls='--')
ax.text(60,45.5,'W-KA / W-KB: K1 loop pairs to the drip-tray floats (TF)',color='#e07000',fontsize=8,ha='center')
ax.plot(-12,70,marker='v',color='#e07000',ms=7); ax.text(-10.5,68,'TF-S',fontsize=7,color='#e07000')
ax.text(-14,40,'W-A',color='#c00',fontsize=10,fontweight='bold')
ax.text(55,-14.5,'W-B (inside the platform, stapled to the frame)',color='#7a00c0',fontsize=9,ha='center')
# fill main / sleeve
ax.plot([-8,8,8,13],[78,73,53,29],color='#1f5fa8',lw=1.5,ls=':'); ax.text(9,55,'fill main\npipe bridge',fontsize=7,color='#1f5fa8')
ax.plot([-12,-12],[73,79],color='#555',lw=6,alpha=.4); ax.text(-15.5,66,'25 mm\nreturn sleeve',fontsize=7,color='#555',ha='right')
# dims
def dim(a,b,txt,off,horiz=True):
    if horiz:
        ax.annotate('',(a,off),(b,off),arrowprops=dict(arrowstyle='<->',lw=.8)); ax.text((a+b)/2,off+1,txt,ha='center',fontsize=8)
    else:
        ax.annotate('',(off,a),(off,b),arrowprops=dict(arrowstyle='<->',lw=.8)); ax.text(off+1,(a+b)/2,txt,rotation=90,va='center',fontsize=8)
dim(bx0,bx1,'board about 153 cm',bz0-9)
dim(bz0,bz1,'about 104 cm',bx1+4,False)
dim(13.5,111.5,'tower centres about 98 cm apart',-24)
ax.set_xlim(-48,148); ax.set_ylim(-52,100); ax.set_aspect('equal'); ax.axis('off')
ax.set_title('Water station interconnect: plan view, top down (scan coordinates in cm; positions from Water System v0.3, ±3 cm)',fontsize=12,loc='left')
ax.text(-48,-49,'Dashed red = RTU boxes on the plywood underside, at least 20 cm sideways from every hole (tower, valve house, sleeve), on the front side, cables entering from below.\nVH = vented valve cover over a drip tray (fill + supply valve). TF = drip-tray float in the K1 chain (TF-S at the sleeve exit): a leak stops the pump in hardware.',fontsize=8,color='#444')
# cable schedule
ax2=fig.add_axes([0.04,0.02,0.92,0.34]); ax2.axis('off')
rows=[['W-A','RTU-100 -> RTU-200 (Tank A)','4-core 18 AWG (red +12V, black 0V, white HAND, green FD)','~1.6 m','F4 5A','<=3 A, drop ~0.2 V'],
['W-B','RTU-100 -> RTU-300 (Tank B)','4-core 18 AWG, same colours','~2.6 m','F5 5A','<=3 A, drop ~0.33 V'],
['W-KA/KB','K1 chain -> TF-A / TF-B, back','2-core 22 AWG, runs beside W-A / W-B','~1.6 / 2.6 m','via K1 rung','coil ~0.15 A'],
['W-P','Pump station -> P-101 pump','2-core 20 AWG silicone','~0.5 m','F2 3A','~1 A'],
['W-S','RTU-200/300 -> valve house','4-core 22 AWG (fill +/-, supply +/-), via grommeted hole','~0.6 m','Fa/Fb 2A','1.1 A per valve'],
['W-L','RTU-200/300 -> tower floats','8-core 24 AWG (4 float pairs) out the jar lid, down a leg channel','~1.0 m','Fc 1A','<50 mA'],
['W-R','RTU-100 -> reservoir floats, flow','6-core 24 AWG: LSLL-100, LSL-100, YF-S401 3 wire','~0.6 m','F6 1A','signals'],
['W-E','RTU-100 -> E-stop, ZS-001, TF-S','6-core 22 AWG (all in series with the K1 coil)','~1.0 m','via K1 rung','coil ~0.15 A'],
['PSU','12V 10A supply -> pump station','2-core 16 AWG','~0.5 m','F1 10A','worst case ~5 A']]
tb=ax2.table(cellText=rows,colLabels=['Cable','From -> to','Conductors','Length (guess, incl. loop)','Fuse','Load'],loc='upper left',cellLoc='left',colWidths=[.05,.2,.37,.13,.08,.17])
tb.auto_set_font_size(False); tb.set_fontsize(9); tb.scale(1,1.7)
ax2.set_title('Cable schedule (lengths include the 20 cm hinge loop; measure before cutting)',fontsize=11,loc='left')
fig.savefig('./interconnect-plan.png',facecolor='white'); print('ok')
