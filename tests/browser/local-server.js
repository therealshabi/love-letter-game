// Local test rig: an MQTT broker over WebSockets (stands in for the public relays)
// plus a static server for the standalone build.
//   node tests/browser/local-server.js   -> broker ws://127.0.0.1:8888, game http://127.0.0.1:8081
const path = require('path'), fs = require('fs'), http = require('http');
const aedes = require('aedes')(); const ws = require('websocket-stream');
const brokerHttp = http.createServer(); ws.createServer({ server: brokerHttp }, aedes.handle);
brokerHttp.listen(8888, '127.0.0.1', () => console.log('broker  ws://127.0.0.1:8888'));
const page = path.join(__dirname, '../../dist/love-letter.html');
http.createServer((q, r) => { r.setHeader('content-type', 'text/html'); r.end(fs.readFileSync(page)); })
  .listen(8081, '127.0.0.1', () => console.log('game    http://127.0.0.1:8081/?mq=ws://127.0.0.1:8888'));
