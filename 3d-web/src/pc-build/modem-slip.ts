// The slip of paper beside a custom PC with a modem: how to dial the museum ISP (phone.ts) from Windows 95. It lies
// on the table in front of the tower, comes with the modem card and goes with it.
import * as THREE from 'three';
import type { Build } from './types';
import { findPart } from './types';
import { createDeskPaper } from '../desk-paper';
import { ISP_NUMBER } from './phone';
import { nativeStore } from '../vm/native';

const SLIP_NAME = 'ModemSlip';
const SIZE: [number, number] = [0.15, 0.13];

/** The slip's lines, or null for a PC without a modem. */
export function modemSlipLines(build: Build): string[] | null {
  const modem = findPart('modem', build.modem);
  if (!modem) return null;
  return [
    '# DIAL-UP INTERNET',
    '',
    `Number:    ${ISP_NUMBER}`,
    'User name: anything',
    'Password:  anything',
    '',
    `Modem: Standard 28800 bps, COM${modem.com}`,
    ...(nativeStore() ? [] : ['', '(Works in the desktop app.)']),
  ];
}

/** Puts, retypes or removes the slip on the PC's tower model. */
export function syncModemSlip(tower: THREE.Object3D, build: Build, anisotropy: number) {
  const lines = modemSlipLines(build);
  const old = tower.getObjectByName(SLIP_NAME) as THREE.Mesh | undefined;
  const key = lines?.join('\n') ?? '';
  if (old && old.userData.text === key) return;
  if (old) {
    old.removeFromParent();
    old.traverse((o) => {
      const m = o as THREE.Mesh;
      if (!m.isMesh) return;
      m.geometry.dispose();
      const mat = m.material as THREE.MeshStandardMaterial;
      mat.map?.dispose();
      mat.dispose();
    });
  }
  if (!lines) return;
  // The tower's footprint in its own frame (it may already be turned for the open cover).
  tower.updateWorldMatrix(true, true);
  const box = new THREE.Box3().setFromObject(tower);
  const corners = [box.min, box.max].flatMap((a) => [box.min, box.max].map((b) => new THREE.Vector3(a.x, box.min.y, b.z)));
  const local = new THREE.Box3().setFromPoints(corners.map((p) => tower.worldToLocal(p.clone())));
  const slip = createDeskPaper(lines, anisotropy, SIZE);
  slip.name = SLIP_NAME;
  slip.userData.text = key;
  slip.position.set((local.min.x + local.max.x) / 2 + 0.03, local.min.y + 0.0015, local.max.z + SIZE[1] * 0.5 + 0.05);
  slip.rotation.y = -0.12;
  tower.add(slip);
}
