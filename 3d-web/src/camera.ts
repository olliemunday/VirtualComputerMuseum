import * as THREE from 'three';

export interface View { position: THREE.Vector3; target: THREE.Vector3 }

/**
 * View of the screen, distance chosen so the whole machine fits. `elevation` raises the camera
 * (rise per unit of distance); `pullBack` scales the distance (1 = machine fills the view).
 * `also` (e.g. the keyboard and mouse) is brought into view as well: the view is centred lower,
 * between the screen and the desk in front of it.
 */
export function computeView(screen: THREE.Object3D, model: THREE.Object3D, camera: THREE.PerspectiveCamera, extraUp = 0,
  screenNormal: [number, number, number] = [0, 0, 1], elevation = 0.08, pullBack = 1, also?: THREE.Object3D | null): View {
  model.updateMatrixWorld(true);
  const sBox = new THREE.Box3().setFromObject(screen);
  const C = sBox.getCenter(new THREE.Vector3());
  const N = new THREE.Vector3(...screenNormal).transformDirection(screen.matrixWorld); // the way the screen faces

  const mBox = new THREE.Box3().setFromObject(model);
  mBox.max.y += extraUp; // leave room for the display's upward travel
  const mCenter = mBox.getCenter(new THREE.Vector3());
  const mSize = mBox.getSize(new THREE.Vector3());

  const dir = N.clone().applyAxisAngle(new THREE.Vector3(0, 1, 0), 0);  // straight on; orbit controls handle the rest
  dir.y += elevation;
  dir.normalize();

  const target = C.clone().lerp(mCenter, 0.35);
  target.y = mCenter.y;   // the whole machine, base to display top, centred vertically
  let radius = mSize.length() / 2;

  if (also) {
    // Centre on the machine and what is in front of it together, a little towards the screen,
    // and fit a bit more than the machine alone (not all of it: the screen should still dominate).
    const all = new THREE.Box3().setFromObject(also).union(mBox);
    const aCenter = all.getCenter(new THREE.Vector3());
    target.x = THREE.MathUtils.lerp(target.x, aCenter.x, 0.75);
    target.z = THREE.MathUtils.lerp(target.z, aCenter.z, 0.75);
    target.y = mCenter.y - mSize.y * 0.22;   // lower: less above the display, more desk below
    radius = THREE.MathUtils.lerp(radius, all.getSize(new THREE.Vector3()).length() / 2, 0.45);
  }

  // Fit the bounding sphere, with ~10% margin, in both axes.
  const vFov = THREE.MathUtils.degToRad(camera.fov);
  const hFov = 2 * Math.atan(Math.tan(vFov / 2) * camera.aspect);
  const distance = (radius * 1.1) / Math.sin(Math.min(vFov, hFov) / 2) * 0.8 * pullBack; // sphere fit is conservative; tighten so the screen dominates

  return { position: target.clone().addScaledVector(dir, distance), target };
}

/**
 * View of a machine that has no screen: from the way it faces (`front`, in the model's own
 * coordinates), raised by `elevation`, far enough that the whole model (and `also`, e.g. its
 * monitor) fits.
 */
export function computeModelView(model: THREE.Object3D, camera: THREE.PerspectiveCamera,
  front: [number, number, number] = [0, 0, 1], elevation = 0.25, pullBack = 1, also?: THREE.Object3D | null): View {
  model.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(model);
  if (also) { also.updateMatrixWorld(true); box.union(new THREE.Box3().setFromObject(also)); }
  const target = box.getCenter(new THREE.Vector3());
  const dir = new THREE.Vector3(...front).transformDirection(model.matrixWorld);
  dir.y += elevation;
  dir.normalize();
  const vFov = THREE.MathUtils.degToRad(camera.fov);
  const hFov = 2 * Math.atan(Math.tan(vFov / 2) * camera.aspect);
  const radius = box.getSize(new THREE.Vector3()).length() / 2;
  const distance = (radius * 1.1) / Math.sin(Math.min(vFov, hFov) / 2) * 0.8 * pullBack;
  return { position: target.clone().addScaledVector(dir, distance), target };
}
