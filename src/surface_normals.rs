//! Render-only surfaces reconstructed from the source Triangle/Capsule figures and
//! the interpolated original-depth physics pose. Collision geometry is unchanged.
use bevy::prelude::*;

#[derive(Default)]
pub(crate) struct Surface {
    pub positions: Vec<[f32;3]>,
    pub normals: Vec<[f32;3]>,
}
impl Surface {
    fn triangle(&mut self, p:[Vec3;3], n:[Vec3;3]) {
        if p.iter().all(|v|v.is_finite()) && n.iter().all(|v|v.is_finite()) {
            self.positions.extend(p.map(|v|v.to_array()));
            self.normals.extend(n.map(|v|v.normalize_or_zero().to_array()));
        }
    }
    /// Area-weighted smooth normals per source node, with separate front/back
    /// winding groups and a crease threshold. This is not a recovered Unity normal generator.
    pub fn triangles(&mut self, vertices:&[Option<Vec3>], faces:&[[usize;3]]) {
        let mut adjacency=vec![Vec::<Vec3>::new();vertices.len()];
        let mut valid=Vec::with_capacity(faces.len());
        for &[a,b,c] in faces {
            let (Some(p),Some(q),Some(r))=(vertices[a],vertices[b],vertices[c]) else {continue};
            let area=(q-p).cross(r-p);
            if !area.is_finite() || area.length_squared()<1e-10 {continue;}
            for i in [a,b,c] {adjacency[i].push(area);}
            valid.push(([a,b,c],[p,q,r],area));
        }
        for (ids,p,area) in valid {
            let face=area.normalize();
            let sign=if face.z<0. {-1.} else {1.};
            let n=ids.map(|i| {
                let sum=adjacency[i].iter().filter(|v|v.normalize().dot(face)>=0.5).copied().sum::<Vec3>();
                let n=sum.normalize_or_zero();
                if n.length_squared()>0.5 {n*sign} else {face*sign}
            });
            self.triangle(p,n);
        }
    }
    /// Tapered cylinder with spherical hemispheres. Original endpoint margins and
    /// radii are retained; ring tessellation and seam normals are reconstructed.
    pub fn capsule(&mut self,p:Vec3,q:Vec3,r0:f32,r1:f32) {
        if !p.is_finite()||!q.is_finite()||!r0.is_finite()||!r1.is_finite()||r0<0.||r1<0.||r0.max(r1)<1e-5 {return;}
        let d=q-p;let length=d.length();
        let (p,q,r0,r1,axis)=if length<1e-5 {(p,p,r0.max(r1),r0.max(r1),Vec3::Y)} else {(p,q,r0,r1,d/length)};
        let reference=if axis.z.abs()<0.9 {Vec3::Z} else {Vec3::X};
        let u=axis.cross(reference).normalize();let v=axis.cross(u);
        const STEPS:usize=12;
        const BANDS:usize=3;
        let ring=|center:Vec3,r:f32,latitude:f32,i:usize| {
            let angle=i as f32*std::f32::consts::TAU/STEPS as f32;
            let radial=u*angle.cos()+v*angle.sin();
            let n=radial*latitude.cos()+axis*latitude.sin();(center+n*r,n)
        };
        let mut quad=|a:(Vec3,Vec3),b:(Vec3,Vec3),c:(Vec3,Vec3),d:(Vec3,Vec3)| {
            self.triangle([a.0,b.0,c.0],[a.1,b.1,c.1]);self.triangle([a.0,c.0,d.0],[a.1,c.1,d.1]);
        };
        for i in 0..STEPS {
            let j=(i+1)%STEPS;
            if length>=1e-5 {
                let side=|center:Vec3,r:f32,k:usize|{let (pos,radial)=ring(center,r,0.,k);(pos,(radial-axis*((r1-r0)/length)).normalize_or_zero())};
                quad(side(p,r0,i),side(p,r0,j),side(q,r1,j),side(q,r1,i));
            }
            for band in 0..BANDS {
                let lo=band as f32*std::f32::consts::FRAC_PI_2/BANDS as f32;
                let hi=(band+1) as f32*std::f32::consts::FRAC_PI_2/BANDS as f32;
                quad(ring(p,r0,-hi,i),ring(p,r0,-hi,j),ring(p,r0,-lo,j),ring(p,r0,-lo,i));
                quad(ring(q,r1,lo,i),ring(q,r1,lo,j),ring(q,r1,hi,j),ring(q,r1,hi,i));
            }
        }
    }
    /// Keep actor/arena draw layers intact while providing intra-actor depth.
    /// Normals were calculated BEFORE compression, not from flattened geometry.
    pub fn compress_depth(&mut self) {
        let span=self.positions.iter().map(|p|p[2].abs()).fold(1.0_f32,f32::max);
        for p in &mut self.positions {p[2]=p[2]/span*0.08;}
    }
}
#[cfg(test)]mod tests {
    use super::*;
    #[test]fn sloped_triangle_and_reverse_winding(){
        let v=[Some(Vec3::ZERO),Some(Vec3::X),Some(Vec3::new(0.,1.,1.))];
        let mut s=Surface::default();s.triangles(&v,&[[0,1,2],[0,2,1]]);
        assert_eq!(s.positions.len(),6);
        for n in s.normals {let n=Vec3::from_array(n);assert!((n.length()-1.).abs()<1e-5);assert!(n.z>0.7&&n.y< -0.7);}
    }
    #[test]fn capsule_finite_and_depth_bounded(){
        for q in [Vec3::ZERO,Vec3::Z*5.,Vec3::new(3.,4.,5.)] {
            let mut s=Surface::default();s.capsule(Vec3::ZERO,q,2.,1.);
            assert!(!s.positions.is_empty());assert_eq!(s.positions.len(),s.normals.len());
            assert!(s.normals.iter().all(|n|(Vec3::from_array(*n).length()-1.).abs()<1e-5));
            let n=s.normals.clone();s.compress_depth();assert_eq!(s.normals,n);assert!(s.positions.iter().all(|p|p[2].abs()<=0.080001));
        }
    }
    #[test]fn degenerate_faces_are_ignored(){let mut s=Surface::default();s.triangles(&[Some(Vec3::ZERO);3],&[[0,1,2]]);assert!(s.positions.is_empty());}
}
