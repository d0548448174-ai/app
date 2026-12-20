import * as THREE from 'three';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import './style.css';

const names = [
  { name: 'בחור ישיבה', detail: 'כובע וחליפה' },
  { name: 'אברך', detail: 'זקן ומעיל' },
  { name: 'ילד', detail: 'כיפה ופאות' },
  { name: 'חסיד', detail: 'שטריימל וקפוטה' },
  { name: 'מבוגר', detail: 'זקן לבן' }
];
const laneX = [-2.35, 0, 2.35];
const host = document.getElementById('gameCanvas');
const frame = document.getElementById('gameFrame');
const $ = (id) => document.getElementById(id);
let selectedCharacter = 0;
let gameState = 'menu';
let score = 0;
let coins = 0;
let best = Number(localStorage.getItem('yeshivaRunBest') || 0);
let elapsed = 0;
let gameSpeed = 14;
let spawnTimer = 0;
let jumpHeight = 0;
let jumpVelocity = 0;
let slideTime = 0;
let lane = 1;
let targetLane = 1;
let soundEnabled = false;
let audioContext = null;
let toastTimer = null;
let lastHudUpdate = 0;
let player;
let chaser;
const obstacles = [];
const coinsInWorld = [];
const sleepers = [];
const scenery = [];

$('bestTop').textContent = best;

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x91c7e8);
scene.fog = new THREE.Fog(0x91c7e8, 38, 108);

const camera = new THREE.PerspectiveCamera(58, 1, 0.1, 130);
camera.position.set(0, 6.4, 11.8);
camera.lookAt(0, 1.0, -13);

const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.8));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.1;
host.appendChild(renderer.domElement);

scene.add(new THREE.HemisphereLight(0xeaf7ff, 0x56604e, 2.0));
const sun = new THREE.DirectionalLight(0xfff0d7, 2.1);
sun.position.set(-8, 15, 8);
scene.add(sun);

function material(color, roughness = 0.8, metalness = 0) {
  return new THREE.MeshStandardMaterial({ color, roughness, metalness });
}
function makeBox(parent, x, y, z, w, h, d, color, opts = {}) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), opts.material || material(color, opts.roughness, opts.metalness));
  mesh.position.set(x, y, z);
  if (opts.cast !== false) mesh.castShadow = true;
  mesh.receiveShadow = true;
  parent.add(mesh);
  return mesh;
}
function makeSphere(parent, x, y, z, sx, sy, sz, color, detail = 16) {
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(1, detail, Math.max(8, Math.floor(detail * 0.7))), material(color));
  mesh.position.set(x, y, z);
  mesh.scale.set(sx, sy, sz);
  parent.add(mesh);
  return mesh;
}
function makeCylinder(parent, x, y, z, rt, rb, h, color, segments = 12) {
  const mesh = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, segments), material(color));
  mesh.position.set(x, y, z);
  parent.add(mesh);
  return mesh;
}
function makePerson(index, uniform = false) {
  const root = new THREE.Group();
  root.name = 'דמות ' + (index + 1) + ' — ' + names[index].name;
  const outfit = [
    { coat: 0x171d2b, shirt: 0xf2f2ed, pants: 0x171b25, skin: 0xd9a17a, hair: 0x171515, beard: 0x25201e, hat: 0x101319 },
    { coat: 0x171a22, shirt: 0xe8e8e2, pants: 0x171a22, skin: 0xd7a17e, hair: 0x201915, beard: 0x342a24, hat: 0x101319 },
    { coat: 0x203b5d, shirt: 0xf6f4ed, pants: 0x202b3b, skin: 0xe2ae86, hair: 0x251c18, beard: 0x29221e, hat: 0x171c29 },
    { coat: 0x191b20, shirt: 0xf1f0e9, pants: 0x191b20, skin: 0xd6a17d, hair: 0x201914, beard: 0x302722, hat: 0x19140f },
    { coat: 0x292c36, shirt: 0xe9e8e2, pants: 0x20232b, skin: 0xd4a17d, hair: 0xbdb5a7, beard: 0xe4e0d7, hat: 0x191b21 }
  ][index];
  const coatColor = uniform ? 0x17416e : outfit.coat;
  const face = material(outfit.skin);
  const coat = material(coatColor);
  const dark = material(outfit.pants);
  const white = material(outfit.shirt);
  const hair = material(outfit.hair);
  const beard = material(outfit.beard);
  const shoe = material(0x11151c);
  const gold = material(0xc99b4e, 0.45, 0.35);
  const body = new THREE.Group();
  root.add(body);

  // Shoes and animated legs.
  const legL = new THREE.Group();
  const legR = new THREE.Group();
  legL.position.set(-0.19, 0.56, 0);
  legR.position.set(0.19, 0.56, 0);
  body.add(legL, legR);
  makeBox(legL, 0, -0.25, 0, 0.22, 0.62, 0.25, outfit.pants, { material: dark });
  makeBox(legR, 0, -0.25, 0, 0.22, 0.62, 0.25, outfit.pants, { material: dark });
  makeBox(legL, 0, -0.53, 0.1, 0.28, 0.14, 0.42, 0x11151c, { material: shoe });
  makeBox(legR, 0, -0.53, 0.1, 0.28, 0.14, 0.42, 0x11151c, { material: shoe });

  // Jacket / bekishe.
  makeCylinder(body, 0, 1.12, 0, index === 2 ? 0.39 : 0.46, index === 3 ? 0.57 : 0.49, index === 3 ? 1.18 : 1.02, coatColor, 10);
  makeBox(body, 0, 1.15, 0.37, 0.24, 0.65, 0.035, outfit.shirt, { material: white });
  if (index === 2) makeBox(body, 0, 1.13, 0.4, 0.58, 0.72, 0.07, 0x244f73);
  if (index === 3) makeBox(body, 0, 0.88, 0.23, 0.08, 0.7, 0.035, 0xc7b18a);
  if (index === 1 || index === 4) {
    makeBox(body, -0.12, 1.15, 0.39, 0.025, 0.78, 0.025, 0x55545a);
    makeBox(body, 0.12, 1.15, 0.39, 0.025, 0.78, 0.025, 0x55545a);
  }
  makeCylinder(body, 0, 1.65, 0, 0.13, 0.13, 0.17, outfit.skin, 12);

  // Animated arms.
  const armL = new THREE.Group();
  const armR = new THREE.Group();
  armL.position.set(-0.46, 1.5, 0);
  armR.position.set(0.46, 1.5, 0);
  body.add(armL, armR);
  makeBox(armL, 0, -0.26, 0, 0.22, 0.58, 0.25, coatColor, { material: coat });
  makeBox(armR, 0, -0.26, 0, 0.22, 0.58, 0.25, coatColor, { material: coat });
  makeSphere(armL, 0, -0.57, 0.02, 0.12, 0.13, 0.12, outfit.skin);
  makeSphere(armR, 0, -0.57, 0.02, 0.12, 0.13, 0.12, outfit.skin);

  // Head and face.
  makeSphere(body, 0, 1.98, 0.02, 0.34, 0.39, 0.31, outfit.skin, 18);
  makeSphere(body, 0, 2.27, 0.01, 0.33, 0.15, 0.31, outfit.hair, 16);
  makeSphere(body, -0.12, 2.02, 0.3, 0.035, 0.045, 0.028, 0x29211e, 10);
  makeSphere(body, 0.12, 2.02, 0.3, 0.035, 0.045, 0.028, 0x29211e, 10);
  makeSphere(body, 0, 1.91, 0.33, 0.045, 0.08, 0.045, 0xc88f6a, 10);
  makeBox(body, 0, 1.83, 0.32, 0.13, 0.018, 0.025, 0x784b43);
  makeSphere(body, -0.34, 1.98, 0.02, 0.09, 0.12, 0.07, outfit.skin);
  makeSphere(body, 0.34, 1.98, 0.02, 0.09, 0.12, 0.07, outfit.skin);

  // Payot on the side for the yeshiva / Hasidic characters.
  if (index !== 4 || !uniform) {
    for (const side of [-1, 1]) {
      makeCylinder(body, side * 0.31, 1.82, 0.045, 0.035, 0.045, 0.34, outfit.hair, 8);
      makeSphere(body, side * 0.32, 1.66, 0.06, 0.055, 0.055, 0.055, outfit.hair, 10);
    }
  }

  // Beard for the older and Hasidic characters.
  if ([1, 3, 4].includes(index)) {
    makeSphere(body, 0, 1.7, 0.25, 0.23, index === 4 ? 0.31 : 0.24, 0.18, outfit.beard, 14);
    makeSphere(body, -0.13, 1.76, 0.23, 0.12, 0.17, 0.12, outfit.beard, 12);
    makeSphere(body, 0.13, 1.76, 0.23, 0.12, 0.17, 0.12, outfit.beard, 12);
  }

  // Hats: fedora, kippah, or shtreimel.
  if (index === 2) {
    makeSphere(body, 0, 2.38, 0.015, 0.23, 0.09, 0.23, 0x263e64, 16);
  } else if (index === 3) {
    makeCylinder(body, 0, 2.43, 0, 0.4, 0.4, 0.13, 0x34271e, 16);
    makeCylinder(body, 0, 2.61, 0, 0.3, 0.32, 0.28, 0x201a16, 16);
    for (let a = 0; a < 12; a++) {
      const ang = a / 12 * Math.PI * 2;
      makeSphere(body, Math.cos(ang) * 0.31, 2.58, Math.sin(ang) * 0.31, 0.09, 0.09, 0.09, 0x4a392b, 10);
    }
  } else {
    makeCylinder(body, 0, 2.39, 0, 0.43, 0.43, 0.075, outfit.hat, 18);
    makeCylinder(body, 0, 2.53, 0, 0.3, 0.34, 0.25, outfit.hat, 14);
  }

  // A small station badge for the friendly runner's chaser.
  if (uniform) {
    makeBox(body, 0.17, 1.42, 0.39, 0.12, 0.13, 0.04, 0xf2c66a, { material: gold });
  }

  root.userData = { legL, legR, armL, armR, body, walkPhase: Math.random() * 4 };
  return root;
}

function createCoin() {
  const group = new THREE.Group();
  const coinMat = material(0xffd15b, 0.27, 0.65);
  const disc = new THREE.Mesh(new THREE.CylinderGeometry(0.25, 0.25, 0.075, 20), coinMat);
  disc.rotation.x = Math.PI / 2;
  group.add(disc);
  const center = new THREE.Mesh(new THREE.CircleGeometry(0.14, 16), material(0xfff0a0, 0.3, 0.25));
  center.position.z = 0.041;
  group.add(center);
  const halo = new THREE.Mesh(new THREE.TorusGeometry(0.29, 0.025, 6, 24), material(0xffe49a, 0.3, 0.35));
  group.add(halo);
  group.position.y = 1.35;
  return group;
}

function buildWorld() {
  const ground = new THREE.Mesh(new THREE.BoxGeometry(12, 0.35, 150), material(0x626e75));
  ground.position.set(0, -0.27, -43);
  scene.add(ground);
  const path = new THREE.Mesh(new THREE.BoxGeometry(8.8, 0.08, 150), material(0x8b8e87));
  path.position.set(0, -0.055, -43);
  scene.add(path);

  // Three parallel railway lanes.
  for (const x of laneX) {
    for (const dx of [-0.56, 0.56]) {
      makeBox(scene, x + dx, 0.08, -43, 0.11, 0.14, 150, 0x8e969a, { roughness: 0.36, metalness: 0.75 });
    }
  }
  for (let i = 0; i < 34; i++) {
    const tie = makeBox(scene, 0, 0.015, 5 - i * 3.35, 8.3, 0.11, 0.42, i % 2 ? 0x554b43 : 0x64564b);
    sleepers.push(tie);
  }

  // Distant platform edges and lights.
  makeBox(scene, -4.65, 0.22, -43, 0.18, 0.45, 150, 0xc4ad80);
  makeBox(scene, 4.65, 0.22, -43, 0.18, 0.45, 150, 0xc4ad80);
  for (let i = 0; i < 9; i++) {
    for (const side of [-1, 1]) {
      const z = -8 - i * 12;
      const group = new THREE.Group();
      group.position.set(side * (5.5 + (i % 2) * 0.4), 0, z);
      makeBox(group, 0, 1.7, 0, 1.1, 3.4 + (i % 3) * 0.7, 1.4, i % 2 ? 0xb5c6cd : 0xc8d4d6);
      makeBox(group, 0, 3.55, 0, 1.18, 0.18, 1.46, 0x596d7b);
      for (let w = 0; w < 2; w++) makeBox(group, (w - 0.5) * 0.42, 2.1, 0.72, 0.25, 0.55, 0.04, 0x527a96);
      scene.add(group);
      scenery.push(group);
    }
  }
}

buildWorld();

function disposeGroup(group) {
  if (!group) return;
  scene.remove(group);
  group.traverse((obj) => {
    if (obj.geometry) obj.geometry.dispose();
    if (obj.material) {
      if (Array.isArray(obj.material)) obj.material.forEach((m) => m.dispose());
      else obj.material.dispose();
    }
  });
}

function setPlayerModel(index) {
  if (player) disposeGroup(player);
  player = makePerson(index);
  player.position.set(0, 0, 0);
  player.scale.set(1, 1, 1);
  player.rotation.y = 0;
  scene.add(player);
}
setPlayerModel(selectedCharacter);
chaser = makePerson(1, true);
chaser.scale.setScalar(0.83);
chaser.position.set(0.25, 0, 3.2);
chaser.rotation.y = 0;
scene.add(chaser);

function renderCharacterOptions() {
  const list = $('characterList');
  list.innerHTML = names.map((item, index) => {
    const beard = [1, 3, 4].includes(index) ? '<i class="beard"></i>' : '';
    const hat = index === 2 ? '' : '<i class="hat"></i>';
    return '<button class="char-option ' + (index === selectedCharacter ? 'active' : '') + '" data-character="' + index + '">' +
      '<span class="mini-person">' + hat + '<i class="head"></i><i class="body"></i>' + beard + '</span>' +
      '<b>' + item.name + '</b><small>' + item.detail + '</small></button>';
  }).join('');
  list.querySelectorAll('[data-character]').forEach((button) => {
    button.addEventListener('click', () => {
      selectedCharacter = Number(button.dataset.character);
      renderCharacterOptions();
      setPlayerModel(selectedCharacter);
      toast('נבחרה הדמות: ' + names[selectedCharacter].name);
    });
  });
}
renderCharacterOptions();
$('hud').classList.add('hidden');
$('touchControls').style.display = 'none';

function addTrain(laneIndex, z) {
  const group = new THREE.Group();
  const blue = material(0x24658b, 0.55, 0.25);
  const body = new THREE.Mesh(new THREE.BoxGeometry(1.82, 2.45, 3.55), blue);
  body.position.y = 1.24;
  group.add(body);
  makeBox(group, 0, 2.48, -0.05, 1.84, 0.13, 3.5, 0x183d59);
  for (let row = 0; row < 2; row++) {
    for (let col = 0; col < 3; col++) {
      makeBox(group, -0.61 + col * 0.61, 1.72 - row * 0.72, 1.79, 0.42, 0.39, 0.035, 0x9fcedb);
    }
  }
  makeBox(group, 0, 0.26, 1.82, 0.4, 0.28, 0.06, 0xf3c96d);
  for (const side of [-1, 1]) makeBox(group, side * 0.82, 0.13, 0, 0.12, 0.12, 3.4, 0x1b2c39);
  group.position.set(laneX[laneIndex], 0, z);
  scene.add(group);
  obstacles.push({ group, lane: laneIndex, type: 'train', hit: false });
}
function addBarrier(laneIndex, z) {
  const group = new THREE.Group();
  makeBox(group, 0, 0.43, 0, 1.75, 0.62, 0.55, 0xd9a33c);
  makeBox(group, 0, 0.43, 0.29, 1.58, 0.13, 0.045, 0x392d2a);
  for (let i = 0; i < 4; i++) makeBox(group, -0.58 + i * 0.39, 0.43, 0.32, 0.16, 0.65, 0.05, i % 2 ? 0xffffff : 0xd94d37);
  group.position.set(laneX[laneIndex], 0, z);
  scene.add(group);
  obstacles.push({ group, lane: laneIndex, type: 'barrier', hit: false });
}
function addOverhead(laneIndex, z) {
  const group = new THREE.Group();
  makeBox(group, -0.8, 1.32, 0, 0.13, 2.64, 0.17, 0x4b596b);
  makeBox(group, 0.8, 1.32, 0, 0.13, 2.64, 0.17, 0x4b596b);
  makeBox(group, 0, 2.12, 0, 1.78, 0.25, 0.25, 0xe0b45f);
  makeBox(group, 0, 2.12, 0.15, 0.85, 0.09, 0x29384a);
  group.position.set(laneX[laneIndex], 0, z);
  scene.add(group);
  obstacles.push({ group, lane: laneIndex, type: 'overhead', hit: false });
}
function addCoins(laneIndex, z, count = 5, height = 1.3) {
  for (let i = 0; i < count; i++) {
    const coin = createCoin();
    coin.position.set(laneX[laneIndex], height, z - i * 1.6);
    scene.add(coin);
    coinsInWorld.push({ mesh: coin, lane: laneIndex, taken: false });
  }
}
function spawnWave() {
  const blockedLane = Math.floor(Math.random() * 3);
  const kind = Math.random();
  if (kind < 0.55) addTrain(blockedLane, -66);
  else if (kind < 0.78) addBarrier(blockedLane, -66);
  else addOverhead(blockedLane, -66);

  let coinLane = (blockedLane + 1 + Math.floor(Math.random() * 2)) % 3;
  if (Math.random() < 0.35) coinLane = blockedLane;
  addCoins(coinLane, -60, 5, Math.random() < 0.22 ? 2.05 : 1.3);

  if (Math.random() < 0.25) {
    const otherLane = (blockedLane + 2) % 3;
    addCoins(otherLane, -76, 3, 1.05);
  }
}

function clearDynamicObjects() {
  for (const item of obstacles) disposeGroup(item.group);
  for (const item of coinsInWorld) disposeGroup(item.mesh);
  obstacles.length = 0;
  coinsInWorld.length = 0;
}
function playTone(frequency = 660, duration = 0.08, type = 'sine') {
  if (!soundEnabled) return;
  try {
    audioContext = audioContext || new (window.AudioContext || window.webkitAudioContext)();
    const oscillator = audioContext.createOscillator();
    const gain = audioContext.createGain();
    oscillator.type = type;
    oscillator.frequency.value = frequency;
    gain.gain.setValueAtTime(0.055, audioContext.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, audioContext.currentTime + duration);
    oscillator.connect(gain);
    gain.connect(audioContext.destination);
    oscillator.start();
    oscillator.stop(audioContext.currentTime + duration);
  } catch (e) { /* audio is optional */ }
}
function toast(message) {
  const el = $('toast');
  el.textContent = message;
  el.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), 1700);
}
function updateHud() {
  $('score').textContent = Math.floor(score).toLocaleString('he-IL');
  $('coins').textContent = coins.toLocaleString('he-IL');
  $('coinsTop').textContent = coins.toLocaleString('he-IL');
  $('bestTop').textContent = best.toLocaleString('he-IL');
}
function startGame() {
  clearDynamicObjects();
  gameState = 'playing';
  score = 0;
  coins = 0;
  elapsed = 0;
  gameSpeed = 14;
  spawnTimer = 0.9;
  jumpHeight = 0;
  jumpVelocity = 0;
  slideTime = 0;
  lane = 1;
  targetLane = 1;
  player.position.set(0, 0, 0);
  player.scale.set(1, 1, 1);
  player.rotation.y = Math.PI;
  chaser.position.set(0.2, 0, 3.05);
  chaser.rotation.y = Math.PI;
  $('menuScreen').classList.add('hidden');
  $('pauseScreen').classList.add('hidden');
  $('overScreen').classList.add('hidden');
  $('hud').classList.remove('hidden');
  $('touchControls').style.display = '';
  updateHud();
}
function pauseGame() {
  if (gameState !== 'playing') return;
  gameState = 'paused';
  $('pauseScreen').classList.remove('hidden');
}
function resumeGame() {
  if (gameState !== 'paused') return;
  gameState = 'playing';
  $('pauseScreen').classList.add('hidden');
}
function showMenu() {
  gameState = 'menu';
  clearDynamicObjects();
  player.position.set(0, 0, 0);
  player.rotation.y = 0;
  chaser.position.set(0.3, 0, 3.2);
  chaser.rotation.y = 0;
  $('menuScreen').classList.remove('hidden');
  $('pauseScreen').classList.add('hidden');
  $('overScreen').classList.add('hidden');
  $('hud').classList.add('hidden');
  $('touchControls').style.display = 'none';
}
function endGame() {
  if (gameState !== 'playing') return;
  gameState = 'over';
  const finalScore = Math.floor(score);
  const previousBest = best;
  if (finalScore > best) {
    best = finalScore;
    localStorage.setItem('yeshivaRunBest', String(best));
  }
  $('finalScore').textContent = finalScore.toLocaleString('he-IL');
  $('finalCoins').textContent = coins.toLocaleString('he-IL');
  $('finalBest').textContent = best.toLocaleString('he-IL');
  $('resultMessage').textContent = finalScore > previousBest ? 'שיא חדש! כל הכבוד, רצת נהדר.' : 'כל הכבוד! אפשר לנסות שוב ולשבור את השיא.';
  $('overScreen').classList.remove('hidden');
  $('bestTop').textContent = best.toLocaleString('he-IL');
  playTone(180, 0.22, 'triangle');
}
function changeLane(direction) {
  if (gameState !== 'playing') return;
  targetLane = Math.max(0, Math.min(2, targetLane + direction));
  lane = targetLane;
  playTone(420, 0.035);
}
function jump() {
  if (gameState !== 'playing' || jumpHeight > 0.02 || slideTime > 0) return;
  jumpVelocity = 8.8;
  playTone(520, 0.06);
}
function slide() {
  if (gameState !== 'playing' || jumpHeight > 0.12) return;
  slideTime = 0.72;
}
function performAction(action) {
  if (action === 'left') changeLane(-1);
  if (action === 'right') changeLane(1);
  if (action === 'jump') jump();
  if (action === 'slide') slide();
}

function animatePerson(person, time, active) {
  if (!person || !person.userData) return;
  const data = person.userData;
  const phase = active ? time * 12 : time * 2.4;
  const swing = active ? Math.sin(phase) * 0.62 : Math.sin(phase) * 0.07;
  data.legL.rotation.x = swing;
  data.legR.rotation.x = -swing;
  data.armL.rotation.x = -swing * 0.72;
  data.armR.rotation.x = swing * 0.72;
  data.body.position.y = active ? Math.abs(Math.sin(phase * 2)) * 0.045 : Math.sin(phase) * 0.025;
}
function updateWorld(dt, time) {
  if (gameState === 'playing') {
    elapsed += dt;
    gameSpeed = Math.min(24, 14 + elapsed * 0.22);
    score += dt * (10 + gameSpeed * 0.36);
    spawnTimer -= dt;
    if (spawnTimer <= 0) {
      spawnWave();
      spawnTimer = Math.max(0.88, 1.55 - elapsed * 0.006) + Math.random() * 0.28;
    }

    const targetX = laneX[targetLane];
    player.position.x += (targetX - player.position.x) * Math.min(1, dt * 12);
    player.position.y = jumpHeight;
    if (jumpVelocity !== 0 || jumpHeight > 0) {
      jumpHeight += jumpVelocity * dt;
      jumpVelocity -= 22 * dt;
      if (jumpHeight <= 0) {
        jumpHeight = 0;
        jumpVelocity = 0;
      }
    }
    if (slideTime > 0) slideTime = Math.max(0, slideTime - dt);
    const crouch = slideTime > 0 ? 0.68 : 1;
    player.scale.y += (crouch - player.scale.y) * Math.min(1, dt * 16);
    player.position.y = jumpHeight + (jumpHeight === 0 ? Math.abs(Math.sin(time * 12)) * 0.035 : 0);

    for (const tie of sleepers) {
      tie.position.z += gameSpeed * dt;
      if (tie.position.z > 9) tie.position.z -= 114;
    }
    for (const building of scenery) {
      building.position.z += gameSpeed * dt * 0.84;
      if (building.position.z > 28) building.position.z -= 108;
    }

    for (let i = obstacles.length - 1; i >= 0; i--) {
      const obstacle = obstacles[i];
      obstacle.group.position.z += gameSpeed * dt;
      if (!obstacle.hit && obstacle.group.position.z > -0.72 && obstacle.group.position.z < 0.72 && obstacle.lane === lane) {
        obstacle.hit = true;
        const safeJump = obstacle.type === 'barrier' && jumpHeight > 0.58;
        const safeSlide = obstacle.type === 'overhead' && slideTime > 0.08;
        if (!safeJump && !safeSlide) {
          endGame();
          break;
        }
      }
      if (obstacle.group.position.z > 9) {
        disposeGroup(obstacle.group);
        obstacles.splice(i, 1);
      }
    }

    for (let i = coinsInWorld.length - 1; i >= 0; i--) {
      const item = coinsInWorld[i];
      item.mesh.position.z += gameSpeed * dt;
      item.mesh.rotation.y += dt * 3.4;
      item.mesh.rotation.z = Math.sin(time * 4 + i) * 0.12;
      if (!item.taken && item.mesh.position.z > -0.85 && item.mesh.position.z < 0.7 && item.lane === lane && Math.abs(player.position.x - laneX[item.lane]) < 0.8) {
        item.taken = true;
        coins += 1;
        score += 35;
        playTone(820, 0.07, 'sine');
        disposeGroup(item.mesh);
      }
      if (item.taken || item.mesh.position.z > 9) {
        if (!item.taken) disposeGroup(item.mesh);
        coinsInWorld.splice(i, 1);
      }
    }
    chaser.position.x += (player.position.x * 0.55 - chaser.position.x) * dt * 2.8;
    chaser.position.z = 3.15 + Math.sin(time * 8) * 0.04;
    if (Math.floor(time * 10) !== lastHudUpdate) {
      lastHudUpdate = Math.floor(time * 10);
      updateHud();
    }
  } else {
    player.position.x += (laneX[1] - player.position.x) * Math.min(1, dt * 3);
    player.position.y = Math.sin(time * 1.8) * 0.035;
    chaser.position.y = Math.sin(time * 1.8 + 1) * 0.025;
  }
  animatePerson(player, time, gameState === 'playing');
  animatePerson(chaser, time + 1.1, gameState === 'playing');
  camera.position.x += (player.position.x * 0.12 - camera.position.x) * Math.min(1, dt * 2);
  camera.lookAt(player.position.x * 0.08, 1.0, -13);
}

function resize() {
  const width = Math.max(1, host.clientWidth);
  const height = Math.max(1, host.clientHeight);
  renderer.setSize(width, height, false);
  camera.aspect = width / height;
  camera.fov = width < 700 ? 64 : 58;
  camera.updateProjectionMatrix();
}
window.addEventListener('resize', resize);
resize();

let lastTime = 0;
function loop(timestamp) {
  requestAnimationFrame(loop);
  const time = timestamp * 0.001;
  const dt = Math.min(0.04, lastTime ? time - lastTime : 0.016);
  lastTime = time;
  updateWorld(dt, time);
  renderer.render(scene, camera);
}
requestAnimationFrame(loop);

$('startBtn').addEventListener('click', startGame);
$('againBtn').addEventListener('click', startGame);
$('pauseBtn').addEventListener('click', pauseGame);
$('resumeBtn').addEventListener('click', resumeGame);
$('restartFromPause').addEventListener('click', startGame);
$('menuBtn').addEventListener('click', showMenu);
$('soundBtn').addEventListener('click', () => {
  soundEnabled = !soundEnabled;
  $('soundBtn').textContent = soundEnabled ? '♫' : '♪';
  $('soundBtn').title = soundEnabled ? 'הצלילים פועלים' : 'הצלילים כבויים';
  if (soundEnabled) playTone(660, 0.09);
  toast(soundEnabled ? 'הצלילים הופעלו' : 'הצלילים כובו');
});
document.querySelectorAll('[data-action]').forEach((button) => {
  const action = button.dataset.action;
  button.addEventListener('pointerdown', (event) => {
    event.preventDefault();
    performAction(action);
  });
});
window.addEventListener('keydown', (event) => {
  const key = event.key.toLowerCase();
  if (['arrowleft', 'arrowright', 'arrowup', 'arrowdown', ' '].includes(key)) event.preventDefault();
  if (key === 'arrowleft' || key === 'a') performAction('left');
  if (key === 'arrowright' || key === 'd') performAction('right');
  if (key === 'arrowup' || key === 'w' || key === ' ') performAction('jump');
  if (key === 'arrowdown' || key === 's') performAction('slide');
  if (key === 'escape') gameState === 'playing' ? pauseGame() : resumeGame();
});
let touchStart = null;
renderer.domElement.addEventListener('pointerdown', (event) => {
  if (event.pointerType === 'mouse' || gameState !== 'playing') return;
  touchStart = { x: event.clientX, y: event.clientY };
});
renderer.domElement.addEventListener('pointerup', (event) => {
  if (!touchStart || gameState !== 'playing') return;
  const dx = event.clientX - touchStart.x;
  const dy = event.clientY - touchStart.y;
  if (Math.max(Math.abs(dx), Math.abs(dy)) > 28) {
    if (Math.abs(dx) > Math.abs(dy)) performAction(dx < 0 ? 'left' : 'right');
    else performAction(dy < 0 ? 'jump' : 'slide');
  }
  touchStart = null;
});
document.addEventListener('visibilitychange', () => {
  if (document.hidden) pauseGame();
});

$('exportBtn').addEventListener('click', () => {
  const button = $('exportBtn');
  button.disabled = true;
  button.textContent = 'מכין את הדמויות...';
  const modelSet = new THREE.Group();
  modelSet.name = 'Yeshiva Run — Five Haredi Characters';
  names.forEach((item, index) => {
    const model = makePerson(index);
    model.name = item.name;
    model.position.set((index - 2) * 1.55, 0, 0);
    modelSet.add(model);
  });
  const exporter = new GLTFExporter();
  exporter.parse(modelSet, (result) => {
    const blob = new Blob([result], { type: 'model/gltf-binary' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'yeshiva-run-five-characters.glb';
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    button.disabled = false;
    button.textContent = 'הורדת 5 הדמויות כ־GLB';
    toast('קובץ הדמויות מוכן');
    modelSet.traverse((obj) => {
      if (obj.geometry) obj.geometry.dispose();
      if (obj.material) {
        if (Array.isArray(obj.material)) obj.material.forEach((m) => m.dispose());
        else obj.material.dispose();
      }
    });
  }, (error) => {
    console.error(error);
    button.disabled = false;
    button.textContent = 'הורדת 5 הדמויות כ־GLB';
    toast('לא הצלחנו לייצא את הדמויות');
  }, { binary: true });
});
