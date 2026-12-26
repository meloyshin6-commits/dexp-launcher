"""VΛRDEN · original product renders for Android TV. Blender 4.3 / Cycles CPU.
blender -b -t 7 --python-exit-code 1 -P studio/render.py -- remote --out /tmp/intro
"""
import bpy as b, sys, os, math, argparse, random
from math import sin,cos,pi,sqrt,radians as rad
from mathutils import Vector
from pathlib import Path
from mathutils.geometry import tessellate_polygon
cli=argparse.ArgumentParser()
cli.add_argument('design')
cli.add_argument('--size',type=int,default=1024)
cli.add_argument('--samples',type=int,default=32)
cli.add_argument('--out',type=Path,required=True)
cli.add_argument('--source',type=Path)
cli.add_argument('--start',type=int,default=1)
cli.add_argument('--end',type=int,default=108)
args=cli.parse_args(sys.argv[sys.argv.index('--')+1:])
args.out.mkdir(parents=True,exist_ok=True)
b.ops.wm.read_factory_settings(use_empty=True)
S=b.context.scene; R=S.render
R.engine='CYCLES'; S.cycles.samples=args.samples
S.cycles.use_denoising=False; S.cycles.max_bounces=7; S.cycles.transmission_bounces=5
S.cycles.transparent_max_bounces=6; S.cycles.diffuse_bounces=2; S.cycles.glossy_bounces=4
S.cycles.sample_clamp_indirect=4; S.cycles.use_adaptive_sampling=True
S.cycles.adaptive_threshold=.035; S.cycles.seed=623
R.film_transparent=True; R.resolution_x=args.size;R.resolution_y=args.size;R.resolution_percentage=100
R.image_settings.file_format='PNG'; R.image_settings.color_mode='RGBA';R.image_settings.color_depth='8';R.image_settings.compression=22
S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast'
S.world=b.data.worlds.new("Twilight");S.world.use_nodes=True
worldbg=S.world.node_tree.nodes.get('Background')
worldbg.inputs[0].default_value=(.15,.22,.46,1)
worldbg.inputs[1].default_value=.45
def rgb(v):
 if isinstance(v,str):return tuple((int(v[i:i+2],16)/255.)**2.2 for i in [0,2,4])
 return v
def mat(name,color,met=.0,rough=.26,coat=.0,glass=0.,em=0.,ior=1.48):
 m=b.data.materials.new(name);m.use_nodes=True
 p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*rgb(color),1.)
 for k,x in [('Metallic',met),('Roughness',rough),('Coat Weight',coat),('Coat Roughness',.1),('Transmission Weight',glass),('IOR',ior)]:
  p.inputs[k].default_value=x
 if em:
  p.inputs['Emission Color'].default_value=(*rgb(color),1.);p.inputs['Emission Strength'].default_value=em
 m.diffuse_color=(*rgb(color),1.)
 return m
def empty(name):
 o=b.data.objects.new(name,None);S.collection.objects.link(o);return o
assembly=empty('VΛRDEN | '+args.design)
def put(o,n,m,loc,par=None):
 o.name=n;o.parent=par or assembly;o.location=loc
 if m:o.data.materials.append(m)
 return o
def mesh(name,verts,faces,m,loc=(0,0,0),par=None):
 me=b.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update()
 o=b.data.objects.new(name,me);S.collection.objects.link(o)
 return put(o,name,m,loc,par)
def edge(o,w,segments=5):
 if w:
  mod=o.modifiers.new('Milled edges','BEVEL');mod.width=w;mod.segments=segments;mod.limit_method='ANGLE';mod.angle_limit=.38;mod.harden_normals=True
 for p in o.data.polygons:p.use_smooth=True
 mod=o.modifiers.new('Surface normals','WEIGHTED_NORMAL');mod.keep_sharp=True
 return o
def extrude(n,points,z,h,m,bevel=.02,par=None):
 pts=list(points);N=len(pts)
 area=sum(x*t-u*y for (x,y),(u,t) in zip(pts,pts[1:]+pts[:1]))
 if area<0:pts.reverse()
 v=[(x,y,zz) for zz in [-h/2,h/2] for x,y in pts]
 f=[tuple(reversed(range(N))),tuple(range(N,2*N))]
 f.extend((i,(i+1)%N,(i+1)%N+N,i+N) for i in range(N))
 o=mesh(n,v,f,m,(0,0,z),par);return edge(o,bevel)
def rr(n,x,y,z,w,h,d,r,m,bv=.02,par=None):
 r=min(r,h*.499,w*.499);points=[]
 for j in range(4):
  cx=x+(w/2-r)*(1 if j in (0,3) else -1);cy=y+(h/2-r)*(1 if j<2 else -1)
  for k in range(17):
   a=pi*.5*(j+k/16);points.append((cx+r*cos(a),cy+r*sin(a)))
 return extrude(n,points,z,d,m,bv,par)
def disk(n,x,y,z,r,h,m,bv=.01,par=None):
 b.ops.mesh.primitive_cylinder_add(vertices=128,radius=r,depth=h)
 return edge(put(b.context.object,n,m,(x,y,z),par),bv)
def orb(n,x,y,z,r,m,par=None):
 b.ops.mesh.primitive_uv_sphere_add(segments=96,ring_count=64,radius=r)
 o=put(b.context.object,n,m,(x,y,z),par)
 for f in o.data.polygons:f.use_smooth=True
 return o
def annulus(n,x,y,z,r0,r1,h,mat,bevel=.018,par=None):
 N=160;v=[];f=[]
 for radius,zz in ((r0,-h/2),(r1,-h/2),(r1,h/2),(r0,h/2)):
  v.extend((radius*cos(i*2*pi/N),radius*sin(i*2*pi/N),zz) for i in range(N))
 for j in range(4):
  for i in range(N):f.append((j*N+i,j*N+(i+1)%N,((j+1)%4)*N+(i+1)%N,((j+1)%4)*N+i))
 return edge(mesh(n,v,f,mat,(x,y,z),par),bevel)
def pipe(n,coords,r,m,loop=False,par=None):
 cu=b.data.curves.new(n,'CURVE');cu.dimensions='3D';cu.resolution_u=3;cu.bevel_depth=r;cu.bevel_resolution=4;cu.use_fill_caps=True
 sp=cu.splines.new('POLY');sp.points.add(len(coords)-1)
 for p,co in zip(sp.points,coords):p.co=(*co,1)
 sp.use_cyclic_u=loop;o=b.data.objects.new(n,cu);S.collection.objects.link(o);return put(o,n,m,(0,0,0),par)
def ring(n,x,y,z,r,th,m,start=0,end=360,par=None):
 return pipe(n,[(x+r*cos(rad(start+(end-start)*i/120)),y+r*sin(rad(start+(end-start)*i/120)),z) for i in range(121)],th,m,par=par)
def stroke(n,x,y,z,coords,r,m):
 return pipe(n,[(x+a,y+q,z) for a,q in coords],r,m)
def label(n,x,y,z,text,size,m):
 cu=b.data.curves.new(n,'FONT');cu.body=text;cu.align_x='CENTER';cu.align_y='CENTER';cu.size=size;cu.extrude=.002;cu.bevel_depth=.0007
 o=b.data.objects.new(n,cu);S.collection.objects.link(o);return put(o,n,m,(x,y,z))
def light(name,co,power,col,w,h,target=(0,0,0)):
 d=b.data.lights.new(name,'AREA');d.shape='RECTANGLE';d.energy=power;d.size=w;d.size_y=h;d.color=rgb(col)
 o=b.data.objects.new(name,d);S.collection.objects.link(o);o.location=co
 o.rotation_euler=(Vector(target)-Vector(co)).to_track_quat('-Z','Y').to_euler();return o
def orient(x,y,z):
 assembly.rotation_euler=tuple(map(rad,(x,y,z)))
camera=b.data.cameras.new('Studio');cam=b.data.objects.new('Studio',camera);S.collection.objects.link(cam);S.camera=cam
cam.location=(0,0,20);camera.type='ORTHO';camera.ortho_scale=7.6
light('Key · silk',(-4.2,5.1,7.2),840,'fff5e9',5,4)
light('Ice · strip',(-5,1.1,1.2),500,'94e2ff',.75,7)
light('Right reflector',(5,2,3.8),460,'b6d6ff',1.25,8)
light('Horizon',(1,5,-3),950,'a8ceff',6,1)
light('Edge neon',(-.4,-5.4,-1.7),580,'8670ff',6,1)
light('Softbox',(1.4,-4.5,6.6),270,'c5dfff',5.5,2.1)
light('Peach rim',(4,-2,-1.7),300,'ff9c75',.6,4)
silver=mat('Palladium','c1cbd9',.91,.22,.24)
chrome=mat('Platinum bright','deeaff',.97,.115,.15)
dark=mat('Basalt','0b0f18',.43,.34,.2)
black=mat('Ceramic','101923',.18,.24,.31)
ink=mat('Black ink','030407',.02,.37)
batt=mat('Satin graphite','384052',.78,.28,.16)
enamel=mat('Bone white','f1f8ff',.18,.24,.35)
white=mat('Illuminated print','f4fdff',.14,.28,em=.65)
blue=mat('Cobalt','174deb',.44,.2,.44)
indigo=mat('Ultramarine','3833af',.51,.22,.32)
pearl=mat('Satin lavender','968afa',.35,.2,.54)
cyan=mat('Arctic light','5df4ff',.15,.17,.33,em=2.0)
red=mat('Vermilion','ff6145',.26,.19,.32,em=.48)
gold=mat('Champagne','ffb36b',.68,.22,.33)
glass=mat('Fused quartz','bbeaff',.06,.105,.42,.9)
violet=mat('Blue crystal','7491ff',.06,.13,.43,.69)
aqua=mat('Azure crystal','46e1ff',.17,.145,.42,.56)
def remote():
 # Dimensions estimated from the owner's front photograph. No casing mark.
 orient(12,-18,-18)
 camera.ortho_scale=7.88
 housing=mat('Graphite polymer','15191f',.28,.34,.19)
 pad=mat('Carbon soft touch','191f26',.15,.38,.16)
 milk=mat('Porcelain keycaps','eff5f3',.10,.29,.12)
 symbols=mat('Black ink','060910',.02,.52)
 rim=mat('Seam','4c5467',.65,.29)
 rr('Lower shell',0,0,-.076,2.035,7.13,.478,.395,housing,.178)
 rr('Seam',0,0,.117,2.042,7.127,.074,.395,rim,.026)
 rr('Upper shell',0,0,.20,2.045,7.13,.208,.395,housing,.089)
 rr('Matte face',0,0,.29,1.98,7.06,.062,.36,black,.027)
 def key(n,x,y,m=pad,r=.211):
  disk(n+' · recess',x,y,.324,r+.018,.025,ink,.01)
  disk(n,x,y,.361,r,.107,m,.042)
 def line(n,x,y,points,weight=.014,color=white):
  stroke(n,x,y,.42,points,weight,color)
 def shape(n,x,y,pts,m=symbols):
  extrude(n,[(x+u,y+v) for u,v in pts],.442 if n=="Direction" else .420,.007,m,.002)
 def mark(x,y,s,w,m):
  o=label('Key · '+s,x,y,.421,s,.18,m)
  o.data.font=font
  b.context.view_layer.update()
  o.data.size*=w/max(.001,o.dimensions.x)
  # Convert printed legends to paths so no typeface is required to open the .blend.
  b.ops.object.select_all(action='DESELECT');o.select_set(True);b.context.view_layer.objects.active=o
  b.ops.object.convert(target='MESH')
 font=b.data.fonts.load(os.environ.get('VARDEN_FONT','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'))
 # Power and pointer keys. The aperture between them is not a button.
 x=.607;y=3.12
 key('Power',-x,y)
 ring('Power',-x,y,.42,.089,.012,red,118,422)
 line('Power',-x,y,[(0,.11),(0,.008)],.012,red)
 disk('Microphone aperture',0,y,.326,.022,.011,ink,.004)
 key('Pointer',x,y)
 rr('Mouse body',x,y-.025,.422,.111,.149,.01,.054,white,.003)
 line('Mouse cable',x,y,[(0,.055),(-.012,.084),(-.06,.106)],.009,white)
 stroke('Split',x,y,.431,[(-.056,-.004),(.056,-.004)],.006,ink)
 stroke('Split',x,y,.431,[(0,-.003),(0,.055)],.006,ink)
 # Bookmark, microphone, settings.
 y=2.175
 key('Bookmark',-x,y)
 line('Bookmark',-x,y,[(-.067,-.091),(-.067,.09),(.067,.09),(.067,-.091),(0,-.053),(-.067,-.091)],.013)
 key('Settings',x,y)
 annulus('Gear',x,y,.42,.037,.081,.013,white,.003)
 for i in range(8):
  a=i*pi/4
  disk('Tooth',x+.08*cos(a),y+.08*sin(a),.42,.022,.013,white,.003)
 y=2.327;key('Voice',0,y,milk,.22)
 micblue=mat('Microphone blue','1673ce',.06,.32)
 micred=mat('Microphone red','e93837',.06,.31)
 rr('Mic',0,y+.045,.421,.076,.143,.01,.037,micblue,.003)
 ring('Mic',0,y+.018,.42,.087,.014,micred,202,359)
 ring('Mic',0,y+.018,.42,.087,.014,gold,182,222)
 line('Mic',0,y,[(0,-.073),(0,-.113)],.014,mat('Green','00a76a',.05,.34))
 # Four way ring with centre select.
 y=1.255
 disk('D-pad recess',0,y,.324,.791,.028,ink)
 annulus('White direction ring',0,y,.373,.335,.768,.129,milk,.048)
 for i in range(4):
  a=i*pi/2
  shape('Direction',0,y,[(u*cos(a)-v*sin(a),u*sin(a)+v*cos(a)) for u,v in [(.596,0),(.49,.071),(.49,-.071)]])
 key('Select',0,y,pad,.316);mark(0,y,'OK',.253,white)
 # Lower arc.
 y=.353;key('Back',-x,y);key('Play pause',x,y)
 line('Back',-x,y,[(.117,0),(-.114,0)],.014)
 line('Back',-x,y,[(-.035,.079),(-.114,0),(-.035,-.079)],.014)
 shape('Play',x,y,[(-.096,-.068),(-.096,.068),(.009,0)],white)
 for u in [.046,.099]:line('Pause',x,y,[(u,.067),(u,-.067)],.012)
 y=.17;key('Home',0,y,milk,.228)
 shape('Home',0,y,[(0,.106),(.117,-.011),(.086,-.011),(.086,-.093),(.024,-.093),(.024,-.025),(-.024,-.025),(-.024,-.093),(-.086,-.093),(-.086,-.011),(-.117,-.011)])
 # Rockers and central keys.
 y=-.663
 for cx,n in [(-x,'Volume'),(x,'Channel')]:
  rr(n+' recess',cx,y,.324,.503,1.083,.022,.246,ink,.009)
  rr(n,cx,y,.363,.466,1.046,.107,.223,pad,.044)
 for dy in [-.327,.327]:
  line('Volume',-x,y+dy,[(-.071,0),(.071,0)],.014)
  sign=1 if dy>0 else -1
  line('Channel',x,y+dy,[(-.069,-.034*sign),(0,.033*sign),(.069,-.034*sign)],.012)
 line('Plus',-x,y+.327,[(0,-.069),(0,.069)],.014);mark(x,y,'P',.121,white)
 key('Mute',0,-.393,pad,.196);key('Menu',0,-.945,pad,.198)
 mark(0,-.945,'МЕНЮ',.294,white)
 for cx,cy in [(-x,y),(0,-.393)]:
  line('Speaker',cx,cy,[(-.092,.029),(-.05,.029),(.002,.083),(.002,-.083),(-.05,-.029),(-.092,-.029),(-.092,.029)],.009)
  for r in [.076,.107]:ring('Audio',cx,cy,.421,r,.008,white,-42,42)
 line('Mute',0,-.393,[(-.091,.102),(.082,-.102)],.013)
 # Four shortcut caps. The letters are modeled into the printed face.
 for xx,yy,n in [(-.485,-1.55,'WINK'),(.485,-1.55,'VK Видео'),(-.485,-2.085,'RUTUBE'),(.485,-2.085,'USB')]:
  rr(n+' recess',xx,yy,.325,.773,.415,.024,.205,ink,.008)
  rr(n,xx,yy,.363,.741,.389,.111,.193,milk,.046)
  if n=='WINK':
   mark(xx-.055,yy,n,.408,symbols)
   line(n,xx+.205,yy,[(-.021,.052),(.033,0),(-.021,-.052)],.023,mat('Orange','ff5317',.15,.24))
  elif n=='VK Видео':
   mark(xx+.068,yy,n,.442,symbols)
   rr(n,xx-.226,yy,.425,.153,.136,.011,.04,micblue,.003)
   rr(n,xx-.209,yy,.432,.127,.136,.008,.04,micred,.002)
   extrude(n,[(xx-.226,yy-.033),(xx-.226,yy+.033),(xx-.175,yy)],.439,.005,white,.001)
  elif n=='RUTUBE':
   mark(xx,yy,n,.527,symbols);disk(n,xx+.271,yy+.047,.423,.012,.008,micred,.003)
  else:mark(xx,yy,n,.331,symbols)

def save_render(name):
 if args.source:
  args.source.mkdir(parents=True,exist_ok=True)
  b.context.preferences.filepaths.save_version=0
  b.ops.wm.save_as_mainfile(filepath=str(args.source/(name+'.blend')),compress=True)
 R.filepath=str(args.out/(name+'.png'));b.ops.render.render(write_still=True)
if args.design=='remote':
 remote();save_render(args.design)

def globe():
 orient(13,-22,-19)
 core=mat('Ocean','122486',.38,.22,.52)
 orb('Deep blue',0,0,0,2.25,core)
 orb('Atmosphere',0,0,0,2.39,violet)
 for j in range(8):
  a=j*pi/8.
  pipe('Meridian',[(2.4*sin(q*pi/90)*cos(a),2.4*cos(q*pi/90),2.4*sin(q*pi/90)*sin(a)) for q in range(180)],.026 if j%2==0 else .015,chrome,True)
 for j in range(-4,5):
  ang=rad(18*j)
  pipe('Latitude',[(2.4*cos(ang)*cos(i*pi/90),2.4*sin(ang),2.4*cos(ang)*sin(i*pi/90)) for i in range(180)],.034 if j==0 else .019,cyan if j==0 else chrome,True)
 for s in (-1,1):
  orb('Axis',0,2.41*s,0,.108,gold)
 orbit=empty('Orbit');orbit.parent=assembly;orbit.rotation_euler=(rad(63),rad(29),rad(66))
 ring('Orbit',0,0,0,3.15,.027,gold,par=orbit)
 for a in [33,186,222]:
  orb('City',3.15*cos(rad(a)),3.15*sin(rad(a)),0,.115 if a!=33 else .21,white if a==222 else gold,orbit)

def wifi():
 orient(15,-24,-10)
 base=-2.09
 for i in range(3):
  radius=1.48+1.24*i
  w=.355
  lim=rad(51)
  shape=[]
  for j in range(97):
   a=-lim+2*lim*j/96
   shape.append(((radius+w)*sin(a),base+(radius+w)*cos(a)))
  for j in range(1,33):
   a=pi*j/32
   shape.append((radius*sin(lim)+w*sin(lim+a),base+radius*cos(lim)+w*cos(lim+a)))
  for j in range(1,97):
   a=lim-2*lim*j/96
   shape.append(((radius-w)*sin(a),base+(radius-w)*cos(a)))
  for j in range(1,32):
   a=pi+pi*j/32
   shape.append((-radius*sin(lim)+w*sin(a-lim),base+radius*cos(lim)+w*cos(a-lim)))
  extrude('Solid core',shape,0,.41,[indigo,blue,silver][i],.15)
  extrude('Bezel',shape,.14,.132,chrome,.056)
  extrude('Optical resin',shape,.275,.246,[violet,aqua,glass][i],.118)
 orb('Receiver',0,base,.04,.5,enamel)
 orb('Halo',0,base,.04,.606,aqua)

# Optical studies for the account and app illustrations only. Same cameras and alpha canvas.
def soft_light():
 for o in list(S.objects):
  if o.type=='LIGHT':b.data.objects.remove(o,do_unlink=True)
 worldbg.inputs[0].default_value=(.18,.235,.51,1)
 worldbg.inputs[1].default_value=.24
 S.cycles.max_bounces=10;S.cycles.transmission_bounces=7
 S.cycles.adaptive_threshold=.022
 S.cycles.sample_clamp_indirect=2.0;S.cycles.sample_clamp_direct=8.0
 S.cycles.caustics_refractive=False;S.cycles.caustics_reflective=False
 light('Silk above',(-5.3,5.6,6.3),700,'fffbf6',4.1,3.7)
 light('Window line',(-5.6,2.1,2.3),255,'c5f4ff',.34,6.2)
 light('Cold rim',(4.4,4.5,-.6),690,'bfd7ff',1.2,5.5)
 light('Strip along the top',(0,5.7,-2),890,'90d8ff',6.5,.62)
 light('Lavender bounce',(1,-4.67,-1.8),645,'ae91ff',5,.8)
 light('Blush edge',(5,-2.7,-.9),380,'ffaea2',.68,3.4)
 light('Narrow ribbon',(4.9,.4,3.7),168,'d2e9ff',.38,5)
 light('Fill',(1,-3,6.8),107,'bdceff',5,2.6)

 # Soft elliptical reflections. Only specular rays see these studio cards.
 from mathutils import Quaternion
 for n,co,w,h,angle,pw,col in [
   ('Silk streak',(-5.55,1.9,4.55),5.5,2.0,16,4.0,'f9fbff'),
   ('Cool arc',(-5.0,-5.4,1.85),6.0,.42,27,5.3,'bcdfff')]:
  b.ops.mesh.primitive_plane_add(size=2,location=co)
  o=b.context.object;o.name=n;o.scale=(w,h,1)
  o.rotation_mode='QUATERNION'
  o.rotation_quaternion=Vector(co).to_track_quat('Z','Y') @ Quaternion((0,0,1),rad(angle))
  o.visible_camera=False;o.visible_diffuse=False;o.visible_shadow=False
  o.visible_transmission=False;o.visible_volume_scatter=False
  m=b.data.materials.new(n);m.use_nodes=True;o.data.materials.append(m)
  m.cycles.emission_sampling='NONE'
  nodes=m.node_tree.nodes;link=m.node_tree.links.new;nodes.clear()
  tex=nodes.new('ShaderNodeTexCoord');tex.location=(-800,80)
  length=nodes.new('ShaderNodeVectorMath');length.operation='LENGTH';length.location=(-620,80)
  link(tex.outputs['Object'],length.inputs[0])
  falloff=nodes.new('ShaderNodeValToRGB');falloff.location=(-440,80)
  ramp=falloff.color_ramp;ramp.interpolation='EASE'
  ramp.elements[0].position=.23;ramp.elements[0].color=(1,1,1,1)
  ramp.elements[1].color=(0,0,0,1)
  link(length.outputs['Value'],falloff.inputs[0])
  tr=nodes.new('ShaderNodeBsdfTransparent');tr.location=(-120,-95)
  em=nodes.new('ShaderNodeEmission');em.location=(-120,-250)
  em.inputs[0].default_value=(*rgb(col),1);em.inputs[1].default_value=pw
  mix=nodes.new('ShaderNodeMixShader');mix.location=(135,40)
  link(falloff.outputs['Color'],mix.inputs[0]);link(tr.outputs[0],mix.inputs[1]);link(em.outputs[0],mix.inputs[2])
  out=nodes.new('ShaderNodeOutputMaterial');out.location=(345,40);link(mix.outputs[0],out.inputs[0])

def lens(n,x,y,z,r,rings,m,square=False,hollow=False):
 # Smoothly varying curvature across the crown and the shoulders of each lens.
 pts=[];faces=[];N=160
 for u,w in rings:
  for i in range(N):
   a=2*pi*i/N
   sc=(abs(cos(a))**4.65+abs(sin(a))**4.65)**(-1/4.65) if square else 1
   pts.append((u*r*sc*cos(a),u*r*sc*sin(a),w*r))
 for j in range(len(rings)-1):
  for i in range(N):
   k=j*N+i;t=j*N+(i+1)%N
   faces.append((k,t,t+N,k+N))
 if hollow:
  start=len(pts)-N
  for i in range(N):
   k=(i+1)%N
   faces.append((start+i,start+k,k,i))
 else:
  faces.extend([tuple(reversed(range(N))),tuple(range(len(pts)-N,len(pts)))])
 obj=mesh(n,pts,faces,m,(x,y,z))
 for face in obj.data.polygons:face.use_smooth=True
 return obj

def colour_film(name,colours):
 # A coloured interlayer, just below the cover glass. Diagonal sweep with a curved horizon.
 m=mat(name,'ffffff',.19,.37,.0,em=.265)
 m.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.14
 nt=m.node_tree; nodes=nt.nodes; wire=nt.links.new
 ts=nodes.new('ShaderNodeTexCoord');ts.location=(-980,190)
 space=nodes.new('ShaderNodeVectorMath');space.operation='SUBTRACT'
 space.inputs[1].default_value=(.94,-.26,.48);space.location=(-760,190)
 wire(ts.outputs['Generated'],space.inputs[0])
 space2=nodes.new('ShaderNodeVectorMath');space2.operation='MULTIPLY';space2.location=(-550,190)
 space2.inputs[1].default_value=(.67,.76,0);wire(space.outputs[0],space2.inputs[0])
 length=nodes.new('ShaderNodeVectorMath');length.operation='LENGTH';length.location=(-355,190)
 wire(space2.outputs[0],length.inputs[0])
 ramp=nodes.new('ShaderNodeValToRGB');ramp.location=(-170,160)
 c=ramp.color_ramp;c.interpolation='EASE';c.elements.remove(c.elements[1])
 for j,(pos,col) in enumerate(colours):
  e=c.elements.new(pos) if j else c.elements[0];e.position=pos;e.color=(*rgb(col),1)
 wire(length.outputs['Value'],ramp.inputs[0])
 p=nodes.get('Principled BSDF');p.location=(150,270)
 nodes.get('Material Output').location=(530,270)
 for key in ('Base Color','Emission Color'):wire(ramp.outputs[0],p.inputs[key])
 return m

def crystal(name,col):
 m=mat(name,col,.0,.042,.12,1,ior=1.46)
 # Send direct light through the transparent cover to the coloured film.
 tree=m.node_tree;nodes=tree.nodes;link=tree.links.new
 lp=nodes.new('ShaderNodeLightPath');lp.location=(110,530)
 tr=nodes.new('ShaderNodeBsdfTransparent');tr.location=(130,-130)
 mix=nodes.new('ShaderNodeMixShader');mix.location=(430,100)
 out=nodes.get('Material Output');out.location=(650,100)
 link(lp.outputs['Is Shadow Ray'],mix.inputs[0])
 link(nodes.get('Principled BSDF').outputs[0],mix.inputs[1])
 link(tr.outputs[0],mix.inputs[2]);link(mix.outputs[0],out.inputs[0])
 return m

def jewel(x,y,z,r,colors,edge_color,square=False):
 def part(n,profile,m,hollow=False):
  return lens(n,x,y,z,r,profile,m,square,hollow)
 rim=mat('Anodized edge',edge_color,.81,.214,.2)
 part('Satin edge',[(.08,-.353),(.85,-.353),(.92,-.34),(.962,-.316),(.987,-.278),(.996,-.226),(.996,-.09),(.98,-.067),(.87,-.05),(.05,-.05)],rim)
 part('Polished lip',[(.1,-.233),(.95,-.233),(.99,-.225),(.999,-.204),(1,-.154),(.991,-.134),(.949,-.12),(.05,-.12)],chrome)
 part('Inlay',[(.09,-.113),(.978,-.113),(.993,-.093),(.993,-.067),(.963,-.042),(.1,-.042)],rim)
 part('Colour film',[(.01,-.062),(.90,-.062),(.959,-.052),(.968,-.032),(.952,-.014),(.91,-.008),(.83,-.006),(.05,-.006)],colour_film('Colour film',colors))
 # A fine glint follows the rim just below the lens.
 part('Reflective channel',[(.902,.001),(.91,.001),(.919,.002),(.926,.014),(.924,.022),(.918,.026),(.913,.027),(.908,.025),(.905,.014),(.902,.006)],chrome,True)
 part('Luminous inlay',[(.884,.008),(.888,.008),(.897,.011),(.897,.015),(.892,.021),(.886,.017),(.884,.012)],mat('Edge tint','aadcff',.32,.18,.25,em=.66),True)
 part('Optical cover',[(.03,-.004),(.934,-.004),(.968,-.014),(.98,-.029),(.993,-.028),(.998,-.017),(1,.019),(.992,.067),(.982,.091),(.963,.117),(.92,.138),(.867,.146),(.798,.155),(.7,.164),(.6,.171),(.48,.177),(.35,.182),(.212,.185),(.04,.187)],crystal('Optical cover','f0f7ff'))

def account():
 soft_light();orient(16,-24,-10)
 jewel(0,0,0,2.73,[(.23,'a167ff'),(.385,'6633eb'),(.545,'231692'),(.68,'1334d4'),(.866,'0879f9'),(1,'4cdaff')],'4457cb')
 pearl_white=mat('Opal','edf6ff',.20,.235,.52,em=.1)
 orb('Portrait',0,.858,.844,.745,pearl_white).scale[2]=.55
 # A continuously curved bust with a shallow convex base.
 def bez(p,q,r,s,t):
  a=1-t
  return tuple(a*a*a*u+3*t*a*a*v+3*t*t*a*w+t**3*k for u,v,w,k in zip(p,q,r,s))
 half=[]
 for seg in [((0,-.109),(.712,-.109),(1.571,-.51),(1.571,-1.119)),
             ((1.571,-1.119),(1.571,-1.585),(.75,-1.57),(0,-1.57))]:
  half.extend(bez(*seg,i/40) for i in range(40))
 pts=half+[(0,-1.57)]+[(-x,y) for x,y in reversed(half[1:])]
 extrude('Shoulders',pts,.696,.406,pearl_white,.182)
 x,y=1.767,-1.606
 disk('Badge base',x,y,.898,.826,.205,chrome,.078)
 jewel(x,y,1.056,.818,[(.2,'161ca2'),(.52,'0c4cd6'),(.72,'047efa'),(1,'43d5ff')],'118aff')
 for w,h in [(.8,.163),(.163,.8)]:
  rr('Plus',x,y,1.282,w,h,.14,.081,white,.06)

def clock():
 orient(11,-22,-8)
 disk('Case',0,0,-.15,2.86,.68,batt,.18)
 annulus('Steel',0,0,.03,2.66,2.886,.42,silver,.083)
 annulus('Mirror polish',0,0,.23,2.613,2.802,.17,chrome,.06)
 disk('Marine dial',0,0,.16,2.647,.225,mat('Marine','112046',.46,.27,.25),.049)
 ring('Inner lip',0,0,.309,2.549,.023,gold)
 ring('Chapter',0,0,.301,2.019,.008,silver)
 for j in range(60):
  a=j*pi/30;large=j%5==0
  o=rr('Index',0,2.29 if large else 2.385,.329,.096 if large else .035,.346 if large else .118,.064,.016,gold if large else enamel,.011)
  o.rotation_euler.z=a
  if large:
   o=rr('Index light',0,2.292,.368,.045,.244,.019,.012,white,.008);o.rotation_euler.z=a
 label('House mark',0,1.204,.286,'V A R D E N',.225,enamel)
 ring('Seconds track',0,-1.137,.309,.543,.012,silver)
 for j in range(20):
  a=j*pi/10
  disk('Second',.453*cos(a),-1.137+.453*sin(a),.31,.021,.029,white,.004)
 # The system draws the hands on the same dial plane, in local time.
 # 11°, -22°, -8° in XYZ order, orthographic width 7.6. Keep both surfaces in sync.
if args.design in ('globe','wifi','account','clock'):
 globals()[args.design]();save_render(args.design)

def display():
 orient(12,-21,-5)
 rr('Display body',0,.32,0,6.42,3.83,.38,.236,batt,.104)
 rr('Aluminium trim',0,.32,.161,6.42,3.813,.13,.244,chrome,.057)
 rr('Frame',0,.32,.222,6.335,3.738,.102,.196,ink,.048)
 rr('Panel',0,.32,.266,6.201,3.61,.062,.157,mat('OLED','060a22',.53,.145,.49),.028)
 for j in range(32):
  coords=[]
  for i in range(121):
   t=i/120;f=j/31
   a=sin(pi*t)**.44
   q=.95*sin(8.7*t-1+f*3.1)+.46*cos(14*t-f*2.7+.3)
   coords.append(((t-.5)*6.12,.34+(q*.825+.46*(f-.5))*a,.352+.024*cos(t*6+f*3.3)))
  m=mat('Aurora %02d'%j,(.075+f**3*.72,.055+(1-f)**3*.78,.94-.49*f**4),.35,.2,.4,em=.43)
  pipe('Spectrum',coords,.013,m)
 rr('Stand',0,-1.734,-.148,1.187,.72,.24,.082,batt,.07)
 rr('Stand base',0,-2.047,.015,3.482,.144,1.141,.07,silver,.06)
 rr('Soundbar',0,-2.107,1.185,5.438,.507,.55,.213,batt,.126)
 rr('Mesh grille',0,-2.107,1.453,5.24,.39,.075,.172,dark,.034)
 for j in range(-65,66):
  hh=.136-.101*max(0,(abs(j)-59)/6)**2
  stroke('Slot',j*.039,-2.107,1.491,[(0,-hh),(0,hh)],.006,batt)
 rr('Status',0,-2.107,1.51,.278,.031,.023,.014,cyan,.009)

def done():
 orient(15,-24,-9)
 mint=mat('Lagoon','04928b',.58,.2,.38)
 emerald=mat('Mint crystal','38ebe1',.19,.119,.45,.58)
 disk('Backing',0,0,-.077,2.486,.38,mint,.14)
 disk('Glass',0,0,.103,2.625,.3,emerald,.124)
 annulus('Rim',0,0,.06,2.53,2.68,.243,chrome,.059)
 ring('Light',0,0,.239,2.34,.021,cyan)
 path=[(-1.627,.02),(-1.247,.402),(-.492,-.36),(1.36,1.488),(1.754,1.094),(-.495,-1.177)]
 extrude('Check silver',path,.465,.33,chrome,.105)
 extrude('Check porcelain',path,.615,.222,enamel,.09)
 for j in range(12):
  a=(j+.37)*pi/6;r=2.96+.38*sin(7.*j)
  px=r*cos(a);py=r*sin(a);pz=.72*sin(j*2.4)
  m=[gold,chrome,emerald,pearl][j%4]
  if j%3==0:orb('Floating pearl',px,py,pz,.125,m)
  else:
   o=rr('Confetti',0,0,0,.164,.362,.089,.056,m,.028)
   o.location=(px,py,pz);o.rotation_euler=(j*.6,j*.5,a+.33)
if args.design in ('display','done'):
 globals()[args.design]();save_render(args.design)

# Custom lettering in local coordinates. Outline holes use a second spline.
def wordmark():
 def arc(cx,cy,rx,ry):
  return [(cx+rx*cos(rad(t)),cy+ry*sin(rad(t))) for t in range(90,-91,-5)]
 return [
  [[(0,1),(.159,1),(.497,.207),(.842,1),(1,1),(.557,0),(.439,0)]],
  [[(0,0),(.159,0),(.497,.793),(.842,0),(1,0),(.557,1),(.439,1)]],
  [[(0,0),(0,1)]+arc(.458,.699,.339,.301)+[(.862,0),(.672,0),(.391,.399),(.144,.399),(.144,0)],
   [(.144,.525)]+list(reversed(arc(.445,.699,.206,.174)))+[(.144,.873)]],
  [[(0,0),(0,1)]+arc(.355,.5,.534,.50),
   [(.145,.13)]+list(reversed(arc(.349,.5,.389,.37)))+[(.145,.87)]],
  [[(0,0),(0,1),(.742,1),(.742,.875),(.146,.875),(.146,.567),(.664,.567),(.664,.44),(.146,.44),(.146,.125),(.754,.125),(.754,0)]],
  [[(0,0),(0,1),(.137,1),(.746,.23),(.746,1),(.889,1),(.889,0),(.751,0),(.145,.771),(.145,0)]]]
def frame_key(ob,key,frame,value):
 setattr(ob,key,value);ob.keyframe_insert(data_path=key,frame=frame)
def boot():
 for ob in list(S.objects):
  if ob.type=='LIGHT':b.data.objects.remove(ob,do_unlink=True)
 camera.type='PERSP';camera.lens=75.;camera.sensor_width=36.
 R.resolution_x=960;R.resolution_y=288;R.fps=30
 R.dither_intensity=0;S.cycles.use_animated_seed=False
 R.use_persistent_data=True;R.film_transparent=False;R.image_settings.color_mode='RGB'
 S.frame_start=1;S.frame_end=108;S.cycles.max_bounces=2;S.cycles.use_adaptive_sampling=False
 # A mirror studio. Important for stable temporal highlights on a CPU render.
 S.world.cycles.sampling_method='NONE'
 def node(tree,name):return tree.nodes.new('ShaderNode'+name)
 def op(t,mode,a,b):
  v=node(t,'Math');v.operation=mode
  for i,s in enumerate([a,b]):
   if isinstance(s,(int,float)):v.inputs[i].default_value=s
   else:t.links.new(s,v.inputs[i])
  return v.outputs[0]
 def ramp(t,coord,stops):
  r=node(t,'ValToRGB');cr=r.color_ramp;cr.elements.remove(cr.elements[1])
  for i,(u,c) in enumerate(stops):
   e=cr.elements.new(u) if i else cr.elements[0];e.position=u;e.color=(*c,1.)
  cr.interpolation='EASE';t.links.new(coord,r.inputs[0]);return r.outputs[0]
 t=S.world.node_tree
 xyz=node(t,'SeparateXYZ');t.links.new(node(t,'TexCoord').outputs['Generated'],xyz.inputs[0])
 projected=op(t,'ADD',.5,op(t,'ADD',op(t,'MULTIPLY',xyz.outputs['X'],.21),op(t,'MULTIPLY',xyz.outputs['Y'],4.16)))
 strip=ramp(t,projected,[(0,(.05,.05,.18)),(.1,(.78,1.2,2.1)),(.17,(.024,.048,.095)),(.27,(.35,.61,1.13)),(.3,(3,4,6)),(.33,(.08,.14,.29)),(.48,(.42,.65,1.14)),(.56,(4.1,4.9,5.6)),(.65,(.041,.081,.215)),(.70,(2.4,1.4,1)),(.94,(.28,.49,.79)),(1,(.035,.037,.19))])
 mix=node(t,'MixRGB');mix.inputs[2].default_value=(0,0,0,1)
 t.links.new(node(t,'LightPath').outputs['Is Camera Ray'],mix.inputs[0])
 t.links.new(strip,mix.inputs[1]);t.links.new(mix.outputs[0],worldbg.inputs[0]);worldbg.inputs[1].default_value=1
 panel=empty('Softbox · moving strip')
 for f,x in ((1,-6),(25,-4.9),(60,5.3),(108,5.3)):frame_key(panel,'location',f,(x,0,0))
 def surface(n,tint,glint):
  m=mat(n,tint,1,.009);t=m.node_tree;p=t.nodes.get('Principled BSDF')
  tc=node(t,'TexCoord');tc.object=panel;xy=node(t,'SeparateXYZ');t.links.new(tc.outputs['Object'],xy.inputs[0])
  r=op(t,'ADD',xy.outputs['X'],op(t,'MULTIPLY',xy.outputs['Y'],-.54))
  v=op(t,'ABSOLUTE',r,0)
  shine=ramp(t,v,[(0,glint),(.14,tuple(c*.82 for c in glint)),(.28,tuple(c*.2 for c in glint)),(.95,(0,0,0))])
  p.inputs['Emission Strength'].default_value=1.25;t.links.new(shine,p.inputs['Emission Color'])
  return m
 satin=surface('Polished titanium','cbdafa',(2.4,3.1,4.2))
 glacier=surface('Arctic blue','399ee4',(.24,2.3,4.8))
 marks=wordmark();widths=[max(q[0] for q in p[0]) for p in marks];gap=.237
 x=-(sum(widths)+5*gap)*.5
 for i,paths in enumerate(marks):
  n='VΛRDEN'[i];w=widths[i]
  cu=b.data.curves.new(n,'CURVE');cu.dimensions='2D';cu.fill_mode='BOTH';cu.extrude=.061;cu.bevel_depth=.022;cu.bevel_resolution=4
  for points in paths:
   sp=cu.splines.new('POLY');sp.points.add(len(points)-1);sp.use_cyclic_u=True
   for p,(u,v) in zip(sp.points,points):p.co=(u-w/2,v-.5,0,1)
  o=b.data.objects.new(n,cu);S.collection.objects.link(o);put(o,n,glacier if i==1 else satin,(0,0,0))
  pos=x+w/2;x+=w+gap
  for f,k in ((1,1.),(4+3*i,1.),(18+3*i,.28),(42+3*i,0.)):
   frame_key(o,'location',f,(pos*(1+.224*k),.105-.412*k,k))
   frame_key(o,'rotation_euler',f,(rad(-36*k),rad(80*k),rad(4*k)))
  # Animate each solid as a unit with a staggered entry.
  for f,sz in ((1,.001),(4+3*i,.001),(18+3*i,.98),(32+3*i,1.)):
   frame_key(o,'scale',f,(sz,sz,sz))
 for i in range(3):
  m=mat('Indicator '+str(i),'65ceff',.82,.095,em=.08)
  k=m.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength']
  dot=orb('Indicator',.183*(i-1),-.863,0,.033,m)
  for f in range(1,110):
   phase=2*pi*(f-61)/48.-i*.95
   a=(.5+.5*cos(phase))**3
   amp=min(1.,max(.0,(f-37-4*i)/13.))
   a=(.76+a*.55)*amp
   frame_key(dot,'scale',f,(a,a,a));frame_key(k,'default_value',f,.26+2.6*a*a*a)
 R.filepath=str(args.out/'frame-');S.frame_set(53)
 if args.source:
  args.source.mkdir(parents=True,exist_ok=True)
  b.context.preferences.filepaths.save_version=0
  b.ops.wm.save_as_mainfile(filepath=str(args.source/'boot.blend'),compress=True)
 # Only the three lights move during the loop. Render a 96 × 48 inset, then
 # composite onto frame 60 in the offline packer, never on the TV.
 if args.start<=60:
  S.frame_start=args.start;S.frame_end=min(60,args.end)
  b.ops.render.render(animation=True)
 if args.end>60:
  S.frame_start=max(args.start,61);S.frame_end=args.end
  R.use_border=True;R.use_crop_to_border=True
  R.border_min_x=432/960;R.border_max_x=528/960
  R.border_min_y=36/288;R.border_max_y=84/288
  S.cycles.samples=32
  b.ops.render.render(animation=True)
if args.design=='boot':boot()

def gear():
 orient(19,-24,-10)
 # Machined teeth with rounded shoulders and coaxial bearing.
 wheel=mat('Tungsten','6e8aa6',.81,.234,.29)
 rim=[]
 for j in range(12):
  for deg,r in [(-14,2.44),(-10,2.44),(-7,2.92),(-5,3.),(5,3.),(7,2.92),(10,2.44),(14,2.44)]:
   a=rad(deg+30*j);rim.append((cos(a)*r,sin(a)*r))
 extrude('Machined body',rim,0,.72,silver,.087)
 disk('Inset',0,0,.363,2.14,.11,wheel,.04)
 ring('Ridge',0,0,.438,2.063,.038,chrome)
 disk('Enamel',0,0,.442,1.97,.106,dark,.045)
 annulus('Ring',0,0,.515,1.47,1.93,.19,silver,.067)
 annulus('Edge',0,0,.56,1.22,1.464,.196,chrome,.067)
 disk('Recess',0,0,.516,1.227,.128,black,.058)
 ring('Light',0,0,.604,1.062,.019,cyan)
 disk('Quartz',0,0,.568,.997,.182,batt,.08)
 for i in range(12):
  a=rad(30*i)
  disk('Hex bolt',1.701*sin(a),1.701*cos(a),.618,.074,.025,batt,.009)
  stroke('Slot',1.701*sin(a),1.701*cos(a),.632,[(-.037,-.016),(.037,.016)],.009,ink)
 for r in range(21,46):
  ring('Turning',0,0,.66,r*.019,.002,chrome)

def grid_films():
 return [
  ([(.2,'8541ff'),(.39,'2521d0'),(.61,'053cde'),(.825,'008bf9'),(1,'01e3ff')],'3558d9'),
  ([(.2,'e21b82'),(.45,'fa164a'),(.68,'f53230'),(.875,'ff6839'),(1,'ffbe51')],'ee4b59'),
  ([(.2,'014d87'),(.44,'008aa2'),(.69,'00ae93'),(.87,'12dfb2'),(1,'70ffcf')],'0da6ad'),
  ([(.2,'3f1eaf'),(.4,'5b19dc'),(.6,'9d32fc'),(.805,'c648f9'),(1,'ff92eb')],'8445d4')]

def grid():
 soft_light();orient(21,-26,-13)
 films=grid_films()
 for i,(x,y) in enumerate([(-1.367,1.367),(1.367,1.367),(-1.367,-1.367),(1.367,-1.367)]):
  z=[0,.31,-.13,.108][i]
  jewel(x,y,z,1.222,*films[i],square=True)
  zz=z+.36
  if i==0:extrude('Play',[(x-.344,y+.57),(x-.344,y-.57),(x+.619,y)],zz,.209,white,.092)
  if i==1:
   ring('Radio',x,y,zz,.569,.068,white)
   ring('Radio',x,y,zz,.306,.057,white)
   disk('Pin',x,y,zz,.106,.142,white,.058)
  if i==2:
   for j,h in enumerate([.565,1.037,1.32,.941,.454]):
    rr('Levels',x+(j-2)*.262,y,zz,.136,h,.149,.068,white,.06)
  if i==3:
   for k in range(4):
    a=pi*.5*k
    disk('Petals',x+.37*cos(a),y+.37*sin(a),zz,.254,.168,white,.076)
if args.design in ('gear','grid'):
 globals()[args.design]();save_render(args.design)

def sound():
 # Solid metal baffle, turned diaphragm and glass pressure waves.
 orient(10,-22,-9)
 cone=mat('Anodised titanium','566582',.89,.26,.38)
 diaphragm=mat('Laminated carbon','242e46',.55,.29,.26)
 trim=mat('Aurora blue','627dff',.52,.17,.6,em=.2)
 rubber=mat('Damping surround','101729',.08,.4)
 x=-.82
 rr('Cabinet shell',x,0,-.55,3.8,5.62,1.34,.83,batt,.29)
 rr('Chrome band',x,0,.03,3.82,5.64,.27,.85,chrome,.124)
 rr('Crystal baffle',x,0,.18,3.76,5.58,.35,.82,violet,.158)
 rr('Satin face',x,0,.287,3.54,5.36,.18,.72,black,.075)
 for cx,cy,r in [(x,-.84,1.54),(x,1.48,.78)]:
  disk('Well',cx,cy,.39,r,.13,ink,.05)
  ring('Cut bezel',cx,cy,.452,r*.97,.032*r,chrome)
  ring('Halo',cx,cy,.47,r*.926,.015*r,cyan if r>1 else pearl)
  annulus('Recess',cx,cy,.453,r*.71,r*.9,.05,diaphragm,.02)
  ring('Flexible surround',cx,cy,.482,r*.8,.08*r,rubber)
  for j in range(13):
   radius=r*(.33+.031*j)
   ring('Groove',cx,cy,.465+.10*(radius/r)**2,radius,.021*r,cone)
  disk('Dust cap',cx,cy,.528,.356*r,.096,ink,.039)
  ring('Reflector',cx,cy,.589,.33*r,.018*r,chrome)
  dome=orb('Dome',cx,cy,.566,.315*r,trim if r>1 else cone)
  dome.scale.z=.53
 for j,m in enumerate([aqua,violet,glass]):
  radius=1.48+j*.775
  path=[(.01+radius*cos(a),radius*sin(a),.78) for a in [rad(-43+86*i/96) for i in range(97)]]
  pipe('Crystal wave',path,.128,m)
  pipe('Core',[(p[0],p[1],p[2]-.01) for p in path],.059,[cyan,pearl,cyan][j])
  for end in (path[0],path[-1]):orb('Polished edge',*end,.128,m)
if args.design=='sound':
 sound();save_render(args.design)

def dock_glass():
 # A front view of the dock key. Match 14.04 × 9.05 vw, corner radius 1.6 vw.
 # Bake only the reflections and bevel. App colours and labels remain live.
 soft_light()
 w,h,r=7.02,4.525,.8
 R.resolution_y=round(args.size*h/w);camera.ortho_scale=w
 worldbg.inputs[0].default_value=(.083,.13,.205,1)
 worldbg.inputs[1].default_value=.41
 light('Ceiling strip',(-1.4,4.6,4.2),445,'e7f7ff',5.5,.44)
 light('Low strip',(3.1,-4.5,2.7),210,'a4ccff',2.3,.24)
 light('Soft reflection',(-2.55,3.7,11.0),315,'edf8ff',4.2,2.45)
 light('Low silver line',(-2.3,-5.6,3.15),295,'e2f6ff',2.8,.42)
 light('Corner kick',(5,-2.8,4.9),110,'ffecec',1,2.6)
 # Concentric rings form a turned lip and a gently convex surface.
 # The third coordinate is the opacity printed into a separate render pass.
 profile=[(0,-.21,.74),(.016,-.13,.81),(.043,-.061,.70),
          (.07,-.033,.51),(.089,-.043,.47),(.104,-.048,.43),
          (.118,-.022,.42),(.144,.023,.37),(.18,.055,.35),
          (.236,.083,.29),(.31,.105,.19),(.42,.119,.14),(.61,.141,.09),
          (.79,.155,.052),(1.15,.176,.015),(1.69,.184,0),(2.1,.185,0)]
 vertices=[];faces=[];weights=[]
 steps=32; stride=4*(steps+1)
 for j,(d,z,opacity) in enumerate(profile):
  radius=max(r-d,.60*(h/2-d)/(h/2))
  for quadrant in range(4):
   sx=1 if quadrant in (0,3) else -1
   sy=1 if quadrant<2 else -1
   for k in range(steps+1):
    a=(quadrant+k/steps)*pi/2
    x=sx*(w/2-d-radius)+radius*cos(a)
    y=sy*(h/2-d-radius)+radius*sin(a)
    # A slight variation along the edge keeps reflections off-axis.
    vertices.append((x,y,z+.011*x*y-.004*x*x-.003*y*y))
    weights.append(opacity)
  if j:
   start=stride*(j-1)
   for i in range(stride):
    t=start+(i+1)%stride
    faces.append((start+i,t,t+stride,start+i+stride))
 faces.append(tuple(range(len(vertices)-stride,len(vertices))))
 m=mat('Specular shell','ecf5ff',.985,.108,.1)
 obj=mesh('Dock · continuous bevel',vertices,faces,m)
 for p in obj.data.polygons:p.use_smooth=True
 weight=obj.data.attributes.new('coverage','FLOAT','POINT')
 weight.data.foreach_set('value',weights)
 # Use deterministic coverage instead of sampling a noisy transparent BSDF.
 layer=b.context.view_layer
 aov=layer.aovs.add();aov.name='Coverage';aov.type='VALUE'
 tree=m.node_tree;attribute=tree.nodes.new('ShaderNodeAttribute')
 attribute.attribute_name='coverage';attribute.location=(-400,-280)
 ao=tree.nodes.new('ShaderNodeOutputAOV');ao.aov_name='Coverage';ao.location=(-120,-280)
 tree.links.new(attribute.outputs['Fac'],ao.inputs['Value'])
 S.use_nodes=True;tree=S.node_tree;tree.nodes.clear()
 source=tree.nodes.new('CompositorNodeRLayers');source.location=(-460,0)
 alpha=tree.nodes.new('CompositorNodeSetAlpha');alpha.mode='APPLY';alpha.location=(-160,0)
 end=tree.nodes.new('CompositorNodeComposite');end.location=(110,0)
 tree.links.new(source.outputs['Image'],alpha.inputs['Image'])
 tree.links.new(source.outputs['Coverage'],alpha.inputs['Alpha'])
 tree.links.new(alpha.outputs[0],end.inputs[0])

def dock_mosaic():
 # Four plain glass keys. The printed symbols on the setup artwork would
 # be too fine to read at dock size.
 soft_light();camera.ortho_scale=5.68;orient(8,-9,-5)
 for i,(x,y) in enumerate([(-1.36,1.36),(1.36,1.36),(-1.36,-1.36),(1.36,-1.36)]):
  jewel(x,y,[0,.19,-.1,.07][i],1.204,*grid_films()[i],square=True)

if args.design in ('cover','mosaic'):
 (dock_glass if args.design=='cover' else dock_mosaic)()
 save_render(args.design)
