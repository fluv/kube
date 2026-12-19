const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')
const crypto = require('node:crypto')
const read = name => fs.readFileSync(process.argv[2] + '/' + name)
let handle, calls = 0
const files = {'private-key.pem':read('server.key'), 'client-id.txt':'test', 'installation-id.txt':'42'}
vm.runInNewContext(fs.readFileSync('broker.js','utf8'), {
  Buffer, AbortSignal,
  require(name) {
    if (name === 'node:fs') return {readFileSync:path => files[path.slice(6)] || read(path.slice(6))}
    if (name === 'node:https') return {createServer(opts, fn) {
      assert(opts.requestCert && opts.rejectUnauthorized)
      require('node:tls').createSecureContext(opts)
      handle = fn
      return {listen() {}}
    }}
    return require(name)
  },
  async fetch(url, opts) {
    calls++
    assert.equal(url,'https://api.github.com/app/installations/42/access_tokens')
    assert.deepEqual(JSON.parse(opts.body),{repositories:['kube'],permissions:{contents:'read',pull_requests:'read'}})
    const [a,b,s] = opts.headers.Authorization.slice(7).split('.')
    assert(crypto.verify('RSA-SHA256',Buffer.from(a+'.'+b),read('server.crt'),Buffer.from(s,'base64url')))
    return {status:calls===1?201:500,json:async()=>({token:'fake'})}
  }
})
async function test(cert, method, status, body) {
  const socket = {authorized:true,getPeerCertificate:()=>new crypto.X509Certificate(read(cert+'.crt'))}
  const res = {status:200,setHeader(){},writeHead(n){this.status=n;return this},end(b){this.body=b}}
  await handle({socket,method,url:'/token'},res)
  assert.equal(res.status,status)
  assert.equal(res.body,body)
}
;(async()=>{
  await test('server','POST',403)
  await test('codex','GET',404)
  await test('codex','POST',200,'fake\n')
  await test('codex','POST',502)
  assert.equal(calls,2)
})()
