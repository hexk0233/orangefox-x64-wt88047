// Android boot v0 image tool (wt88047 / msm8916 LK)
// usage: node bootimg.js unpack <img>
//        node bootimg.js repack <base> <kernel> [dt|-] <out>
//        node bootimg.js pack <out> <kernel> <ramdisk> [dt] [cmdline]
//
// v0 header 布局（4096B 头区）：dt_size 在 offset 40，offset 1632 是 v1+ 的
// recovery_dtbo_size，v0 必须为 0；cmdline 从 offset 64 开始，最多 512B。
const fs = require('fs'), crypto = require('crypto');

const HDR = 1632; // 官方结构体里 cmdline 512 + extra 保留，写到 1632 后还有字段
const PAGE_DEF = 2048;

function pad(b, page) {
  const n = Math.ceil(b.length / page) * page;
  const o = Buffer.alloc(n);
  b.copy(o);
  return o;
}

function parse(img) {
  const b = fs.readFileSync(img);
  if (b.slice(0, 8).toString('ascii') !== 'ANDROID!') throw new Error('not ANDROID! : ' + img);
  const page = b.readUInt32LE(36) || PAGE_DEF;
  const ks = b.readUInt32LE(8), rs = b.readUInt32LE(16), ss = b.readUInt32LE(24);
  const dt40 = b.readUInt32LE(40), dt1632 = b.readUInt32LE(1632);
  const cmdline = b.slice(64, 64 + 512).toString('ascii').replace(/\0[\s\S]*$/, '').trim();
  const kOff = page;
  const rOff = kOff + Math.ceil(ks / page) * page;
  const sOff = rOff + Math.ceil(rs / page) * page;
  const dOff = sOff + Math.ceil(ss / page) * page;
  const dtSize = dt40 || dt1632;
  return {
    page, kernel: b.slice(kOff, kOff + ks), ramdisk: b.slice(rOff, rOff + rs),
    second: ss ? b.slice(sOff, sOff + ss) : Buffer.alloc(0),
    dt: dtSize ? b.slice(dOff, dOff + dtSize) : Buffer.alloc(0),
    kaddr: b.readUInt32LE(12), raddr: b.readUInt32LE(20), saddr: b.readUInt32LE(28),
    tags: b.readUInt32LE(32), cmdline, dt40, dt1632, osver: b.readUInt32LE(44),
  };
}

function build(o) {
  const page = o.page || PAGE_DEF;
  const ko = o.kernel, r = o.ramdisk, sec = o.second || Buffer.alloc(0), dt = o.dt || Buffer.alloc(0);

  const head = Buffer.alloc(page);            // 整个头部页先清零
  head.write('ANDROID!', 0, 'ascii');
  head.writeUInt32LE(ko.length, 8);
  head.writeUInt32LE((o.kaddr >>> 0), 12);
  head.writeUInt32LE(r.length, 16);
  head.writeUInt32LE((o.raddr >>> 0), 20);
  head.writeUInt32LE(sec.length, 24);
  head.writeUInt32LE((o.saddr >>> 0), 28);
  head.writeUInt32LE((o.tags >>> 0), 32);
  head.writeUInt32LE(page, 36);
  head.writeUInt32LE(dt.length, 40);          // ★ v0: dt_size 在这里
  head.writeUInt32LE(o.osver >>> 0, 44);
  head.write(o.cmdline || '', 64, 'ascii');
  head.writeUInt32LE(0, 1632);                // recovery_dtbo_size = 0
  head.writeUInt32LE(0, 1636);                // header_version = 0
  // 576..607 是 id[]（sha1 存放点），先清零
  head.fill(0, 576, 608);

  const body = Buffer.concat([
    pad(ko, page), pad(r, page),
    sec.length ? pad(sec, page) : Buffer.alloc(0),
    dt.length ? pad(dt, page) : Buffer.alloc(0),
  ]);
  const sha = crypto.createHash('sha1').update(head).update(body).digest();
  sha.copy(head, 576);
  return Buffer.concat([head, body]);
}

const [cmd, ...a] = process.argv.slice(2);

if (cmd === 'unpack') {
  const u = parse(a[0]);
  console.log(JSON.stringify({
    page: u.page, kernel: u.kernel.length, ramdisk: u.ramdisk.length, second: u.second.length,
    dt: u.dt.length, dt40: u.dt40, dt1632: u.dt1632,
    kaddr: '0x' + (u.kaddr >>> 0).toString(16), raddr: '0x' + (u.raddr >>> 0).toString(16),
    saddr: '0x' + (u.saddr >>> 0).toString(16), tags: '0x' + (u.tags >>> 0).toString(16),
    cmdline: u.cmdline.slice(0, 80),
  }, null, 1));
  fs.writeFileSync(a[0] + '.kernel', u.kernel);
  fs.writeFileSync(a[0] + '.ramdisk', u.ramdisk);
  if (u.dt.length) fs.writeFileSync(a[0] + '.dt', u.dt);
} else if (cmd === 'repack') {
  const [base, kf, dtf, out] = a;
  const u = parse(base);
  const dt = (dtf && dtf !== '-') ? fs.readFileSync(dtf) : u.dt;
  const img = build({
    page: u.page, kernel: fs.readFileSync(kf), ramdisk: u.ramdisk,
    second: u.second, dt, kaddr: u.kaddr, raddr: u.raddr, saddr: u.saddr,
    tags: u.tags, cmdline: u.cmdline + (u.cmdline ? '' : ''), osver: u.osver,
  });
  fs.writeFileSync(out, img);
  console.log('repacked', out, 'kernel', fs.statSync(kf).size, 'dt', dt.length, 'page', u.page, 'cmdline', JSON.stringify(u.cmdline.slice(0, 60)));
} else if (cmd === 'pack') {
  const [out, kf, rf, dtf, cmdline] = a;
  const img = build({
    page: PAGE_DEF, kernel: fs.readFileSync(kf), ramdisk: fs.readFileSync(rf),
    dt: dtf && dtf !== '-' ? fs.readFileSync(dtf) : Buffer.alloc(0),
    kaddr: 0x80008000, raddr: 0x82000000, saddr: 0x80f00000, tags: 0x81e00000,
    cmdline: cmdline || '', osver: 0,
  });
  fs.writeFileSync(out, img);
  console.log('packed', out);
} else {
  console.log('usage: unpack <img> | repack <base> <kernel> [dt|-] <out> | pack <out> <kernel> <ramdisk> [dt] [cmdline]');
}
