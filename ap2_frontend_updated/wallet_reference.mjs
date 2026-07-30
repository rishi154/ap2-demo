const BASE = "http://localhost:8080";
const enc = new TextEncoder();
const b64url = (buf) => Buffer.from(buf).toString('base64').replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');

const kp = await crypto.subtle.generateKey({name:'ECDSA', namedCurve:'P-256'}, false, ['sign','verify']);
console.log("1. wallet keygen — private key extractable:", kp.privateKey.extractable, "(must be false)");

const spki = await crypto.subtle.exportKey('spki', kp.publicKey);
const pem = "-----BEGIN PUBLIC KEY-----\n" +
  Buffer.from(spki).toString('base64').match(/.{1,64}/g).join("\n") + "\n-----END PUBLIC KEY-----\n";

let r = await fetch(`${BASE}/api/v1/users/register`, {method:'POST', headers:{'Content-Type':'application/json'},
  body: JSON.stringify({user_id:'wallet_live_'+Date.now(), public_key: pem})});
const reg = await r.json();
const did = reg.did;
console.log("2. /users/register:", r.status, "-> server-derived did:", did?.slice(0,36)+"...");

const now = Math.floor(Date.now()/1000);
const h = b64url(enc.encode(JSON.stringify({alg:'ES256', typ:'sd+jwt'})));
const p = b64url(enc.encode(JSON.stringify({iss:did, iat:now, exp:now+600, vct:'IntentMandate',
  intent:'buy running shoes', max_amount:150, _sd:[], _sd_alg:'sha-256'})));
const sig = await crypto.subtle.sign({name:'ECDSA', hash:'SHA-256'}, kp.privateKey, enc.encode(`${h}.${p}`));
const sdjwt = `${h}.${p}.${b64url(sig)}~`;
console.log("3. signed IntentMandate SD-JWT in-wallet (crypto.subtle, P1363)");

let m = await fetch(`${BASE}/api/v1/ucp/mandates/intent`, {method:'POST', headers:{'Content-Type':'application/json'},
  body: JSON.stringify({user_did:did, intent:'buy running shoes', max_amount:150, l2_mandate:sdjwt})});
const mres = await m.json();
console.log("4. /mandates/intent (server verifies l2 vs DID):", m.status, "l2_verified:", mres.l2_verified);
console.log(mres.l2_verified === true ? "\n✅ WALLET CUSTODY PROVEN: client-generated non-extractable key signed a mandate the server verified — server never saw a private key." : "\n❌ verification failed: "+JSON.stringify(mres).slice(0,200));
