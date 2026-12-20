// Run with node test_top10_z.js after generating the web app.
'use strict';
const assert = require('assert').strict;
const html = require('fs').readFileSync(`${__dirname}/index.html`, 'utf8');
const script = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('// Initialize App'));

// Deterministic entropy only inside this isolated copy of the browser code.
let seed = 535;
const crypto = {getRandomValues(buf) {
    seed ^= seed << 13;
    seed ^= seed >>> 17;
    seed ^= seed << 5;
    buf[0] = seed;
    return buf;
}};
const app = new Function('globalThis', `${script}
    DRAWS_DATA = getAllDraws().filter(d => d.draw_id <= 1080);
    return {computeTop10ZStats, eligibleTop10Sums, computeElasticWindowModel,
        sampleElasticBipolarTop10ZPair, prioritizeTop10Pair, chooseDisjointSpecialPair,
        scoreMain, top10ShapeWeight};
`)({crypto});

const eligible = app.eligibleTop10Sums(app.computeTop10ZStats());
const sum = nums => nums.reduce((a, b) => a + b, 0);
const ranks = new Set();
const consecutive = new Set();
for (const w of [0, 10, 15, 20, 30, 50]) {
    const model = app.computeElasticWindowModel(w);
    assert.equal(sum([...model.recentSums.values()]), w);
    for (let i = 0; i < 250; i++) {
        const original = app.sampleElasticBipolarTop10ZPair(model, eligible);
        const mixed = app.prioritizeTop10Pair(original, eligible, model);
        assert.equal(sum(mixed.t1), mixed.target.sum);
        ranks.add(mixed.target.sum);
        assert.strictEqual(mixed.t2, mixed.target.sum < 90 ? original.t2 : original.t1);
        for (const {t1, t2} of [original, mixed]) {
            assert.equal(new Set([...t1, ...t2]).size, 10);
            assert.notEqual(sum(t1) < 90, sum(t2) < 90);
            for (const nums of [t1, t2]) {
                assert(nums.every((x, j) => x >= 1 && x <= 35 && (!j || x > nums[j-1])));
                assert(eligible.some(item => item.sum === sum(nums)));
                assert(app.scoreMain(nums).modelAccepted);
            }
        }
        mixed.t1.forEach((x, j) => { if (mixed.t1[j+1] === x+1) consecutive.add(x); });
        const [a, b] = app.chooseDisjointSpecialPair();
        assert(a >= 1 && a <= 12 && b >= 1 && b <= 12 && a !== b);
    }
}
assert.equal(ranks.size, 10);
assert.equal(consecutive.size, 34);

const model = app.computeElasticWindowModel(20);
const impossible = app.eligibleTop10Sums([{sum: 68}, {sum: 112}]);
assert.equal(app.sampleElasticBipolarTop10ZPair(model, impossible), null);
for (const value of [69, 90, 111]) {
    const only = app.eligibleTop10Sums([{sum: value, count: 1, sqsP25: 5, sqsP75: 5, hP25: 1, hP75: 1}]);
    const pair = app.sampleElasticBipolarTop10ZPair(model, only);
    const mixed = app.prioritizeTop10Pair(pair, only, model);
    assert.equal(mixed.bipolar, false);
    assert.equal(sum(mixed.t1), value);
    assert.equal(sum(mixed.t2), value);
    assert.equal(new Set([...mixed.t1, ...mixed.t2]).size, 10);
}
const stats = eligible[0];
const center = {sqs: stats.sqsMedian, entropy: stats.hMedian};
const far = app.top10ShapeWeight({sqs: 0, entropy: 0}, stats);
assert(far > 0 && far < app.top10ShapeWeight(center, stats));
console.log('PASS: 1,500 paired draws, all windows, 10 ranks, 34 adjacent pairs, single-side and gate limits');
