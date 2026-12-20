// Serve a animação da aldeia na rede local (outros dispositivos acessam pelo IP do PC).
// Uso: node mini_vidas/web/servir_aldeia.js [pasta] [porta]
const http = require("http"), fs = require("fs"), path = require("path"), os = require("os");
const dir = path.resolve(process.argv[2] || path.join(__dirname, "..", "..", "runs", "aldeia_seed7"));
const port = +(process.argv[3] || 8080);
const types = { ".html": "text/html; charset=utf-8", ".json": "application/json; charset=utf-8" };

http.createServer((req, res) => {
  let name = decodeURIComponent(req.url.split("?")[0]);
  if (name === "/") name = "/aldeia.html";
  const file = path.join(dir, path.normalize(name));
  console.log(new Date().toLocaleTimeString(), req.socket.remoteAddress, req.method, req.url);
  if (!file.startsWith(dir)) { res.writeHead(403); return res.end("proibido"); }
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404); return res.end("não encontrado"); }
    const ext = path.extname(file);
    // página e manifesto sempre frescos (o navegador não mostra versão antiga); os MP3 podem ficar em cache
    res.writeHead(200, { "Content-Type": types[ext] || "application/octet-stream", "Cache-Control": ext === ".mp3" ? "public, max-age=86400" : "no-store" });
    res.end(data);
  });
}).listen(port, "0.0.0.0", () => {
  console.log(`Servindo ${dir}`);
  for (const [nome, addrs] of Object.entries(os.networkInterfaces()))
    for (const a of addrs) if (a.family === "IPv4" && !a.internal && !a.address.startsWith("169.254"))
      console.log(`  ${nome}: http://${a.address}:${port}/`);
});
