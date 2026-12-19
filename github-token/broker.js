'use strict'
const https = require('node:https')
const crypto = require('node:crypto')
const read = name => require('node:fs').readFileSync('/keys/' + name)
const installation = read('installation-id.txt').toString().trim()
if (!/^\d+$/.test(installation)) throw Error('invalid installation ID')
const issuer = read('client-id.txt').toString().trim()
const key = crypto.createPrivateKey(read('private-key.pem'))
const codex = new crypto.X509Certificate(read('codex.crt'))
const encode = value => Buffer.from(JSON.stringify(value)).toString('base64url')

async function mint() {
  const now = Math.floor(Date.now() / 1000)
  const data = encode({alg:'RS256', typ:'JWT'}) + '.' +
    encode({iat:now-60, exp:now+480, iss:issuer})
  const jwt = data + '.' + crypto.sign('RSA-SHA256', Buffer.from(data), key).toString('base64url')
  const response = await fetch('https://api.github.com/app/installations/' + installation + '/access_tokens', {
    method:'POST', redirect:'error', signal:AbortSignal.timeout(10000),
    headers:{Authorization:'Bearer ' + jwt, 'User-Agent':'fluv-github-token',
      Accept:'application/vnd.github+json', 'Content-Type':'application/json'},
    body:JSON.stringify({repositories:['kube'], permissions:{contents:'read', pull_requests:'read'}})
  })
  if (response.status !== 201) throw Error('mint failed')
  const {token} = await response.json()
  if (!token || typeof token !== 'string') throw Error('missing token')
  return token
}

https.createServer({
  cert:read('server.crt'), key:read('server.key'), ca:read('ca.crt'),
  requestCert:true, rejectUnauthorized:true, minVersion:'TLSv1.3'
}, async (req, res) => {
  res.setHeader('Cache-Control', 'no-store')
  if (!req.socket.authorized || !codex.raw.equals(req.socket.getPeerCertificate().raw)) {
    return res.writeHead(403).end()
  }
  if (req.method !== 'POST' || req.url !== '/token') return res.writeHead(404).end()
  try {
    res.end(await mint() + '\n')
  } catch {
    res.writeHead(502).end()
  }
}).listen(8443)
