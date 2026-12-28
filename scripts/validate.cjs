const {
  fs,
  path
} = require('./runtime.cjs'), assert = require('node:assert');
module.exports = function check(folder, rows) {
  const files = fs.readdirSync(folder);
  assert.equal(files.length, 17);
  assert.equal(files.filter(s => s.endsWith('.ani')).length, 4);
  for (const row of rows) {
    const f = fs.readFileSync(path.join(folder, row.file)),
      pieces = [];
    if (row.rate) {
      assert.equal(f.toString('ascii', 0, 4), 'RIFF');
      assert.equal(f.readUInt32LE(4), f.length - 8);
      assert.equal(f.toString('ascii', 8, 12), 'ACON');
      let j = f.indexOf('fram') + 4;
      while (j < f.length) {
        assert.equal(f.toString('ascii', j, j + 4), 'icon');
        let len = f.readUInt32LE(j + 4);
        pieces.push(f.subarray(j + 8, j + 8 + len));
        j += 8 + len;
      }
      assert.equal(pieces.length, 12);
      assert(pieces.some(p => !p.equals(pieces[0])));
    } else pieces.push(f);
    // ANI frames carry four sizes (Windows' animated-cursor loader rejects five);
    // static CUR files keep all five, 96 px included.
    const list = row.rate ? [32, 48, 64, 128] : [32, 48, 64, 96, 128],
      hotIdx = row.rate ? [0, 1, 2, 4] : [0, 1, 2, 3, 4];
    for (let p of pieces) {
      assert.equal(p.readUInt16LE(2), 2);
      assert.equal(p.readUInt16LE(4), list.length);
      for (let [i, n] of list.entries()) {
        const j = 6 + i * 16,
          x = p[j + 4],
          y = p[j + 6],
          off = p.readUInt32LE(j + 12) + 40;
        assert.deepEqual([p[j], p[j + 1], x, y], [n, n, ...row.hots[hotIdx[i]]]);
        assert(x < n && y < n);
        const a = p[off + 4 * ((n - 1 - y) * n + x) + 3];
        if (!(a >= 40)) throw Error(row.file + ' ' + n + ' px 点击点透明，检查 marker.png 并校正 hotspots');
      }
    }
  }
};
