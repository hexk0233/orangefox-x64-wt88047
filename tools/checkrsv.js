// 校验 dtb 的 FDT 预留表里是否存在我们声明的 pstore 区
// usage: node tools/checkrsv.js <dtb> [addr] [size]
const fs = require('fs');
const [f, addrArg, sizeArg] = process.argv.slice(2);
const addr = addrArg ? BigInt(addrArg) : 0x8c400000n;
const size = sizeArg ? BigInt(sizeArg) : 0x100000n;
const b = fs.readFileSync(f);
if (b.readUInt32BE(0) !== 0xd00dfeed) { console.log('not dtb:', f); process.exit(1); }
const off = b.readUInt32BE(16);          // off_mem_rsvmap
let i = 0, found = false, list = [];
for (;;) {
  const a = b.readBigUInt64BE(off + i * 16);
  const s = b.readBigUInt64BE(off + i * 16 + 8);
  if (a === 0n && s === 0n) break;
  list.push('0x' + a.toString(16) + '/0x' + s.toString(16));
  if (a === addr && s === size) found = true;
  i++;
  if (i > 32) break;
}
console.log('rsv entries:', list.length ? list.join(', ') : '(empty)');
if (!found) {
  console.log('WARN: 期望 0x' + addr.toString(16) + '/0x' + size.toString(16) + ' 未出现在预留表');
  process.exit(0); // 只告警，不阻断构建
}
console.log('OK: pstore 保留区已在 FDT 预留表中');
