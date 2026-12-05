// arm64 Image 的 text_offset(header+8, u64 LE) 决定真实装载地址；
// 把它换算成 kernel_addr(0x80000000+text_offset) 写回每个 boot 镜像 header 的 offset 12。
// usage: node tools/fixkaddr.js <raw Image> <boot1> [boot2 ...]
const fs = require('fs');
const [img, ...files] = process.argv.slice(2);
if (!img || !files.length) { console.error('usage: fixkaddr.js <Image> <boot...>'); process.exit(2); }
const raw = fs.readFileSync(img);
const textOff = Number(raw.readBigUInt64LE(8));
const ka = (0x80000000 + textOff) >>> 0;
console.log('Image text_offset 0x' + textOff.toString(16), '=> kernel_addr 0x' + ka.toString(16));
for (const f of files) {
  const b = fs.readFileSync(f);
  if (b.slice(0, 8).toString('ascii') !== 'ANDROID!') { console.log(f, 'not boot image, skip'); continue; }
  const old = b.readUInt32LE(12);
  b.writeUInt32LE(ka >>> 0, 12);
  fs.writeFileSync(f, b);
  console.log(f, 'kernel_addr 0x' + (old >>> 0).toString(16), '-> 0x' + ka.toString(16));
}
