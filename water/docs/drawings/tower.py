import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon, Circle
fig,(ax,ap,av)=plt.subplots(1,3,figsize=(17,10),gridspec_kw=dict(width_ratios=[1.35,0.8,0.9]))
for a in (ax,ap,av): a.set_aspect('equal'); a.axis('off')
def dim(a,p0,p1,txt,off=(0,0),fs=7.5,rot=0):
    a.annotate('',xy=p1,xytext=p0,arrowprops=dict(arrowstyle='<->',lw=0.8))
    a.text((p0[0]+p1[0])/2+off[0],(p0[1]+p1[1])/2+off[1],txt,fontsize=fs,ha='center',va='center',rotation=rot,bbox=dict(fc='w',ec='none',pad=0.5))
# ---------- elevation section (mm), x=0 centerline, y=0 board top
B=0; LEG=80; PL=6; LIN=170; R_IN=65; R_SH=73; CONE=45; RB=80
ax.add_patch(Rectangle((-120,-19),240,19,fc='#c9e3b5',ec='k',lw=0.8)); ax.text(-118,-12,'3/4 in plywood board (grass finish)',fontsize=7)
for xl in (-62,48): ax.add_patch(Rectangle((xl,0),14,LEG,fc='#ddd',ec='k'))
ax.add_patch(Rectangle((-70,LEG-2),140,2,fc='#ddd',ec='k',lw=0.6)); ax.text(0,LEG/2,'4 printed legs 14 x 14,\nX-braced, screwed to board\n+ hold-down strap',ha='center',fontsize=7)
y0=LEG; ax.add_patch(Rectangle((-R_SH,y0),2*R_SH,PL,fc='#bbb',ec='k')); ax.text(R_SH+4,y0+3,'floor plate 6 mm',fontsize=7,va='center')
y1=y0+PL
ax.add_patch(Rectangle((-R_SH,y1),R_SH-R_IN,LIN,fc='#ddd',ec='k')); ax.add_patch(Rectangle((R_IN,y1),R_SH-R_IN,LIN,fc='#ddd',ec='k'))
ax.add_patch(Rectangle((-R_IN,y1),2*R_IN,LIN,fc='none',ec='steelblue',lw=1.5))
lvl=103; ax.add_patch(Rectangle((-R_IN+1,y1),2*R_IN-2,lvl,fc='#cfe6f7',ec='none'))
ax.text(-R_IN+4,y1+lvl/2+25,'clear liner\n130 ID x 170\n(acrylic tube or\nfood container)',fontsize=6.8)
ax.text(R_SH+30,y1+162,'PETG shell OD 146, 4 wall, sight window',fontsize=6.8)
# setpoints
sp=[('overflow lip',130),('LSHH (hard trip)',119),('HA alarm',110),('fill stop',103),('fill start',60),('LA / fire reserve',41),('LSL light',17),('LLA',12)]
for t,h in sp:
    ax.plot([R_IN-20,R_IN],[y1+h,y1+h],c='crimson',lw=0.6,ls=':'); ax.text(R_SH+30,y1+h+{'LSL light':3,'LLA':-3}.get(t,0),'%s  %d'%(t,h),fontsize=6.6,va='center',color='crimson')
    ax.plot([R_SH,R_SH+28],[y1+h,y1+h],c='crimson',lw=0.4)
ax.text(R_SH+30,y1+142,'levels in mm above liner floor',fontsize=6.6,color='crimson',style='italic')
# standpipe & bulkheads
ax.plot([40,40],[y0-14,y1+130],c='purple',lw=2.2); ax.text(38,y1+138,'overflow standpipe 1/2 in',fontsize=6.3,ha='right',color='purple')
ax.plot([-20,-20],[y0-14,y1+3],c='teal',lw=2.2); ax.text(-17,y0-12,'outlet',fontsize=6.3,ha='left',color='teal')
# cone roof
y2=y1+LIN
ax.add_patch(Polygon([(-RB,y2),(RB,y2),(10,y2+CONE),(-10,y2+CONE)],fc='#bbb',ec='k'))
ax.add_patch(Rectangle((-10,y2+CONE),20,10,fc='#999',ec='k')); ax.text(14,y2+CONE+5,'screened vent cap 20, ~5 mm mesh',fontsize=6.8,va='center')
ax.plot([-48,-48],[y2+12,y1+125],c='navy',lw=1.8); ax.text(-50,y2+16,'roof inlet, air gap\nabove overflow',fontsize=6.3,ha='right',color='navy')
ax.plot([20,20],[y2+15,y1+136],c='k',lw=0.8,ls='--'); ax.text(30,y2+28,'A02YYUW sensor / floats\nhung from roof',fontsize=6.3)
ax.text(0,y2+20,'lift-off\nhatch',fontsize=6.3,ha='center')
# overall dims
dim(ax,(-105,0),(-105,LEG),'80',off=(-6,0),rot=90); dim(ax,(-105,y1),(-105,y2),'170',off=(-6,0),rot=90); dim(ax,(-105,y2),(-105,y2+CONE),'45',off=(-6,0),rot=90)
dim(ax,(-118,0),(-118,y2+CONE+10),'overall about 311 mm above board',off=(-6,0),rot=90)
dim(ax,(-RB,y2+CONE+24),(RB,y2+CONE+24),'roof 160')
dim(ax,(-R_SH,-28),(R_SH,-28),'shell OD 146')
ax.set_xlim(-135,190); ax.set_ylim(-40,y2+CONE+35)
ax.set_title('T-200 / T-300 tower, section (mm)',fontsize=11,weight='bold')
# ---------- plan view
ap.add_patch(Circle((0,0),80,fc='none',ec='k',ls='--')); ap.add_patch(Circle((0,0),73,fc='#ddd',ec='k')); ap.add_patch(Circle((0,0),65,fc='#eaf3fb',ec='steelblue',lw=1.5))
for x,y in [(-55,-55),(55,-55),(-55,55),(55,55)]: ap.add_patch(Rectangle((x-7,y-7),14,14,fc='#999',ec='k'))
ap.add_patch(Circle((-20,0),8,fc='teal',ec='k')); ap.text(-20,-24,'outlet\n16 hole',fontsize=6.5,ha='center')
ap.add_patch(Circle((40,0),8,fc='purple',ec='k')); ap.text(40,-24,'overflow\n16 hole',fontsize=6.5,ha='center')
ap.text(0,48,'sight window\n(faces aisle)',fontsize=6.5,ha='center'); ap.plot([-25,25],[66,66],c='steelblue',lw=4)
dim(ap,(-62,-80),(62,-80),'legs 124 c/c (110 x 110 footprint inside legs)',fs=6.5)
dim(ap,(-80,95),(80,95),'roof 160 = footprint',fs=7)
ap.set_xlim(-100,100); ap.set_ylim(-110,120); ap.set_title('Tower plan (floor plate, mm)',fontsize=11,weight='bold')
ap.text(0,-102,'Only 2 penetrations, both in the floor plate.\nOutlet + overflow drop straight into the board.',fontsize=7,ha='center')
# ---------- valve house
W,D,H=100,80,70
av.add_patch(Rectangle((0,0),W,D,fc='#f4f4f4',ec='k',lw=1.4)); av.add_patch(Rectangle((4,4),W-8,D-8,fc='none',ec='gray',ls=':'))
av.add_patch(Rectangle((10,48),38,22,fc='w',ec='k')); av.text(29,59,'XV-x01\nfill',fontsize=7,ha='center',va='center')
av.add_patch(Rectangle((54,48),38,22,fc='w',ec='k')); av.text(73,59,'XV-x02\nsupply',fontsize=7,ha='center',va='center')
av.add_patch(Rectangle((54,14),30,18,fc='#ddd',ec='k')); av.text(69,23,'HV-x03\ndemand',fontsize=7,ha='center',va='center')
av.add_patch(Circle((20,20),6,fc='w',ec='k')); av.text(20,30,'cable gland',fontsize=6,ha='center')
av.add_patch(Circle((90,10),3,fc='k')); av.text(90,-3,'drain',fontsize=6,ha='center')
dim(av,(0,-14),(W,-14),'100 outside'); dim(av,(-10,0),(-10,D),'80',off=(-5,0),rot=90)
av.text(W/2,D+22,'Lidded drip tray, PETG/ASA (not PLA: 13 W coils).\nHeight 70 outside, lid removable.\nPush-fit 1/4 in at valves, 3/8 in lines in/out.\nSits on the board beside its tower;\nfloor drains into the return sleeve.',fontsize=7,ha='center')
av.set_xlim(-30,130); av.set_ylim(-30,140); av.set_title('Valve house VH-x0x, plan (mm)',fontsize=11,weight='bold')
fig.suptitle('Cyber City water system v0.4: printable tower and valve house dimensions (round-tank option; adjust liner to what you can buy)',fontsize=12,weight='bold',y=0.84)
plt.savefig('./water-v0.4-tower.png',dpi=120,bbox_inches='tight')
