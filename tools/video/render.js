// Grava a animação da aldeia como vídeo (sem som), quadro a quadro, num Chrome sem janela.
// O tempo da página é falso e avança 1/FPS por quadro; cada narração dura exatamente o tempo
// do MP3 correspondente, e o momento em que começa fica em narracao.json (para montar o áudio depois).
//
// Uso: node render.js <url da página> <pasta de saída> [fps] [maxSegundos]
const puppeteer = require("puppeteer-core");
const { spawn } = require("child_process");
const fs = require("fs");
const path = require("path");

const URL = process.argv[2] || "http://127.0.0.1:8080/";
const OUT = process.argv[3];
const FPS = +(process.argv[4] || 20);
const MAXS = +(process.argv[5] || 1e9);
const W = 1280, H = 720;
const CHROME = ["C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"].find(fs.existsSync);
const FF = process.env.FFMPEG;

(async () => {
  const dur = JSON.parse(fs.readFileSync(path.join(OUT, "duracoes.json"), "utf8"));
  const browser = await puppeteer.launch({ executablePath: CHROME, headless: true,
    args: [`--window-size=${W},${H}`, "--autoplay-policy=no-user-gesture-required", "--mute-audio"] });
  const page = await browser.newPage();
  await page.setViewport({ width: W, height: H, deviceScaleFactor: 1 });
  page.on("pageerror", e => console.log("ERRO na página:", e.message));
  // relógio falso e sem laço automático: quem manda nos quadros é este script
  await page.evaluateOnNewDocument(() => {
    let FAKE = 0; performance.now = () => FAKE; window.__setT = (v) => { FAKE = v; };
    window.__raf = window.requestAnimationFrame.bind(window); window.requestAnimationFrame = () => 0;
  });
  await page.goto(URL, { waitUntil: "load" });
  await page.evaluate((DUR, FPS) => {
    const st = document.createElement("style");
    st.textContent = `#painel,#linha,#topo .grupo,#topo .sep,#dica,#intro{display:none!important}
      #topo{right:auto!important;padding:8px 16px!important} #topo .titulo{font-size:16px}
      #legenda{right:10px!important;left:240px!important;bottom:18px!important}
      #legenda .win{font-size:19px!important;line-height:1.4!important;max-width:980px!important}
      #mini{bottom:18px!important;width:216px;height:150px}
      #toast{font-size:16px}`;
    document.head.appendChild(st);
    resize();
    window.NARLOG = []; window.__frame = 0;
    // narração com a duração exata do MP3 gravado (o áudio entra depois, na montagem)
    window.pumpNarration = function (now) {
      if (speaking) { if (now > narEndAt) endNar(); return; }
      if (!narQueue.length) return;
      const it = narQueue.shift(); speaking = true; curItem = it; narStart = now;
      applyCam(it, now);
      if (it.silent) { narEndAt = now + (it.ms || 2600); return; }
      legBox.style.display = "block";
      legQuem.textContent = it.who === "d" ? "Diário de Daniel" + (it.title ? " · " + it.title : "") : "Narrador" + (it.title ? " · " + it.title : "");
      legQuem.className = "quem" + (it.who === "d" ? " d" : ""); legTxt.textContent = it.text;
      const h = fnv(it.text), d = DUR[h];
      narEndAt = now + (d ? d * 1000 + 700 : Math.max(4, it.text.split(/\s+/).length / 2.6) * 1000);
      NARLOG.push({ h, f: window.__frame, d: d || 0, who: it.who });
    };
    window.endNar = function () { speaking = false; curItem = null; camLock = null; if (callout && !callout.keep) callout.until = performance.now() + 900;
      if (!narQueue.length) window.__hideLegAt = performance.now() + 1500; };
    voiceOn = false; autoCam = true; follow = false; waitNar = true; speed = 2;
    window.__t = 1000; __setT(window.__t);
    // mesmo começo do botão "Começar a história", sem voz do navegador
    seek(0); M = 0; curM = -1; crossMonth(0); for (let k = 1; k <= 3; k++) crossMonth(k);
    M = 3.01; curM = 3; updateMonth(3, true); playing = true;
    const [x, y] = centerOf(0); focus(x, y + 30, 1.8, true);
    window.__step = () => {
      window.__t += 1000 / FPS; __setT(window.__t); window.__frame++;
      loop(window.__t);
      if (window.__hideLegAt && performance.now() > window.__hideLegAt) { window.__hideLegAt = 0; if (!speaking) legBox.style.display = "none"; }
      const done = M >= NM - 1 && !speaking && !narQueue.length;
      return { done, m: Math.floor(M) };
    };
  }, dur, FPS);

  const enc = spawn(FF, ["-y", "-v", "error", "-f", "image2pipe", "-framerate", String(FPS), "-c:v", "mjpeg", "-i", "-",
    "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", path.join(OUT, "video_mudo.mp4")],
    { stdio: ["pipe", "inherit", "inherit"] });
  const cdp = await page.createCDPSession();
  const t0 = Date.now(); let f = 0, tail = -1, lastLog = 0;
  for (;;) {
    const r = await page.evaluate(() => { const r = window.__step(); return new Promise(res => __raf(() => __raf(() => res(r)))); });
    if (f % 100 === 0 && process.env.DEBUG) console.log(JSON.stringify(await page.evaluate(() => [cam.x | 0, cam.y | 0, cam.z.toFixed(2), camT.active, agents.size, curItem && curItem.title])));
    const shot = await cdp.send("Page.captureScreenshot", { format: "jpeg", quality: 88, optimizeForSpeed: true });
    const buf = Buffer.from(shot.data, "base64");
    if (!enc.stdin.write(buf)) await new Promise(res => enc.stdin.once("drain", res));
    f++;
    if (r.done && tail < 0) tail = f + FPS * 4;
    if ((tail > 0 && f >= tail) || f / FPS >= MAXS) break;
    if (Date.now() - lastLog > 15000) { lastLog = Date.now(); const el = (Date.now() - t0) / 1000;
      console.log(`quadro ${f} (${(f / FPS / 60).toFixed(1)} min de vídeo), mês ${r.m}/599, ${(f / el).toFixed(1)} quadros/s`); }
  }
  const narlog = await page.evaluate(() => window.NARLOG);
  fs.writeFileSync(path.join(OUT, "narracao.json"), JSON.stringify({ fps: FPS, frames: f, items: narlog }));
  enc.stdin.end(); await new Promise(res => enc.on("close", res));
  await browser.close();
  console.log(`Pronto: ${f} quadros, ${(f / FPS / 60).toFixed(1)} minutos, em ${((Date.now() - t0) / 60000).toFixed(1)} min`);
})().catch(e => { console.error(e); process.exit(1); });
