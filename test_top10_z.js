// Run with node test_top10_z.js after generating the web app.
'use strict';
const assert = require('assert').strict;
const createEngine = require('./top10_engine');
const app = createEngine(535);
app.before(1081);

const eligible = app.eligibleTop10Sums(app.computeTop10ZStats());
const sum = nums => nums.reduce((a, b) => a + b, 0);
const coverage = ['mixed', 'bias'].map(mode => ({mode, ranks: new Set(), consecutive: new Set()}));
for (let w = 0; w <= 50; w += 5) {
    const model = app.computeElasticWindowModel(w);
    assert.equal(sum([...model.recentSums.values()]), w);
    for (let i = 0; i < 250; i++) {
        const original = app.sampleElasticBipolarTop10ZPair(model, eligible);
        const pairs = [original];
        for (const {mode, ranks, consecutive} of coverage) {
            const pair = app.prioritizeTop10Pair(original, eligible, model, mode);
            assert.equal(sum(pair.t1), pair.target.sum);
            assert.strictEqual(pair.t2, pair.target.sum < 90 ? original.t2 : original.t1);
            ranks.add(pair.target.sum);
            pair.t1.forEach((x, j) => { if (pair.t1[j+1] === x+1) consecutive.add(x); });
            pairs.push(pair);
        }
        for (const {t1, t2} of pairs) {
            assert.equal(new Set([...t1, ...t2]).size, 10);
            assert.notEqual(sum(t1) < 90, sum(t2) < 90);
            for (const nums of [t1, t2]) {
                assert(nums.every((x, j) => x >= 1 && x <= 35 && (!j || x > nums[j-1])));
                assert(eligible.some(item => item.sum === sum(nums)));
                assert(app.scoreMain(nums).modelAccepted);
            }
        }
        const [a, b] = app.chooseDisjointSpecialPair();
        assert(a >= 1 && a <= 12 && b >= 1 && b <= 12 && a !== b);
    }
}
for (const {ranks, consecutive} of coverage) {
    assert.equal(ranks.size, 10);
    assert.equal(consecutive.size, 34);
}

const model = app.computeElasticWindowModel(20);
const impossible = app.eligibleTop10Sums([{sum: 68}, {sum: 112}]);
assert.equal(app.sampleElasticBipolarTop10ZPair(model, impossible), null);
for (const value of [69, 90, 111]) {
    const only = app.eligibleTop10Sums([{sum: value, count: 1, sqsP25: 5, sqsP75: 5, hP25: 1, hP75: 1}]);
    const pair = app.sampleElasticBipolarTop10ZPair(model, only);
    for (const mode of ['mixed', 'bias', 'blend', 'adaptive', 'hard']) {
        const mixed = app.prioritizeTop10Pair(pair, only, model, mode);
        assert.equal(mixed.bipolar, false);
        assert.equal(sum(mixed.t1), value);
        assert.equal(sum(mixed.t2), value);
        assert.equal(new Set([...mixed.t1, ...mixed.t2]).size, 10);
    }
}
const stats = eligible[0];
const center = {sqs: stats.sqsMedian, entropy: stats.hMedian};
const far = app.top10ShapeWeight({sqs: 0, entropy: 0}, stats);
assert(far > 0 && far < app.top10ShapeWeight(center, stats));

// Sum 23 from 1..7 omits exactly (1,4) or (2,3). A 3x weight on 1
// gives the second set probability 3/4, not 1/2 or a sequential-draw ratio.
const weights = new Float64Array(36);
weights[1] = Math.log(3);
const balls = [1, 2, 3, 4, 5, 6, 7];
assert.equal(app.weightedSumSampler(balls, 14, weights), null);
const sample = app.weightedSumSampler(balls, 23, weights);
let count = 0;
for (let i = 0; i < 10000; i++) {
    const ticket = sample();
    assert.equal(sum(ticket), 23);
    count += ticket.includes(1);
}
assert(Math.abs(count / 10000 - 0.75) < 0.02);

const off = app.computeElasticWindowModel(0);
const original = app.sampleElasticBipolarTop10ZPair(off, eligible);
assert.deepEqual(createEngine(42).prioritizeTop10Pair(original, eligible, off, 'bias'),
    createEngine(42).prioritizeTop10Pair(original, eligible, off));
console.log('PASS: 2,750 paired draws, 11 windows, 10 ranks, 34 adjacent pairs, gate limits, exact-sum weights and W0');
