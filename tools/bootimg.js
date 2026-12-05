// Android boot v0 image tool: pack / unpack / repack
// usage: node bootimg.js pack <out> <page> <kernel> <ramdisk> [dt]
//        node bootimg.js unpack <img>
//        node bootimg.js repack <base> <kernel> [dt] <out>
const fs = require('fs'), crypto = require('crypto');
function pad(b, page) { const n = Math.ceil(b.length / page) * page, o = Buffer.alloc(n); b.copy(o); return o; }
function packImg(ko, r, dt, page, baseAddr = 0x80008000, ramAddr = 0x82000000, tagsAddr = 0x81e00000) {
  const hdr = Buffer.alloc(1632);
  hdr.write('ANDROID!', 0, 'ascii');
  hdr.writeUInt32LE(ko.length, 8); hdr.writeUInt32LE(baseAddr >>> 0, 12);
  hdr.writeUInt32LE(r.length, 16); hdr.writeUInt32LE(ramAddr >>> 0, 20);
  hdr.writeUInt32LE(0x81e00000 >>> 0, 32); hdr.writeUInt32LE(page, 36);
  const hp = Buffer.alloc(page); hdr.copy(hp, 0); hp.writeUInt32LE(dt.length, 1632);
  const body = Buffer.concat([pad(ko, page), pad(r, page), dt.length ? pad(dt, page) : Buffer.alloc(0)]);
  hp.fill(0, 576, 608);
  const sha = crypto.createHash('sha1').update(hp).update(body).digest();
  sha.copy(hp, 576);
  return Buffer.concat([hp, body]);
}
function unpack(f) {
  const b = fs.readFileSync(f), page = b.readUInt32LE(36);
  const ks = b.readUInt32LE(8), rs = b.readUInt32LE(16), dtSize = b.readUInt32LE(1632);
  const kOff = page, rOff = page + Math.ceil(ks / page) * page, dOff = rOff + Math.ceil(rs / page) * page;
  const kernel = b.slice(kOff, kOff + ks), ramdisk = b.slice(rOff, rOff + rs), dt = dtSize ? b.slice(dOff, dOff + dtSize) : Buffer.alloc(0);
  return { page, kernel, ramdisk, dt };
}
const [cmd, ...a] = process.argv.slice(2);
if (cmd === 'pack') {
  const [out, page, kf, rf, dtf] = a;
  fs.writeFileSync(out, packImg(fs.readFileSync(kf), fs.readFileSync(rf), dtf ? fs.readFileSync(dtf) : Buffer.alloc(0), parseInt(page || 2048)));
  console.log('packed', out);
} else if (cmd === 'unpack') {
  const u = unpack(a[0]);
  console.log(JSON.stringify({ page: u.page, kernel: u.kernel.length, ramdisk: u.ramdisk.length, dt: u.dt.length }));
  fs.writeFileSync(a[0] + '.kernel', u.kernel); fs.writeFileSync(a[0] + '.ramdisk', u.ramdisk);
  if (u.dt.length) fs.writeFileSync(a[0] + '.dt', u.dt);
} else if (cmd === 'repack') {
  const [base, kf, dtf, out] = a, u = unpack(base);
  const dt = (dtf && dtf !== '-') ? fs.readFileSync(dtf) : u.dt;
  fs.writeFileSync(out, packImg(fs.readFileSync(kf), u.ramdisk, dt, u.page));
  console.log('repacked', out, '(dt', dt.length, ')');
} else console.log('usage: pack|unpack|repack');
