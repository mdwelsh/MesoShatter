"""Studio view of the populated HEX-A. Run with Blender in background mode.

Blender -b --factory-startup -P scripts/render_hex.py -- 2000 24
Requires rsvg-convert. Uses panel-cuts.csv, not the decorative preview SVG.
All dimensions are mm; panel coordinates start at the player's upper left.
"""
import csv
import math
import subprocess
import sys
import tempfile
from pathlib import Path
from math import sin, cos, pi

import bpy
from mathutils import Vector, Matrix

OUT = Path(__file__).resolve().parents[1] / 'trill-hex'
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
width, samples = (int(a) for a in args[:2]) if args else (2000, 24)
angle = 'angle' in args
# Optional orthographic Rack skin. Pointers and display are live Rack widgets.
rack_path = Path(args[3]).resolve() if args[2:3] == ['rack'] else None
W, H = 121.58, 128.5
with (OUT / 'panel-cuts.csv').open() as file:
    cuts = {row['ref']: row for row in csv.DictReader(file)}


def xy(ref):
    return tuple(float(cuts[ref][s]) for s in ('x_mm', 'y_mm'))


# Transparent ink and an illustrative on-screen instrument UI.
white, mint, orange, gray = '#f6f6ed', '#5ff2cc', '#ff8462', '#869aa9'


def svg(w, h, elements, pixels, name):
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / (name + '.png')
        markup = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
                  f'viewBox="0 0 {w} {h}" font-family="Avenir Next, DejaVu Sans, sans-serif" '
                  'font-weight="bold" text-anchor="middle">' + ''.join(elements) + '</svg>')
        subprocess.run(['rsvg-convert', '-w', str(pixels), '-o', path],
                       input=markup.encode(), check=True)
        img = bpy.data.images.load(str(path))
        img.pack()
        return img


def text(x,y,s,size,color=white,space=.12):
    return (f'<text x="{x}" y="{y}" font-size="{size}" letter-spacing="{space}" '
            f'fill="{color}">{s}</text>')


def line(points,color=gray,weight=.18):
    data = ' '.join(f'{x:.4f},{y:.4f}' for x,y in points)
    return (f'<polyline points="{data}" stroke="{color}" stroke-width="{weight}" '
            'fill="none" stroke-linejoin="round" stroke-linecap="round"/>')


def rect(x,y,w,h,color,r=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{color}"/>'


def face_art():
    a = [text(85.79,11.55,'MESOSHATTER',5.05,white,1.0),
         text(27.29,15.35,'DUAL CHAOS',2.04,mint,.55)]
    for j in range(5):
        a.append(line([(27.29+8.1*sin(t),9.25+2.55*sin(2*t+.28*j))
                       for t in [k*pi/100 for k in range(201)]], mint, .17))
    for ref,row in cuts.items():
        x,y = xy(ref)
        if ref.startswith('VR'):
            a.append(text(x,y-7.64,row['label'],1.99))
            for i in range(-10,11):
                t = i*pi/12
                length = 1.0 if i%5 == 0 else .48
                a.append(line([(x+r*sin(t),y-r*cos(t)) for r in (5.92,5.92+length)],
                              mint if i==0 else white if i%5==0 else gray, .3 if i%5==0 else .18))
        elif ref.startswith('J_'):
            output = 'OUT' in ref
            if output:
                a.append(rect(x-6.78,y-9.46,13.56,2.86,mint,.45))
            a.append(text(x,y-7.34,row['label'],1.84,'#101923' if output else white,.035))
        elif ref in ('SW1','ENC1'):
            a.append(text(x,51.75,row['label'],1.97,white,.18))
    for x1,x2 in [(54.96,116.62),(5.6,48.98)]:
        y = 54.45 if x1>50 else 48.62
        a.append(line([(x1,y),(x2,y)],'#667d8a',.16))
    a.append(text(85.79,119.88,'HEX  /  A',2.36,mint,.55))
    for x in [55.13,95.8]:
        a.append(line([(x,119),(x+20.65,119)],gray))
    # Index the six vertices on the aluminum, not on the touch electrodes.
    for i in range(6):
        t = i*pi/3
        a.append(line([(27.29+(28.5-abs(d)*12)*sin(t+d),94.25-(28.5-abs(d)*12)*cos(t+d)) for d in (-.115,0,.115)],mint,.34))
    return svg(W,H,a,4800,'legends')


def screen_art():
    a = [rect(0,0,240,240,'#040f18'),rect(11,11,31,23,mint,3),
         text(26,29,'L',19,'#081923'),text(59,29,'R',19,gray),
         text(121,28,'VOICE',17),text(204,28,'C4',19,mint),
         line([(10,44),(230,44)],'#39646e',1.5)]
    for i in range(11):
        a.append(line([(10+i*22,56),(10+i*22,160)],'#15313d',1))
    for j in range(5):
        a.append(line([(10,56+j*26),(230,56+j*26)],'#15313d',1))
    for j,col in [(1,orange),(0,mint)]:
        pts=[]
        for i in range(221):
            t = i*.065+j*.68
            v = sin(t+.76*sin(3*t+j))*.79 + .18*sin(4*t+i*.04+j)
            pts.append((10+i,96+24*j-36*v))
        a.append(line(pts,col,2.8))
    for i,(s,h) in enumerate(zip(['ATK','DEC','SUS','REL','CHA','SHP','FLD','ANI'],[.37,.66,.85,.47,.71,.55,.24,.79])):
        x,y = 11+(i%4)*56,182+(i//4)*32
        a.extend([text(x+23,y,s,14,white,1),rect(x,y+5,48,6,'#24424f'),rect(x,y+5,48*h,6,mint if i<4 else orange)])
    return svg(240,240,a,480,'voice')


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = samples
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 5
scene.cycles.diffuse_bounces = 2
scene.cycles.glossy_bounces = 3
scene.render.resolution_x = width
scene.render.resolution_y = round(width * (H / W if rack_path else 1 if angle else 1.05))
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.view_settings.view_transform = 'Standard'
scene.world = bpy.data.worlds.new('Studio')
scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs[0].default_value = (.112,.127,.155,1)


def material(name,color,metallic=0,rough=.38,grain=0,art=None,lit=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    bs = tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (*color,1)
    bs.inputs['Metallic'].default_value = metallic
    bs.inputs['Roughness'].default_value = rough
    link = tree.links.new
    if grain:
        noise = tree.nodes.new('ShaderNodeTexNoise')
        link(tree.nodes.new('ShaderNodeTexCoord').outputs['Object'],noise.inputs['Vector'])
        noise.inputs['Scale'].default_value = 13
        noise.inputs['Detail'].default_value = 2.2
        bump = tree.nodes.new('ShaderNodeBump')
        bump.inputs['Distance'].default_value = grain
        bump.inputs['Strength'].default_value = .38
        link(noise.outputs['Fac'],bump.inputs['Height'])
        link(bump.outputs['Normal'],bs.inputs['Normal'])
    if art:
        tex = tree.nodes.new('ShaderNodeTexImage')
        tex.image = art
        link(tree.nodes.new('ShaderNodeTexCoord').outputs['Generated'],tex.inputs['Vector'])
        if lit:
            link(tex.outputs['Color'],bs.inputs.get('Emission Color') or bs.inputs['Emission'])
            bs.inputs['Emission Strength'].default_value = 1.28
        else:
            mix = tree.nodes.new('ShaderNodeMixRGB')
            link(tex.outputs['Alpha'],mix.inputs[0])
            mix.inputs[1].default_value = (*color,1)
            link(tex.outputs['Color'],mix.inputs[2])
            link(mix.outputs[0],bs.inputs['Base Color'])
            metal = tree.nodes.new('ShaderNodeMath')
            metal.operation = 'MULTIPLY_ADD'
            metal.inputs[1].default_value = -metallic
            metal.inputs[2].default_value = metallic
            link(tex.outputs['Alpha'],metal.inputs[0])
            link(metal.outputs[0],bs.inputs['Metallic'])
    return mat


panel = material('Anodized slate / ink',(.031,.045,.065),.55,.42,.046,face_art())
steel = material('Satin nickel',(.45,.47,.49),.94,.24,.013)
chrome = material('Polished steel',(.63,.66,.69),.97,.15)
black = material('Black alloy',(.028,.033,.039),.77,.30,.008)
edge = material('Graphite cut edge',(.17,.185,.20),.88,.22)
cap = material('Spun aluminum',(.032,.036,.041),.79,.33,.031)
plastic = material('Insulator',(.006,.009,.012),0,.48)
void = material('Bore',(.001,.001,.002),0,.95)
label = material('Ceramic index',(.84,.88,.87),.02,.32)
button = material('Vermilion',(.85,.131,.048),.11,.32)
glass = material('TFT glass',(.001,.002,.004),.25,.15,art=screen_art(),lit=True)
sensor = material('Hex solder mask',(.012,.017,.024),.25,.43,.009)
via = material('Via annuli',(.22,.25,.28),.68,.28)
floor = material('Studio sweep',(.19,.217,.26),.06,.87,.02)


def xyz(x,y,z):
    return (x-W/2,H/2-y,z)


def finish(obj,mat,bevel=0):
    if mat:
        obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new('Machined edge','BEVEL')
        mod.width = bevel
        mod.segments = 3
        mod.harden_normals = True
        obj.modifiers.new('Flat faces','WEIGHTED_NORMAL')
    return obj


def box(name,x,y,z,w,h,d,mat,bevel=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=xyz(x,y,z))
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = (w,h,d)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return finish(obj,mat,bevel)


def mesh(name,vertices,faces,mat,smooth=False):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices,[],faces)
    data.update()
    obj = bpy.data.objects.new(name,data)
    scene.collection.objects.link(obj)
    if smooth:
        for f in data.polygons:
            f.use_smooth = True
    return finish(obj,mat)


def turned(name,x,y,profile,mat,n=96,rot=0,flute=0):
    # Follow an r,z contour from bottom to top on the outside, returning inside.
    verts,faces = [],[]
    for r,z in profile:
        for i in range(n):
            a = 2*pi*i/n+rot
            radius = r-(flute if i%2 else 0)
            verts.append(xyz(x+radius*cos(a),y-radius*sin(a),z))
    for j in range(len(profile)-1):
        for i in range(n):
            a,b = j*n+i,j*n+(i+1)%n
            faces.append((a,b,b+n,a+n))
    return mesh(name,verts,faces,mat,n>12 and not flute)


def disc(name,x,y,z,r,h,mat,bevel=0,n=96):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n,radius=r,depth=h,location=xyz(x,y,z+h/2))
    obj = bpy.context.object
    obj.name = name
    for f in obj.data.polygons:
        f.use_smooth = len(f.vertices)==4 and n>12
    return finish(obj,mat,bevel)


def subtract(obj,tool):
    mod = obj.modifiers.new('Mill','BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.solver = 'EXACT'
    mod.object = tool
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(tool,do_unlink=True)


plate = box('24 HP',W/2,H/2,-1.5,W,H,3,panel)
for ref,row in cuts.items():
    x,y = xy(ref)
    if row['cut_width']:
        subtract(plate,box('Opening',x,y,-1.5,float(row['cut_width']),float(row['cut_height']),6,None))
    else:
        subtract(plate,disc('Drill',x,y,-4,float(row['drill_dia'])/2,6,None,n=64))
        if row['front_bore_dia']:
            subtract(plate,disc('Recess',x,y,-float(row['front_bore_depth']),float(row['front_bore_dia'])/2,2,None))
finish(plate,None,.12)
box('Backdrop',W/2,H/2,-16,1200,1200,2,floor)
box('Carrier shadow',W/2,H/2,-13.8,118,108,1.6,plastic,.35)


def knob(x,y,r,theta=None):
    h = 13.9 if theta is not None else 15.3
    disc('Shaft',x,y,-3.5,3,6,black)
    if theta is not None:
        disc('M7 pot nut',x,y,0,5.56,1.55,steel,.14,6)
    disc('Base',x,y,1.7,r-.22,1.15,black,.12)
    turned('Straight knurl',x,y,[(r-.24,2.1),(r,2.38),(r,h-.52),(r-.21,h-.29)],black,
           152 if r==5 else 224,flute=.135)
    turned('Rim',x,y,[(r-.4,h-.55),(r-.035,h-.43),(r-.035,h-.34),(r-.27,h-.09),(r-.52,h-.09)],edge)
    disc('Crown',x,y,h-.44,r-.32,.44,cap,.095)
    for d in [.53,.64]:
        turned('Turned groove',x,y,[(r-d,h+.003),(r-d-.03,h+.014),(r-d-.062,h+.003)],black)
    if theta is not None and not rack_path:
        a = math.radians(theta)
        mark = box('Pointer',x+3.14*sin(a),y-3.14*cos(a),h+.036,.56,3.44,.065,label,.028)
        mark.rotation_euler.z = -a
    else:
        for i in range(4):
            d = 1.06+i*.13
            turned('Encoder bead',x,y,[(r-d,h+.003),(r-d-.05,h+.028),(r-d-.1,h+.003)],edge)


def jack(x,y,i):
    # 1 mm counterbore, thin M6 nut, annular threaded barrel and dark contact cavity.
    nut = turned('Socket nut',x,y,[(5.65,-.99),(5.65,.96),(3.05,.96),(3.05,-.99),(5.65,-.99)],steel,6,i*1.91)
    finish(nut,None,.21)
    turned('Bushing',x,y,[(2.94,-1.2),(2.94,1.34),(2.78,1.5),(2.04,1.5),(1.8,1.25),(1.8,-1.5)],chrome)
    for z in (1.02,1.21):
        turned('Thread',x,y,[(2.94,z-.06),(3.0,z),(2.94,z+.06)],steel)
    turned('Jack sleeve',x,y,[(1.799,1.2),(1.775,1.14),(1.775,-5)],plastic)
    disc('Socket interior',x,y,-5,1.82,.1,void)


for ref in cuts:
    x,y = xy(ref)
    if ref.startswith('J_'):
        jack(x,y,list(cuts).index(ref))
    elif ref.startswith('VR'):
        knob(x,y,5,[-83,-31,52,12,73,-50,35,-9][int(ref[2:])-1])
    elif ref.startswith('RAIL'):
        disc('Rail washer',x,y,0,2.78,.3,black,.075)
        turned('Cap screw',x,y,[(2.55,.28),(2.55,.49),(2.39,.73),(2.03,.997),(1.58,1.1),(1.27,1.1)],steel)
        turned('Socket',x,y,[(1.5,1.09),(1.23,1.09),(1.23,.38)],steel,6,x+y)
        disc('Hex recess',x,y,.36,1.35,.025,void)
    elif ref=='ENC1':
        knob(x,y,8)
    elif ref=='SW1':
        disc('Switch body',x,y,-8,3.3,7,plastic)
        disc('Function',x,y,-2,1.85,2.5,button,.25)
    elif ref=='J9':
        box('Display bezel',x,y,-5,29,29,1.6,plastic,.16)
        box('240 x 240',x,y,-4.14,23.4,23.4,.16,void if rack_path else glass,.065)

# Rev C outline: 2.54 mm corner radii and the characteristic field of small vias.
x,y = xy('HEX_RELIEF')
x -= 2.25
border = []
for i in range(6):
    a = pi/2+i*pi/3
    for j in range(13):
        b = a-pi/6+j*pi/36
        border.append((x+23.91*cos(a)+2.54*cos(b),y-23.91*sin(a)-2.54*sin(b)))
n = len(border)
verts = [xyz(a,b,z) for z in (.13,.93) for a,b in border]
faces = [list(reversed(range(n))),list(range(n,2*n))]
faces.extend((i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n))
finish(mesh('Trill Hex',verts,faces,sensor),None,.065)
for i in range(-7,8):
    for j in range(-8,9):
        dx,dy = 3.08*i,3.08*j
        if abs(dx)/2+abs(dy)*.866>21.9:
            continue
        disc('Annulus',x+dx,y+dy,.931,.175,.009,via,n=12)
        disc('Via',x+dx,y+dy,.941,.088,.008,void,n=12)


def aim(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()


def light(pos,w,h,energy,tint):
    bpy.ops.object.light_add(type='AREA',location=pos)
    lamp=bpy.context.object
    lamp.data.shape = 'RECTANGLE'
    lamp.data.size, lamp.data.size_y = w,h
    lamp.data.energy = energy*2.95
    lamp.data.color = tint
    aim(lamp,(0,0,1))


light((-93,93,140),71,110,28600,(1,.966,.91))
light((120,15,71),31,144,11200,(.81,.89,1))
light((-112,-45,26),22,115,12700,(.61,.81,1))
light((10,-139,103),119,16,6500,(1,.89,.79))
light((-79,33,165),76,207,27000,(.94,.97,1))
light((83,-38,152),34,184,9500,(.86,.90,1))
bpy.ops.object.camera_add(location=(145,85,330) if angle else (0,0,399))
cam = bpy.context.object
cam.data.lens = 77 if angle else 101
cam.data.clip_end = 1800
aim(cam,(0,0,3))
if angle:
    z = (cam.location-Vector((0,0,3))).normalized()
    x = Vector((0,1,0)).cross(z).normalized()
    cam.rotation_euler = (Matrix([x,z.cross(x),z]).transposed() @ Matrix.Rotation(.135,3,'Z')).to_euler()
if rack_path:
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = H
scene.camera = cam
scene.render.filepath = str(rack_path or OUT / ('faceplate-angle.png' if angle else 'faceplate-front.png'))
bpy.ops.render.render(write_still=True)
