// Android boot v0 image tool: pack / unpack / repack
// usage: node bootimg.js pack <out> <page> <kernel> <ramdisk> [dt]
//        node bootimg.js unpack <img>
//        node bootimg.js repack <base> <kernel> [dt] <out>
//
// 关键点（wt88047 / msm8916 LK，header v0）：dt_size 必须写在 offset 40，
// offset 1632 是 v1+ 的 recovery_dtbo_size 位置，v0 必须保持 0。
const fs = require('fs'), crypto = require('crypto');

function pad(b, page) {
  const n = Math.ceil(b.length / page) * page, o = Buffer.alloc(n);
  b.copy(o);
  return o;
}

function packImg(ko, r, dt, page, baseAddr = 0x80008000, ramAddr = 0x82000000, tagsAddr = 0x81e00000) {
  const hdr = Buffer.alloc(1632);
  hdr.write('ANDROID!', 0, 'ascii');
  hdr.writeUInt32LE(ko.length, 8);
  hdr.writeUInt32LE(baseAddr >>> 0, 12);
  hdr.writeUInt32LE(r.length, 16);
  hdr.writeUInt32LE(ramAddr >>> 0, 20);
  hdr.writeUInt32LE(0, 24);                     // second_size
  hdr.writeUInt32LE(0x80f00000, 28);            // second_addr
  hdr.writeUInt32LE(tagsAddr >>> 0, 32);        // tags_addr
  hdr.writeUInt32LE(page, 36);                  // page_size
  hdr.writeUInt32LE(dt.length, 40);             // dt_size (v0 正确位置)
  hdr.writeUInt32LE(0, 44);                     // unused
  hdr.writeUInt32LE(0, 1632);                   // recovery_dtbo_size (v0 恒 0)

  const hp = Buffer.alloc(page);
  hdr.copy(hp, 0);

  const body = Buffer.concat([
    pad(ko, page),
    pad(r, page),
    dt.length ? pad(dt, page) : Buffer.alloc(0),
  ]);

  // 头部 sha1：先清零 576..607，再对 header page + body 求 sha1
  hp.fill(0, 576, 608);
  const sha = crypto.createHash('sha1').update(hp).update(body).digest();
  sha.copy(hp, 576);

  return Buffer.concat([hp, body]);
}

function unpack(f) {
  const b = fs.readFileSync(f), page = b.readUInt32LE(36);
  const ks = b.readUInt32LE(8), rs = b.readUInt32LE(16);
  const dtSize = b.readUInt32LE(40) || b.readUInt32LE(1632);
  const kOff = page;
  const rOff = kOff + Math.ceil(ks / page) * page;
  const dOff = rOff + Math.ceil(rs / page) * page;
  return {
    page,
    kernel: b.slice(kOff, kOff + ks),
    ramdisk: b.slice(rOff, rOff + rs),
    dt: dtSize ? b.slice(dOff, dOff + dtSize) : Buffer.alloc(0),
    dtField40: b.readUInt32LE(40),
    dtField1632: b.readUInt32LE(1632),
  };
}

const [cmd, ...a] = process.argv.slice(2);
if (cmd === 'pack') {
  const [out, page, kf, rf, dtf] = a;
  fs.writeFileSync(out, packImg(
    fs.readFileSync(kf), fs.readFileSync(rf),
    dtf ? fs.readFileSync(dtf) : Buffer.alloc(0), parseInt(page || 2048)));
  console.log('packed', out);
} else if (cmd === 'unpack') {
  const u = unpack(a[0]);
  console.log(JSON.stringify({
    page: u.page, kernel: u.kernel.length, ramdisk: u.ramdisk.length,
    dt: u.dt.length, dt40: u.dtField40, dt1632: u.dtField1632,
  }));
  fs.writeFileSync(a[0] + '.kernel', u.kernel);
  fs.writeFileSync(a[0] + '.ramdisk', u.ramdisk);
  if (u.dt.length) fs.writeFileSync(a[0] + '.dt', u.dt);
} else if (cmd === 'repack') {
  const [base, kf, dtf, out] = a, u = unpack(base);
  const dt = (dtf && dtf !== '-') ? fs.readFileSync(dtf) : u.dt;
  fs.writeFileSync(out, packImg(fs.readFileSync(kf), u.ramdisk, dt, u.page));
  console.log('repacked', out, '(dt', dt.length, ')');
} else {
  console.log('usage: pack|unpack|repack');
}
