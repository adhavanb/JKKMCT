import * as THREE from 'three';

(() => {
  const canvas = document.getElementById('ambient-3d-canvas');
  if (!canvas) return;
  const host = canvas.parentElement;
  if (!host) return;

  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    canvas.style.display = 'none';
    return;
  }

  const root = getComputedStyle(document.documentElement);
  const navy = root.getPropertyValue('--navy-900').trim() || '#1F2A44';
  const gold = root.getPropertyValue('--gold').trim() || '#F59E0B';
  const mist = root.getPropertyValue('--mist').trim() || '#E8F0FE';

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'low-power' });
  } catch (_) {
    canvas.style.display = 'none';
    return;
  }

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(host.clientWidth, Math.max(1, host.clientHeight), false);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(42, host.clientWidth / Math.max(1, host.clientHeight), 0.1, 50);
  camera.position.set(0, 0, 5.2);

  scene.add(new THREE.HemisphereLight(mist, navy, 1.4));
  const key = new THREE.DirectionalLight(0xffffff, 1.8);
  key.position.set(3, 4, 4);
  scene.add(key);
  const rim = new THREE.DirectionalLight(gold, 2.0);
  rim.position.set(-4, -2, -2);
  scene.add(rim);

  const group = new THREE.Group();
  scene.add(group);

  const prism = new THREE.Mesh(
    new THREE.OctahedronGeometry(1.1, 0),
    new THREE.MeshPhysicalMaterial({
      color: new THREE.Color(mist),
      roughness: 0.15,
      metalness: 0.1,
      clearcoat: 1.0,
      transparent: true,
      opacity: 0.85,
    })
  );
  group.add(prism);

  const wire = new THREE.LineSegments(
    new THREE.EdgesGeometry(new THREE.IcosahedronGeometry(1.55, 0)),
    new THREE.LineBasicMaterial({ color: new THREE.Color(gold), transparent: true, opacity: 0.75 })
  );
  group.add(wire);

  let orbitA = null;
  let orbitB = null;
  if (host.clientWidth >= 260) {
    orbitA = new THREE.Mesh(
      new THREE.TorusGeometry(1.7, 0.006, 6, 128),
      new THREE.MeshBasicMaterial({ color: new THREE.Color(gold), transparent: true, opacity: 0.34 })
    );
    orbitA.rotation.x = Math.PI * 0.46;
    orbitA.rotation.y = 0.24;
    group.add(orbitA);

    orbitB = new THREE.Mesh(
      new THREE.TorusGeometry(1.98, 0.008, 6, 128),
      new THREE.MeshBasicMaterial({ color: new THREE.Color(mist), transparent: true, opacity: 0.2 })
    );
    orbitB.rotation.x = Math.PI * 0.62;
    orbitB.rotation.z = 0.4;
    group.add(orbitB);
  }

  let rafId = null;
  let visible = true;
  const clock = new THREE.Clock();

  const tick = () => {
    if (!visible) {
      rafId = null;
      return;
    }
    const t = clock.getElapsedTime();
    prism.rotation.y = t * 0.35;
    prism.rotation.x = Math.sin(t * 0.4) * 0.2;
    wire.rotation.y = -t * 0.22;
    if (orbitA) orbitA.rotation.z = t * 0.14;
    if (orbitB) orbitB.rotation.z = 0.4 - t * 0.09;
    group.position.y = Math.sin(t * 0.55) * 0.06;
    renderer.render(scene, camera);
    rafId = requestAnimationFrame(tick);
  };

  new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      visible = entry.isIntersecting;
      if (visible && !rafId) {
        clock.getDelta();
        rafId = requestAnimationFrame(tick);
      }
    });
  }, { threshold: 0.05 }).observe(host);

  window.addEventListener('resize', () => {
    const w = host.clientWidth;
    const h = Math.max(1, host.clientHeight);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h, false);
  });

  rafId = requestAnimationFrame(tick);
})();
