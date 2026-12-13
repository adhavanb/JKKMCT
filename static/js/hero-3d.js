import * as THREE from 'three';

(() => {
  const canvas = document.getElementById('hero-3d-canvas');
  const heroSection = document.getElementById('section-hero');
  if (!canvas || !heroSection) return;

  const prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const isLowPowerMobile = window.innerWidth < 480 && (navigator.hardwareConcurrency || 4) <= 2;
  if (prefersReduced || isLowPowerMobile) {
    canvas.style.display = 'none';
    return;
  }

  // Sync brand tokens from static/css/tokens.css
  const rootStyles = getComputedStyle(document.documentElement);
  const readToken = (name, fallback) => rootStyles.getPropertyValue(name).trim() || fallback;
  const navyHex = readToken('--navy-900', '#1F2A44');
  const goldHex = readToken('--gold', '#F59E0B');
  const mistHex = readToken('--mist', '#E8F0FE');

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'high-performance' });
  } catch (_) {
    canvas.style.display = 'none';
    return;
  }

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(heroSection.clientWidth, heroSection.clientHeight, false);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.1;

  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(navyHex, 0.045);

  const camera = new THREE.PerspectiveCamera(45, heroSection.clientWidth / Math.max(1, heroSection.clientHeight), 0.1, 100);
  camera.position.set(0, 0.2, 7.2);

  // Lighting tuned to Education & Coaching palette
  scene.add(new THREE.HemisphereLight(mistHex, navyHex, 1.35));
  const keyLight = new THREE.DirectionalLight(0xffffff, 2.2);
  keyLight.position.set(4, 5, 6);
  scene.add(keyLight);

  const rimLight = new THREE.DirectionalLight(goldHex, 2.4);
  rimLight.position.set(-5, -2, -3);
  scene.add(rimLight);

  // Sculptural Architectural Lattice + Crystalline Prism Centerpiece
  const centerpiece = new THREE.Group();
  scene.add(centerpiece);

  const coreGeo = new THREE.OctahedronGeometry(1.35, 0);
  const coreMat = new THREE.MeshPhysicalMaterial({
    color: new THREE.Color(mistHex),
    roughness: 0.12,
    metalness: 0.1,
    transmission: 0.55,
    thickness: 0.8,
    clearcoat: 1.0,
    clearcoatRoughness: 0.08,
    transparent: true,
    opacity: 0.9,
  });
  const corePrism = new THREE.Mesh(coreGeo, coreMat);
  centerpiece.add(corePrism);

  const latticeMat = new THREE.LineBasicMaterial({
    color: new THREE.Color(goldHex),
    transparent: true,
    opacity: 0.72,
  });
  const wirePrism = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.IcosahedronGeometry(1.85, 0)), latticeMat);
  centerpiece.add(wirePrism);

  const ringMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color(goldHex),
    metalness: 0.78,
    roughness: 0.22,
  });
  const ring1 = new THREE.Mesh(new THREE.TorusGeometry(2.35, 0.028, 16, 96), ringMat);
  ring1.rotation.x = Math.PI * 0.36;
  centerpiece.add(ring1);

  const ring2 = new THREE.Mesh(
    new THREE.TorusGeometry(2.75, 0.022, 16, 96),
    new THREE.MeshStandardMaterial({ color: new THREE.Color(mistHex), metalness: 0.5, roughness: 0.3 })
  );
  ring2.rotation.y = Math.PI * 0.28;
  ring2.rotation.x = -Math.PI * 0.22;
  centerpiece.add(ring2);

  // Subtle floating architectural nodes
  const nodeGeo = new THREE.SphereGeometry(0.06, 12, 12);
  for (let i = 0; i < 18; i++) {
    const node = new THREE.Mesh(nodeGeo, ringMat);
    const phi = Math.acos(1 - (2 * (i + 0.5)) / 18);
    const theta = Math.PI * (1 + Math.sqrt(5)) * i;
    const r = 3.1;
    node.position.set(r * Math.sin(phi) * Math.cos(theta), r * Math.cos(phi), r * Math.sin(phi) * Math.sin(theta));
    centerpiece.add(node);
  }

  // Mouse-tracking parallax
  let targetX = 0;
  let targetY = 0;
  heroSection.addEventListener('pointermove', (e) => {
    const rect = heroSection.getBoundingClientRect();
    targetX = ((e.clientX - rect.left) / rect.width - 0.5) * 0.7;
    targetY = ((e.clientY - rect.top) / rect.height - 0.5) * 0.5;
  });

  // GSAP ScrollTrigger camera depth motion
  if (window.gsap && window.ScrollTrigger) {
    window.gsap.registerPlugin(window.ScrollTrigger);
    window.gsap.to(camera.position, {
      z: 9.4,
      y: -0.6,
      ease: 'none',
      scrollTrigger: {
        trigger: heroSection,
        start: 'top top',
        end: 'bottom top',
        scrub: true,
      },
    });
  }

  // Resize handler
  const onResize = () => {
    const w = heroSection.clientWidth;
    const h = Math.max(1, heroSection.clientHeight);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h, false);
  };
  window.addEventListener('resize', onResize);

  // Off-screen RAF pausing via IntersectionObserver
  let rafId = null;
  let isVisible = true;
  const clock = new THREE.Clock();

  const renderFrame = () => {
    if (!isVisible) {
      rafId = null;
      return;
    }
    const t = clock.getElapsedTime();
    corePrism.rotation.y = t * 0.25;
    corePrism.rotation.x = Math.sin(t * 0.35) * 0.15;
    wirePrism.rotation.y = -t * 0.16;
    ring1.rotation.z = t * 0.14;
    ring2.rotation.z = -t * 0.11;

    centerpiece.rotation.y += (targetX - centerpiece.rotation.y) * 0.05;
    centerpiece.rotation.x += (targetY - centerpiece.rotation.x) * 0.05;

    renderer.render(scene, camera);
    rafId = requestAnimationFrame(renderFrame);
  };

  const io = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      isVisible = entry.isIntersecting;
      if (isVisible && !rafId) {
        clock.getDelta();
        rafId = requestAnimationFrame(renderFrame);
      }
    });
  }, { threshold: 0.05 });
  io.observe(heroSection);

  rafId = requestAnimationFrame(renderFrame);
})();
