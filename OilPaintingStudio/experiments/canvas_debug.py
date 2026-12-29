import numpy as np
from experiments.canvas3d_controlled import controlled_setup
from oilpainting_studio.canvas3d.rasterize import _pixel_coordinates
from oilpainting_studio.canvas3d.refinement import stroke_coherence_loss

pipe = controlled_setup()
for obj in pipe.scene.objects:
    print(obj.label)
    xy, d = _pixel_coordinates(obj.vertices, pipe.source_camera)
    rounded = np.rint(xy).astype(int)
    for k in range(len(xy)):
        x,y=rounded[k]
        print(k, 'uv', obj.source_uv[k], 'confidence', obj.source_confidence[k], 'xyz', obj.vertices[k], 'px',xy[k], 'sourceid',pipe.source.object_id[y,x], 'depths',d[k],pipe.source.depth[y,x])
print('hinge diagnostics')
p=np.array([[0.,0.,0.],[1.,0.,0.]])
c=np.array([[0.0],[0.1]])
l,g=stroke_coherence_loss(c,p,np.array([1,2]),margin=.05)
for eps in (1e-6,1e-4):
    c0=c.copy();c0[0,0]+=eps
    c1=c.copy();c1[0,0]-=eps
    lp,_=stroke_coherence_loss(c0,p,np.array([1,2]),margin=.05)
    lm,_=stroke_coherence_loss(c1,p,np.array([1,2]),margin=.05)
    print(lp,lm,'num',(lp-lm)/(2*eps),'gradient',g)
