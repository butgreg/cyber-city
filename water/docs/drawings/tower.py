import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon, Circle
fig,(ax,ap,av)=plt.subplots(1,3,figsize=(17,10),gridspec_kw=dict(width_ratios=[1.35,0.8,0.9]))
for a in (ax,ap,av): a.set_aspect('equal'); a.axis('off')
def dim(a,p0,p1,txt,off=(0,0),fs=7.5,rot=0):
    a.annotate('',xy=p1,xytext=p0,arrowprops=dict(arrowstyle='<->',lw=0.8))
    a.text((p0[0]+p1[0])/2+off[0],(p0[1]+p1[1])/2+off[1],txt,fontsize=fs,ha='center',va='center',rotation=rot,bbox=dict(fc='w',ec='none',pad=0.5))
# ---------- elevation section (mm), x=0 centerline, y=0 board top
# Vessel: wide-mouth screw-lid clear plastic jar, ID 95 x 140 inside (GUESS: measure the purchased jar and rescale).
LEG=80; PL=5; JH=140; R_IN=47.5; R_JO=50; R_SH=55; LID=8; CONE=38; RB=62.5
ax.add_patch(Rectangle((-100,-19),200,19,fc='#c9e3b5',ec='k',lw=0.8)); ax.text(-98,-12,'3/4 in plywood board (grass finish)',fontsize=7)
for xl in (-R_SH,R_SH-12): ax.add_patch(Rectangle((xl,0),12,LEG,fc='#ddd',ec='k'))
ax.text(0,LEG*0.3,'4 printed legs 12 x 12\nX-braced, screwed to board\n+ hold-down strap',ha='center',fontsize=6.8)
y0=LEG; ax.add_patch(Rectangle((-R_SH,y0),2*R_SH,PL,fc='#bbb',ec='k')); ax.text(R_SH+4,y0+2.5,'floor plate 5 mm',fontsize=7,va='center')
y1=y0+PL+2   # jar inner floor (2 mm jar bottom)
ax.add_patch(Rectangle((-R_SH,y0+PL),R_SH-R_JO,JH+2,fc='#ddd',ec='k')); ax.add_patch(Rectangle((R_JO,y0+PL),R_SH-R_JO,JH+2,fc='#ddd',ec='k'))
ax.add_patch(Rectangle((-R_JO,y0+PL),2*R_JO,JH+2,fc='none',ec='steelblue',lw=1.5))
lvl=100; ax.add_patch(Rectangle((-R_IN,y1),2*R_IN,lvl,fc='#cfe6f7',ec='none'))
yl=y1+JH; ax.add_patch(Rectangle((-R_JO-2,yl),2*R_JO+4,LID,fc='#4a90d9',ec='k')); ax.text(-R_JO-6,yl+LID/2,'screw lid',fontsize=6.8,ha='right',va='center')
ax.text(R_SH+30,y1+JH+14,'ASA shell ID 102, OD 110, sight slot',fontsize=6.6)
ax.text(-R_IN+3,y1+62,'clear jar\n95 ID x 140',fontsize=6.8)
sp=[('overflow standpipe top',125),('LSHH-x01 hard trip',115),('LSH-x01 fill stop',100),('LSL-x02 fill start',45),('LSL-x01 service lights',15)]
for t,h in sp:
    ax.plot([R_SH,R_SH+28],[y1+h,y1+h],c='crimson',lw=0.4); ax.plot([R_IN-12,R_IN],[y1+h,y1+h],c='crimson',lw=0.6,ls=':')
    ax.text(R_SH+30,y1+h,'%s  %d'%(t,h),fontsize=6.6,va='center',color='crimson')
ax.text(R_SH+30,y1+JH-2,'mm above jar inner floor',fontsize=6.6,color='crimson',style='italic')
# bottom fittings
ax.plot([30,30],[y0-26,y1+125],c='purple',lw=2.2); ax.text(33,y0-24,'overflow 3/8 in bulkhead (8-10 mm bore) + standpipe',fontsize=6.3,color='purple')
ax.plot([-25,-25],[y0-26,y1+2],c='teal',lw=2.2); ax.text(-28,y0-24,'outlet 1/4 in bulkhead',fontsize=6.3,ha='right',color='teal')
# floats from lid on stems
for x,h in [(-30,15),(-10,45),(10,100),(-2,115)]:
    pass
for x,h in [(-34,15),(-12,45),(12,100),(-23,115)]:
    ax.plot([x,x],[yl+LID,y1+h-6],c='k',lw=0.9); ax.add_patch(Rectangle((x-5,y1+h-5),10,10,fc='orange',ec='k',lw=0.6))
ax.plot([5,5],[yl+LID+14,y1+132],c='navy',lw=1.8); ax.text(4,yl+LID+18,'inlet through lid,\nends at 132 (air gap)',fontsize=6.3,ha='right',color='navy')
ax.text(-10,y1+128,'4 floats screw through the lid',fontsize=6.3,ha='center')
# roof (lifts off to reach the lid)
y2=yl+LID
ax.add_patch(Polygon([(-RB,y2),(RB,y2),(8,y2+CONE),(-8,y2+CONE)],fc='#bbb',ec='k',alpha=0.85))
ax.add_patch(Rectangle((-8,y2+CONE),16,8,fc='#999',ec='k')); ax.text(12,y2+CONE+4,'screened vent cap',fontsize=6.8,va='center')
ax.text(22,y2+12,'lift-off roof (covers lid and float wires)',fontsize=6.3)
# float cable: lid notch -> down inside shell -> 6 mm channel in rear leg -> sealed hole in plywood
ax.plot([30,R_SH-2,R_SH-2,R_SH-6,R_SH-6],[yl+LID+3,yl+LID+3,y0+PL,y0,-19],c='darkorange',lw=1.8,ls='--')
ax.text(R_SH+30,-8,'float cable (8-core) in 6 mm leg channel, rear leg,\nsealed grommet through plywood to junction box',fontsize=6.2,color='darkorange',ha='left')
ax.text(R_SH+30,yl+LID+24,'cable notch in lid/roof seat',fontsize=6.2,color='darkorange')
top=y2+CONE+8
dim(ax,(-85,0),(-85,LEG),'80',off=(-6,0),rot=90); dim(ax,(-85,y0+PL),(-85,yl+LID),'jar ~150 with lid',off=(-6,0),rot=90); dim(ax,(-85,y2),(-85,y2+CONE),'38',off=(-6,0),rot=90)
dim(ax,(-97,0),(-97,top),'overall about %d mm above board'%round(top),off=(-6,0),rot=90)
dim(ax,(-RB,top+12),(RB,top+12),'roof 125'); dim(ax,(-R_SH,-34),(R_SH,-34),'shell OD 110')
ax.set_xlim(-115,190); ax.set_ylim(-46,top+25)
ax.set_title('T-200 / T-300 tower around a screw-lid jar, section (mm)',fontsize=11,weight='bold')
# ---------- plan of the lid and floor plate
ap.add_patch(Circle((0,0),62.5,fc='none',ec='k',ls='--')); ap.add_patch(Circle((0,0),55,fc='#ddd',ec='k')); ap.add_patch(Circle((0,0),52,fc='#4a90d9',ec='k',alpha=0.35))
for (x,y,t) in [(-26,0,'LSL\nx01'),(0,26,'LSL\nx02'),(26,0,'LSH\nx01'),(0,-26,'LSHH\nx01')]:
    ap.add_patch(Circle((x,y),12,fc='orange',ec='k',alpha=0.8)); ap.text(x,y,t,fontsize=5.8,ha='center',va='center')
ap.add_patch(Circle((0,0),4,fc='navy')); ap.add_patch(Circle((20,22),3,fc='w',ec='k')); ap.text(25,28,'vent',fontsize=6)
ap.text(0,-74,'Lid: 4 float holes (~10 mm),\ninlet (center), screened vent',fontsize=6.5,ha='center')
for x,y in [(-49,-49),(49,-49),(-49,49),(49,49)]: ap.add_patch(Rectangle((x-6,y-6),12,12,fc='#999',ec='k'))
ap.add_patch(Rectangle((46,-52),3,6,fc='darkorange',ec='none')); ap.text(57,-49,'cable\nchannel\n(rear leg)',fontsize=5.8,color='darkorange',va='center')
ap.add_patch(Circle((-25,-97),5,fc='teal',ec='k')); ap.add_patch(Circle((30,-97),5,fc='purple',ec='k'))
ap.text(0,-112,'Jar bottom / floor plate: outlet (teal) and overflow (purple)\nbulkheads ~55 mm apart, 16 mm holes',fontsize=6.5,ha='center')
dim(ap,(-62.5,72),(62.5,72),'roof 125 = footprint',fs=7)
ap.set_xlim(-80,80); ap.set_ylim(-125,88); ap.set_title('Tower plan: lid (top) and bottom fittings (mm)',fontsize=11,weight='bold')
# ---------- valve house
W,D,H=100,80,70
av.add_patch(Rectangle((0,0),W,D,fc='#f4f4f4',ec='k',lw=1.4)); av.add_patch(Rectangle((4,4),W-8,D-8,fc='none',ec='gray',ls=':'))
av.add_patch(Rectangle((10,48),38,22,fc='w',ec='k')); av.text(29,59,'XV-x01\nfill',fontsize=7,ha='center',va='center')
av.add_patch(Rectangle((54,48),38,22,fc='w',ec='k')); av.text(73,59,'XV-x02\nsupply',fontsize=7,ha='center',va='center')
av.add_patch(Rectangle((54,14),30,18,fc='#ddd',ec='k')); av.text(69,23,'HV-x03\ndemand',fontsize=7,ha='center',va='center')
av.add_patch(Circle((20,20),6,fc='w',ec='k')); av.text(20,30,'cable gland',fontsize=6,ha='center')
av.add_patch(Circle((90,10),3,fc='k')); av.text(90,-3,'drain',fontsize=6,ha='center')
dim(av,(0,-14),(W,-14),'100 outside'); dim(av,(-10,0),(-10,D),'80',off=(-5,0),rot=90)
av.text(W/2,D+22,'Open-bottom vented ASA cover over a drip tray;\nvalve on 5 mm standoffs, tray float in K1 chain.\nPush-fit 1/4 in at valves, 3/8 in lines in/out.\nSits on the board beside its tower;\nfloor drains into the return sleeve.',fontsize=7,ha='center')
av.set_xlim(-30,130); av.set_ylim(-30,140); av.set_title('Valve house VH-x0x, plan (mm)',fontsize=11,weight='bold')
fig.suptitle('Cyber City water system v0.5: tower around a wide-mouth screw-lid jar, and valve house (mm)',fontsize=12,weight='bold',y=0.84)
plt.savefig('./water-v0.5-tower-jar.png',dpi=120,bbox_inches='tight')
