import fs from 'node:fs';
import path from 'node:path';

const dist = path.resolve(process.argv[2] || 'game-source/dist');
const output = path.resolve(process.argv[3] || 'moishi-fullscreen.html');

const indexPath = path.join(dist, 'index.html');
if (!fs.existsSync(indexPath)) throw new Error('Missing built index.html');
let html = fs.readFileSync(indexPath, 'utf8');

const cssMatch = html.match(/<link[^>]+href="([^"]+\.css)"[^>]*>/i);
const jsMatch = html.match(/<script[^>]+src="([^"]+\.js)"[^>]*><\/script>/i);
if (!cssMatch || !jsMatch) throw new Error('Could not find built CSS and JavaScript bundles');

const resolveDist = (url) => path.join(dist, url.replace(/^\/+/, ''));
const cssPath = resolveDist(cssMatch[1]);
const jsPath = resolveDist(jsMatch[1]);
if (!fs.existsSync(cssPath) || !fs.existsSync(jsPath)) throw new Error('Built asset missing');

let css = fs.readFileSync(cssPath, 'utf8');
let js = fs.readFileSync(jsPath, 'utf8');
// Keep literal closing-script sequences from terminating the HTML script element.
js = js.replaceAll('</script', '<\\/script');

const heroRelative = 'src/assets/images/jerusalem_platformer_hero_1796679460706.jpg';
const heroPath = path.join(dist, heroRelative);
if (fs.existsSync(heroPath)) {
  const data = fs.readFileSync(heroPath).toString('base64');
  js = js.split('/' + heroRelative).join('data:image/jpeg;base64,' + data);
}

const fullscreenCss = `
html, body, #root {
  width:100% !important; height:100% !important; min-height:100% !important;
  margin:0 !important; padding:0 !important; overflow:hidden !important;
}
body {
  overscroll-behavior:none; -webkit-tap-highlight-color:transparent;
  user-select:none; -webkit-user-select:none;
}
#root > div {
  width:100% !important; height:100dvh !important; min-height:0 !important;
  max-height:100dvh !important; overflow:hidden !important;
}
header { flex:0 0 auto !important; }
header > div {
  width:100% !important; max-width:none !important;
  height:clamp(44px, 7vh, 60px) !important;
  padding-left:clamp(8px, 2vw, 24px) !important;
  padding-right:clamp(8px, 2vw, 24px) !important;
  gap:8px !important;
}
main:not(:has(canvas)) { overflow:auto !important; align-items:stretch !important; }
main:not(:has(canvas)) > div { width:100% !important; max-width:none !important; min-height:100% !important; }
main {
  flex:1 1 auto !important; min-height:0 !important;
  width:100% !important; box-sizing:border-box !important;
  padding:clamp(6px, 1.2vh, 14px) clamp(8px, 1.6vw, 22px) !important;
  overflow:hidden !important;
}
main:has(canvas) > div {
  width:100% !important; max-width:none !important;
  height:100% !important; min-height:0 !important;
  gap:clamp(4px, .8vh, 9px) !important;
}
main:has(canvas) > div > div.relative:has(canvas) {
  width:100% !important; max-width:none !important;
  height:100% !important; min-height:0 !important;
  flex:1 1 0 !important; aspect-ratio:auto !important;
  border-radius:clamp(5px, 1vw, 16px) !important;
}
main:has(canvas) canvas {
  width:100% !important; height:100% !important;
  display:block !important; object-fit:fill !important;
  touch-action:none !important;
}
main:has(canvas) > div > div[dir="ltr"] {
  flex:0 0 auto !important; min-height:42px !important;
  padding-top:0 !important;
}
button { touch-action:manipulation; }
@media (orientation:portrait) {
  main:has(canvas) > div > div.relative:has(canvas) {
    max-height:calc(100dvh - 165px) !important;
  }
}
`;

html = html.replace(cssMatch[0], '<style>\n' + css + '\n' + fullscreenCss + '\n</style>');
const jsBase64 = Buffer.from(js, 'utf8').toString('base64');
const jsLoader = `<script type="module">
const encoded = '${jsBase64}';
const binary = atob(encoded);
const bytes = Uint8Array.from(binary, (character) => character.charCodeAt(0));
const moduleUrl = URL.createObjectURL(new Blob([bytes], { type: 'text/javascript' }));
import(moduleUrl).catch((error) => console.error('Game startup failed:', error));
</script>`;
html = html.replace(jsMatch[0], jsLoader);
html = html.replace(/<link[^>]+fonts\.googleapis\.com[^>]*>/gi, '');
html = html.replace(/<link[^>]+fonts\.gstatic\.com[^>]*>/gi, '');
html = html.replace('</head>', '<meta name="theme-color" content="#0f172a"><meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-capable" content="yes"></head>');

fs.writeFileSync(output, html, 'utf8');
console.log(`Created ${output} (${fs.statSync(output).size} bytes)`);
