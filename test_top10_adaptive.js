'use strict';
const assert = require('assert').strict;
const createEngine = require('./top10_engine');
const tracking = require('./top10_tracking');
const app = createEngine(535);
const prefix = app.draws.filter(d => d.draw_id <= 1080);
const state = app.replayTop10(prefix);
const close = (x, y, tol = 1e-10) => assert(Math.abs(x - y) < tol, `${x} != ${y}`);

// The score for 1081 must use exactly the posterior after 1080, even if future
// values change. New observations should move the posterior, not reset it.
let prior, priorGain;
app.replayTop10(app.draws, (d, experts, gain) => {
    if (d.draw_id === 1081) { prior = experts; priorGain = gain; }
});
assert.deepEqual(prior, state.experts);
const actual = app.draws.find(d => d.draw_id === 1081);
const main = [actual.num1, actual.num2, actual.num3, actual.num4, actual.num5];
const masses = prior.map(e => main.reduce((p, n) => p * e.weights[n], e.share) / e.e[5]);
const p = masses.reduce((a, b) => a + b, 0);
close(priorGain, Math.log(324632 * p));
const next = app.replayTop10([actual, ...prefix]);
next.experts.forEach((e, i) => close(e.share, 0.98 * masses[i] / p + 0.02 * (i ? 1/12 : 0.5)));
assert.throws(() => app.replayTop10(prefix.slice(0, 19)), /20/);
assert.throws(() => app.replayTop10(prefix.slice().reverse()), /thứ tự/);
assert.throws(() => app.replayTop10([{...actual, num1: actual.num2}, ...prefix]), /không hợp lệ/);

// Independently sum the joint law over every possible real draw, NOT just QR
// draws, and compare with the O(5 * experts) formula on a nonuniform mixture.
const ticket = [1, 6, 23, 32, 35];
const set = new Set(ticket);
let mass = 0, win = 0;
for (let a = 1; a <= 31; a++)
for (let b = a + 1; b <= 32; b++)
for (let c = b + 1; c <= 33; c++)
for (let d = c + 1; d <= 34; d++)
for (let f = d + 1; f <= 35; f++) {
    let prob = 0;
    for (const {share, weights: w, e} of prior) prob += share * w[a]*w[b]*w[c]*w[d]*w[f] / e[5];
    mass += prob;
    if (set.has(a) + set.has(b) + set.has(c) + set.has(d) + set.has(f) >= 3) win += prob;
}
close(mass, 1);
close(app.top10HitUtility(ticket, prior), win, 1e-12);
close(app.top10HitUtility(ticket, [app.top10Component(new Float64Array(36).fill(1), 1)]), 4501 / 324632);

// Check the optimizer against independent enumeration of the 30 remaining balls.
app.before(1081);
const model = app.computeElasticWindowModel(20);
const eligible = app.eligibleTop10Sums(app.computeTop10ZStats());
const original = app.sampleElasticBipolarTop10ZPair(model, eligible);
const hard = app.prioritizeTop10Pair(original, eligible, model, 'hard');
const free = Array.from({length: 35}, (_, i) => i + 1).filter(b => !hard.t2.includes(b));
let best = 0, valid = 0;
for (let a = 0; a < 26; a++)
for (let b = a + 1; b < 27; b++)
for (let c = b + 1; c < 28; c++)
for (let d = c + 1; d < 29; d++)
for (let f = d + 1; f < 30; f++) {
    if (free[a]+free[b]+free[c]+free[d]+free[f] !== hard.target.sum) continue;
    const nums = [free[a], free[b], free[c], free[d], free[f]];
    if (!app.scoreMain(nums).modelAccepted) continue;
    valid++;
    best = Math.max(best, app.top10HitUtility(nums, prior));
}
assert.equal(hard.candidates, valid);
close(app.top10HitUtility(hard.t1, prior), best, 1e-14);
for (const mode of ['blend', 'adaptive', 'hard']) {
    const pair = app.prioritizeTop10Pair(original, eligible, model, mode);
    assert.equal(new Set([...pair.t1, ...pair.t2]).size, 10);
    assert.strictEqual(pair.t2, pair.target.sum < 90 ? original.t2 : original.t1);
    assert.equal(app.scoreMain(pair.t1).sum, pair.target.sum);
    assert(app.scoreMain(pair.t1).modelAccepted);
}
const lock = tracking.snapshot(app, 1080, 8);
tracking.verify(app, lock);
assert.throws(() => tracking.verify(app, {...lock, history: 'changed'}), /changed/);
assert.throws(() => tracking.verify(app, {...lock, engine: 'changed'}), /changed/);
assert.throws(() => tracking.verify(app, {...lock, nextHard: {...lock.nextHard, t1: main}}), /changed/);
console.log('PASS: causal prior, posterior, 324632 outcomes, exact optimum, 3 modes, prefix and prediction lock');
