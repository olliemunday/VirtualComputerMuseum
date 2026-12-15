// A sheet of typed paper lying flat on a desk: instructions for a machine, as its operator would have left them.
// Plain text on a canvas texture; a flat plane, so it reads from above and costs one draw call.
import * as THREE from 'three';

/**
 * Lines of typed text on a sheet lying on the XZ plane, text running along +x, top towards -z: a letter sheet
 * (0.216 x 0.279 m) unless `size` (width, depth in m) says otherwise, e.g. a slip.
 */
export function createDeskPaper(lines: string[], anisotropy: number, size?: [number, number]): THREE.Mesh {
  // A letter sheet keeps typewriter-sized type; a slip's few lines grow to fill it.
  const maxLead = size ? 80 : 46;
  size ??= [0.216, 0.279];
  const [sw, sd] = size;
  const W = 1024, H = Math.round(W * sd / sw), c = document.createElement('canvas');
  c.width = W; c.height = H;
  const g = c.getContext('2d')!;
  g.fillStyle = '#fffdf6';
  g.fillRect(0, 0, W, H);
  // Faint age: a darker edge.
  const edge = g.createRadialGradient(W / 2, H / 2, H * 0.35, W / 2, H / 2, H * 0.78);
  edge.addColorStop(0, 'rgba(120,95,50,0)');
  edge.addColorStop(1, 'rgba(120,95,50,0.16)');
  g.fillStyle = edge;
  g.fillRect(0, 0, W, H);
  g.fillStyle = '#2a2824';
  g.textBaseline = 'top';
  // Fit the sheet, 90 px margins: the lines' count sets the leading, the longest line may shrink the type.
  const longest = Math.max(1, ...lines.map((l) => l.replace(/^# /, '').length));
  const lead = Math.min(maxLead, (H - 180) / lines.length), px = Math.round(Math.min(lead * 0.74, (W - 160) / (longest * 0.6)));
  g.font = `${px}px "Courier New", Courier, monospace`;
  let y = 90;  // (first baseline; bottom margin is the same)
  for (const line of lines) {
    if (line.startsWith('# ')) { g.font = `bold ${px}px "Courier New", Courier, monospace`; g.fillText(line.slice(2), 80, y); g.font = `${px}px "Courier New", Courier, monospace`; }
    else g.fillText(line, 80, y);
    y += lead;
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = anisotropy;
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(sw, sd).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ map: tex, roughness: 0.95, metalness: 0 }));
  // A soft dark edge under the sheet, so pale paper reads against a pale table.
  const shadow = new THREE.Mesh(new THREE.PlaneGeometry(sw + 0.01, sd + 0.01).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.22, depthWrite: false }));
  shadow.position.y = -0.0008;
  mesh.add(shadow);
  mesh.name = 'DeskPaper';
  mesh.castShadow = false;
  mesh.receiveShadow = true;
  return mesh;
}
