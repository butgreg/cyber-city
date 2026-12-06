import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Polygon, FancyBboxPatch
fig,ax=plt.subplots(figsize=(17,10)); ax.set_xlim(0,176); ax.set_ylim(0,100); ax.axis('off')
def tank(x,y,w,h,tag,sub,ty=None,sx=0.5):
    ax.add_patch(Rectangle((x,y),w,h,fc='#eaf3fb',ec='k',lw=1.5))
    ax.text(x+w/2,(y+h+1.5 if ty is None else ty),tag,ha='center',weight='bold',fontsize=10); ax.text(x+w*sx,y+h/2,sub,ha='center',va='center',fontsize=7.5)
def line(pts,c='k',ls='-',lw=1.6,arrow=True):
    xs,ys=zip(*pts); ax.plot(xs,ys,c=c,ls=ls,lw=lw)
    if arrow:
        (x0,y0),(x1,y1)=pts[-2],pts[-1]; ax.annotate('',xy=(x1,y1),xytext=(x0+(x1-x0)*0.6,y0+(y1-y0)*0.6),arrowprops=dict(arrowstyle='->',color=c,lw=lw))
def valve(x,y,tag,kind='XV',vert=False,lab=None):
    if vert: pts1=[(x-1.3,y-1.6),(x+1.3,y-1.6),(x,y)]; pts2=[(x-1.3,y+1.6),(x+1.3,y+1.6),(x,y)]
    else: pts1=[(x-1.6,y-1.3),(x-1.6,y+1.3),(x,y)]; pts2=[(x+1.6,y-1.3),(x+1.6,y+1.3),(x,y)]
    fc='w' if kind=='XV' else '#ddd'
    ax.add_patch(Polygon(pts1,fc=fc,ec='k')); ax.add_patch(Polygon(pts2,fc=fc,ec='k'))
    if kind=='XV':
        ax.plot([x,x],[y,y+3],c='k',lw=1); ax.add_patch(Rectangle((x-1.2,y+3),2.4,1.6,fc='w',ec='k'))
    ly=y-3.4 if lab is None else lab
    ax.text(x+(2.2 if vert else 0),ly,tag,fontsize=7,ha='left' if vert else 'center',va='center')
def inst(x,y,tag,lead=None):
    ax.add_patch(Circle((x,y),2.3,fc='w',ec='k')); a,b=tag.split('-'); ax.text(x,y+0.6,a,ha='center',fontsize=6.5); ax.text(x,y-1,b,ha='center',fontsize=6.5)
    if lead: ax.plot([x,lead[0]],[y-2.3 if lead[1]<y else y+2.3,lead[1]],c='k',lw=0.7,ls=(0,(2,2)))
# reservoir
tank(5,8,26,16,'T-100 MAIN RESERVOIR','40 x 30 x 10 cm tub, lidded\ncharge 8.9 L, max 74 mm',ty=4.2,sx=0.6)
ax.add_patch(Circle((9,12),2,fc='#999',ec='k')); ax.text(12,11.4,'P-101',ha='left',fontsize=7.5,weight='bold')
inst(20,30,'LSL-100',(20,24)); inst(26,30,'LSLL-100',(26,24))
ax.text(23,33.6,'38 mm alarm / 32 mm trip\n(LSLL hard-wired in K1 chain)',fontsize=6.5,ha='center')
# fill main
line([(9,14),(9,40),(20,40)],c='navy',arrow=False)
valve(22,40,'HV-101 fixed throttle','HV',lab=43.4); inst(32,46,'FT-101',(32,40))
line([(23.6,40),(46,40)],c='navy',arrow=False)
ax.add_patch(Rectangle((52,38.5),6,3,fc='none',ec='crimson',ls='--')); ax.text(55,35.2,'pipe bridge\n>= 11 cm over rail',fontsize=6.5,ha='center',color='crimson')
ax.text(62,37,'FILL MAIN 3/8 in OD, tee at pump stand, then one unbroken run to each valve house',fontsize=7,color='navy')
line([(46,40),(46,70),(60,70)],c='navy',arrow=False); line([(46,40),(110,40),(110,70),(124,70)],c='navy',arrow=False)
for (x0,tagT,n,sec) in [(60,'T-200 TOWER A','2','SECTOR A (west half)'),(124,'T-300 TOWER B','3','SECTOR B (east half)')]:
    ax.add_patch(FancyBboxPatch((x0-2,55.5),17,24,boxstyle='round,pad=0.5',fc='none',ec='gray',ls=':'))
    ax.text(x0+6.5,81.2,'VALVE HOUSE %s0x\n(vented cover, drip tray)'%n,fontsize=6.5,color='gray',ha='center')
    inst(x0+20,57,'LS-%s04'%n,(x0+15,57)); ax.text(x0+17.5,53.2,'drip-tray float, K1 chain',fontsize=6,ha='left')
    ax.text(x0+26,67,sec.replace(' (','\n('),fontsize=7,ha='left',color='k',style='italic')
    valve(x0+3,70,'XV-%s01 fill (NC)'%n,lab=76.3)
    line([(x0+4.6,70),(x0+18,70),(x0+18,88)],c='navy',arrow=True)
    tank(x0+18,78,14,16,tagT,'screw-lid jar\n95 ID x 140\n0.89 L max\nroof retained',sx=0.42)
    inst(x0+38,93,'LSHH-%s01'%n,(x0+32,93)); inst(x0+44,89,'LSH-%s01'%n,(x0+32,89)); inst(x0+38,84,'LSL-%s02'%n,(x0+32,84)); inst(x0+44,80,'LSL-%s01'%n,(x0+32,80))
    line([(x0+25,78),(x0+25,62),(x0+12.6,62)],c='teal',arrow=False)
    valve(x0+11,62,'XV-%s02\nsupply NC'%n,lab=58.4); valve(x0+3,62,'HV-%s03\ndemand'%n,'HV',lab=58.4)
    line([(x0+9.4,62),(x0+4.6,62)],c='teal',arrow=False)
    line([(x0+1.4,62),(x0,62),(x0,46)],c='teal',arrow=False)
    ax.plot([x0+30.5,x0+30.5],[90,78],c='purple',lw=1.4,ls='--')
    line([(x0+30.5,78),(x0+30.5,75),(x0+48,75),(x0+48,52)],c='purple',ls='--',arrow=False)
line([(124,46),(40,46),(40,20),(31,20)],c='teal')
line([(172,52),(43,52),(43,14),(31,14)],c='purple',ls='--')
ax.text(62,43.6,'DEMAND RETURNS 3/8 in OD in sealed sleeve under board, falling >= 3 % to back rail, air gap into T-100',fontsize=7,color='teal')
ax.text(62,49.6,'OVERFLOWS: 3/8 in bulkhead standpipe (top 125 mm), own 1/2 in OD tube, free fall to T-100',fontsize=7,color='purple')
ax.text(85,1,'Cyber City water system v0.5: piping and instrument diagram (simplified, not to scale)',ha='center',fontsize=11,weight='bold')
L=[('Fill main (pumped)','navy','-'),('Demand return (gravity)','teal','-'),('Overflow (gravity)','purple','--')]
for i,(t,c,ls) in enumerate(L): ax.plot([118,124],[30-3.5*i,30-3.5*i],c=c,ls=ls,lw=1.6); ax.text(125,30-3.5*i,t,va='center',fontsize=7.5)
ax.text(118,8,'XV = 12 V solenoid valve, NC zero-pressure\nHV = manual valve   FT = flow\nLevel by floats only: LSHH 115 trip, LSH 100 fill stop,\nLSL-x02 45 fill start, LSL-x01 15 service lights (mm)\nLSHH-x01 hard-wired: opens XV-x01 coil via K-x01\nLSLL-100, LS-x04 and LS-105 (sleeve exit) in the K1 chain:\na leak or low-low stops P-101 with no software',fontsize=7)
plt.savefig('./water-v0.5-pid.png',dpi=120,bbox_inches='tight')
