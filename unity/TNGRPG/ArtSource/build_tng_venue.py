"""Author an original meter-scale boxing venue. Run with Blender 4.3 in background."""
import bpy,math,sys,json,argparse
from pathlib import Path
from mathutils import Vector
p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--preview',required=True);a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
out=Path(a.output).resolve();out.mkdir(parents=True,exist_ok=True);tex=out/'Textures'
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=1
specs=[];mats={};meshes=[]
def material(name,color,rough=.6,metal=0,texture=None,normal=False,emission=0,tile=(1,1)):
 m=bpy.data.materials.new('TNG_'+name);m.use_nodes=True;n=m.node_tree.nodes;links=m.node_tree.links;bs=n.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*color,1);bs.inputs['Roughness'].default_value=rough;bs.inputs['Metallic'].default_value=metal
 if emission:bs.inputs['Emission Color'].default_value=(*color,1);bs.inputs['Emission Strength'].default_value=emission
 if texture:
  image=n.new('ShaderNodeTexImage');image.image=bpy.data.images.load(str(tex/(texture+'.png')));links.new(image.outputs['Color'],bs.inputs['Base Color'])
  if tile!=(1,1):
   uv=n.new('ShaderNodeTexCoord');mapping=n.new('ShaderNodeVectorMath');mapping.operation='MULTIPLY';mapping.inputs[1].default_value=(*tile,1);links.new(uv.outputs['UV'],mapping.inputs[0]);links.new(mapping.outputs[0],image.inputs['Vector'])
 if normal:
  img=n.new('ShaderNodeTexImage');img.image=bpy.data.images.load(str(tex/'SurfaceNormal.png'));img.image.colorspace_settings.name='Non-Color';bump=n.new('ShaderNodeNormalMap');bump.inputs['Strength'].default_value=.25;links.new(img.outputs['Color'],bump.inputs['Color']);links.new(bump.outputs['Normal'],bs.inputs['Normal'])
 mats[name]=m;specs.append({'name':m.name,'color':list(color),'roughness':rough,'metallic':metal,'texture':texture or '', 'normal':normal,'emission':emission,'tileX':tile[0],'tileY':tile[1]});return m
material('Concrete',(.45,.45,.45),.88,texture='Concrete',normal=True,tile=(5,5))
material('Wood',(.55,.4,.28),.48,texture='Wood',normal=True,tile=(4,3))
material('Rubber',(.1,.1,.12),.86,texture='Rubber',normal=True,tile=(4,4))
material('Brick',(.45,.31,.23),.91,texture='Brick',normal=True,tile=(3,2))
material('Steel',(.09,.11,.13),.3,.8)
material('Brushed',(.37,.4,.43),.28,.8)
material('Leather',(.08,.09,.1),.52,texture='Leather',normal=True)
material('Bag',(.1,.1,.1),.55,texture='Bag',normal=True)
material('Canvas',(.8,.8,.76),.88,texture='Canvas')
material('Brand',(1,1,1),.5,texture='Brand')
material('Red',(.54,.018,.035),.42)
material('Blue',(.015,.11,.38),.4)
material('RopeWhite',(.8,.79,.74),.7,normal=True)
material('White',(.84,.84,.8),.6)
material('Light',(1,.9,.76),.3,emission=4)
material('Glass',(.28,.42,.5),.18,.35)

def finish(obj,name,mat,bevel=0,smooth=False):
 obj.name=name;obj.data.materials.append(mats[mat]);meshes.append(obj)
 if bevel:
  mod=obj.modifiers.new('Machined soft edges','BEVEL');mod.width=bevel;mod.segments=2
 if smooth:
  for poly in obj.data.polygons:poly.use_smooth=True
 return obj

def box(name,loc,size,mat,bevel=.025):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.scale=size;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);return finish(o,name,mat,bevel)

def cyl(name,start,end,radius,mat,verts=16):
 start,end=Vector(start),Vector(end);direction=end-start
 bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=radius,depth=direction.length,end_fill_type='NGON',location=(start+end)*.5)
 o=bpy.context.object;o.rotation_euler=direction.to_track_quat('Z','Y').to_euler();return finish(o,name,mat,.006,True)

def quad(name,vertices,mat):
 mesh=bpy.data.meshes.new(name);mesh.from_pydata(vertices,[],[(0,1,2,3)]);mesh.update();uv=mesh.uv_layers.new(name='UVMap')
 for i,co in enumerate([(0,0),(1,0),(1,1),(0,1)]):uv.data[i].uv=co
 obj=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(obj);return finish(obj,name,mat)

def sign(x,y,z,w,h):
 right=Vector((1 if y>0 else -1,0,0));c=Vector((x,y,z));up=Vector((0,0,1))
 quad('Printed TNG wall signage',[c-right*w/2-up*h/2,c+right*w/2-up*h/2,c+right*w/2+up*h/2,c-right*w/2+up*h/2],'Brand')

def anchor(name,loc):
 o=bpy.data.objects.new(name,None);o.empty_display_type='ARROWS';o.location=loc;bpy.context.collection.objects.link(o);return o
# Room: actual modeled floor, walls, pilasters, trusses and glazed upper windows.
box('Structural slab',(0,0,-.14),(18.4,12.4,.25),'Concrete',.04)
box('Warm gym floor',(0,0,.012),(17.9,11.9,.03),'Wood',.008)
for y in (-6,6):
 box('Masonry lower wall',(0,y,1.3),(18.3,.23,2.6),'Brick',.035)
 box('Masonry upper band',(0,y,4.5),(18.3,.23,.8),'Brick')
 for x in range(-8,9,4):
  box('Steel window mullion',(x,y,3.3),(.11,.26,1.6),'Steel')
  box('Window glass',(x+1.8,y,3.3),(3.45,.06,1.45),'Glass',.01)
 box('Window sill',(0,y,2.62),(18.2,.32,.12),'Brushed')
for x in (-9,9):
 box('End masonry wall',(x,0,2.45),(.23,12.2,4.9),'Brick',.035)
 for y in (-5,-1,3,5.5):box('Structural wall pilaster',(x*.986,y,2.45),(.22,.25,4.9),'Concrete')
for x in (-8,-4,0,4,8):
 box('Roof truss top chord',(x,0,4.8),(.12,12.2,.18),'Steel')
 for y in (-4,-1,2):
  cyl('Truss diagonal',(x,y,4.8),(x,y+2.8,4.35),.035,'Steel')
 box('Truss lower chord',(x,0,4.35),(.08,12.1,.1),'Steel')
for x in (-5,1,6):
 for y in (-3,2):
  box('Suspended light housing',(x,y,4.12),(2.6,.3,.1),'Steel')
  box('Diffused LED panel',(x,y,4.055),(2.4,.22,.025),'Light',.008)
sign(2.1,5.855,3.55,6.6,2.92);sign(-3.4,-5.855,3.48,6.2,2.74)
# Training surface with joined tiles and seams.
for x in range(-7,0):
 for y in range(-4,3):box('Rubber training tile',(x+.5,y+.5,.052),(.988,.988,.05),'Rubber',.012)
# Six authored leather bags, hanging straps, chains and support gantry.
box('Bag station overhead',(-7.4,0,3.2),(.16,9.8,.16),'Steel')
for y in (-4.2,-2.5,-.8,.9,2.6,4.3):
 x=-7.4
 cyl('Leather heavy bag body',(x,y,.7),(x,y,1.95),.255,'Bag',24)
 for z in (.71,1.92):cyl('Heavy bag end seam',(x,y,z-.017),(x,y,z+.017),.262,'Leather',24)
 for off in (-.16,.16):
  cyl('Leather bag hanging strap',(x+off,y,1.94),(x,y,2.22),.018,'Leather',10)
  cyl('Steel hanging chain',(x,y,2.22),(x,y,3.12),.012,'Brushed',8)
# Bench, shelves and equipment details.
for x,y in [(-4.4,4.8),(7.5,-4.7)]:
 box('Bench wooden seat',(x,y,.48),(2.8,.48,.12),'Wood')
 for dx in (-1.05,1.05):
  box('Bench foot',(x+dx,y,.2),(.1,.48,.4),'Steel')
  box('Bench floor pad',(x+dx,y,.035),(.25,.62,.04),'Rubber')
 for dx in (-.7,0,.7):box('Training towel',(x+dx,y,.56),(.38,.3,.035),'White',.015)
for z in (.5,1,1.5):box('Equipment shelf',(7.9,3.8,z),(.65,2.4,.06),'Steel')
for y in (2.65,4.95):
 for x in (7.6,8.2):box('Equipment rack upright',(x,y,.88),(.05,.05,1.76),'Brushed',.006)
for y in (2.9,3.5,4.1,4.7):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=.18,location=(7.85,y,1.65));o=bpy.context.object;o.scale=(.8,1,.75);finish(o,'Medicine ball','Leather',0,True)
# Full-sized ring, 6.1 m inside ropes, elevated padded deck.
cx,cy=3.2,0.2
box('Elevated ring platform',(cx,cy,.48),(6.8,6.8,.96),'Steel',.08)
box('Ring deck cushion',(cx,cy,.99),(6.65,6.65,.12),'Rubber',.04)
# Printed canvas is its own UV surface, not a scene backdrop.
quad('Printed ring canvas',[(cx-3.27,cy-3.27,1.058),(cx+3.27,cy-3.27,1.058),(cx+3.27,cy+3.27,1.058),(cx-3.27,cy+3.27,1.058)],'Canvas')
for y in (-3.39,3.39):box('Red apron top piping',(cx,cy+y,.91),(6.8,.035,.045),'Red',.012)
for x in (-3.39,3.39):box('Red apron edge piping',(cx+x,cy,.91),(.035,6.8,.045),'Red',.012)
# Four real rope levels, tension hardware and contrasting corner pads.
for sx in (-1,1):
 for sy in (-1,1):
  x,y=cx+sx*3.23,cy+sy*3.23;color='Red' if (sx,sy)==(-1,-1) else 'Blue' if (sx,sy)==(1,1) else 'White'
  cyl('Ring corner post',(x,y,.9),(x,y,2.5),.09,'Steel',20)
  box('Corner safety padding',(cx+sx*3.02,cy+sy*3.02,1.83),(.23,.23,1.35),color,.1)
  for i,z in enumerate((1.45,1.72,1.99,2.26)):
   for dx,dy in ((-sx*.24,0),(0,-sy*.24)):
    cyl('Corner turnbuckle',(x,y,z),(x+dx,y+dy,z),.025,'Brushed',12)
for i,z in enumerate((1.45,1.72,1.99,2.26)):
 rope='Red' if i==3 else 'RopeWhite'
 for sy in (-1,1):cyl('Tensioned ring rope',(cx-3.04,cy+sy*3.04,z),(cx+3.04,cy+sy*3.04,z),.024,rope,16)
 for sx in (-1,1):cyl('Tensioned ring rope',(cx+sx*3.04,cy-3.04,z),(cx+sx*3.04,cy+3.04,z),.024,rope,16)
for side in (-1,1):
 for off in (-1.55,0,1.55):
  box('Rope spacer strap',(cx+off,cy+side*3.04,1.86),(.055,.055,.9),'Leather',.012)
  box('Rope spacer strap',(cx+side*3.04,cy+off,1.86),(.055,.055,.9),'Leather',.012)
# Entry steps, water stool and seconds' corner.
for i in range(3):box('Ring entry steps',(cx-1.7,cy-3.85+i*.23,.16+i*.16),(1.1,.85-i*.15,.32+i*.32),'Brushed',.025)
for sx,sy in ((-1,-1),(1,1)):
 x,y=cx+sx*2.6,cy+sy*2.6
 cyl('Corner stool seat',(x,y,1.47),(x,y,1.56),.2,'Leather',20)
 for dx,dy in ((-.1,-.1),(.1,-.1),(-.1,.1),(.1,.1)):cyl('Stool leg',(x+dx,y+dy,1.06),(x+dx,y+dy,1.48),.018,'Brushed',10)
anchors=[anchor('TNG_GymSpawn',(-3.6,-1.4,.081)),anchor('TNG_RingSpawn',(cx,cy,1.063))]
# Apply model finishing, merge static surfaces by material to reduce Web draw calls.
bpy.ops.object.select_all(action='DESELECT')
for o in meshes:
 bpy.context.view_layer.objects.active=o;o.select_set(True)
 for mod in list(o.modifiers):bpy.ops.object.modifier_apply(modifier=mod.name)
 o.select_set(False)
merged=[]
groups={name:[o for o in meshes if o.data.materials and o.data.materials[0]==mat]for name,mat in mats.items()}
for name,group in groups.items():
 if not group:continue
 bpy.ops.object.select_all(action='DESELECT')
 for o in group:o.select_set(True)
 bpy.context.view_layer.objects.active=group[0];bpy.ops.object.join();o=bpy.context.object;o.name='Venue_'+name;merged.append(o)
bpy.ops.object.select_all(action='DESELECT')
for o in merged+anchors:o.select_set(True)
bpy.context.view_layer.objects.active=merged[0]
bpy.ops.export_scene.fbx(filepath=str(out/'TNGBoxingVenue.fbx'),use_selection=True,object_types={'MESH','EMPTY'},axis_forward='-Z',axis_up='Y',apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',bake_anim=False,path_mode='RELATIVE',use_mesh_modifiers=True,add_leaf_bones=False)
(out/'materials.json').write_text(json.dumps({'materials':specs},indent=2))
print('VENUE MESH STATS',len(merged),'material groups',sum(len(o.data.vertices) for o in merged),'vertices')
# Preview rendering uses original geometry; these cameras/lights are not exported.
world=scene.world or bpy.data.worlds.new('Venue World');scene.world=world;world.use_nodes=True;world.node_tree.nodes['Background'].inputs[0].default_value=(.3,.35,.43,1);world.node_tree.nodes['Background'].inputs[1].default_value=.45
for loc,power,size in [((-4,-1,4),1200,5),((4,1,4),1700,5),((0,5,3.5),900,3)]:
 bpy.ops.object.light_add(type='AREA',location=loc);light=bpy.context.object;light.data.energy=power;light.data.shape='DISK';light.data.size=size
bpy.ops.object.light_add(type='SUN',location=(0,0,6));bpy.context.object.rotation_euler=(.35,-.4,-.2);bpy.context.object.data.energy=1.3
bpy.ops.object.camera_add(location=(-7.7,-4.8,3.5));camera=bpy.context.object;camera.rotation_euler=(Vector((2.0,.8,1.5))-camera.location).to_track_quat('-Z','Y').to_euler();camera.data.lens=23;scene.camera=camera
scene.render.engine='CYCLES';scene.cycles.samples=96;scene.cycles.use_denoising=False;scene.render.resolution_x=1280;scene.render.resolution_y=800;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.render.filepath=str(Path(a.preview).resolve())
bpy.ops.render.render(write_still=True)
