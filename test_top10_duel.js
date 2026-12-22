'use strict';
const assert = require('assert').strict;
const {spawnSync} = require('child_process');
const {readFileSync, writeFileSync, mkdtempSync, mkdirSync, copyFileSync, rmdirSync} = require('fs');
const {tmpdir} = require('os');
const duel = require('./top10_duel');
const createEngine = require('./top10_engine');
const {lock} = require('./reports/top10_adaptive_1084.json');
const protocol = require('./reports/top10_protocol_1084.json');
const close = (x, y) => assert(Math.abs(x - y) < 1e-11, `${x} != ${y}`);

// Feed the build interface a frozen page plus synthetic results. Do not touch
// local data or depend on the current number of rows beyond the anchor.
const page = readFileSync(`${__dirname}/index.html`, 'utf8');
const prefix = require('./vietlott_535.json').filter(d => d.draw_id <= lock.last);
const future = (id, nums, special) => ({draw_id: id, draw_code: String(id).padStart(5, '0'),
    num1: nums[0], num2: nums[1], num3: nums[2], num4: nums[3], num5: nums[4], special});
const first = future(1085, lock.nextHard.t1, lock.nextHard.special[0]);
const second = future(1086, [2, 7, 10, 32, 35], 8);
const sandbox = mkdtempSync(`${tmpdir()}/top10-duel-`);
process.on('exit', () => rmdirSync(sandbox, {recursive: true}));
mkdirSync(`${sandbox}/reports`);
for (const file of ['top10_engine.js', 'top10_qa.js', 'top10_duel.js', 'top10_tracking.js',
    'reports/top10_adaptive_1084.json', 'reports/top10_protocol_1084.json']) {
    copyFileSync(`${__dirname}/${file}`, `${sandbox}/${file}`);
}
function run(draws, error) {
    const input = page.replace(/const BASE_DRAWS = .*;$/m, () => `const BASE_DRAWS = ${JSON.stringify(draws)};`);
    const run = spawnSync(process.execPath, ['top10_qa.js', '--duel', '--stdin'], {cwd: sandbox, input, encoding: 'utf8'});
    if (error) {
        assert.notEqual(run.status, 0);
        assert.match(run.stderr, error);
        return;
    }
    assert.equal(run.status, 0, run.stderr);
    return JSON.parse(run.stdout);
}
const pending = run(prefix);
assert.equal(pending.duel.decision, 'pending');
assert.equal(pending.recentCount, 0);
assert.equal(pending.recentLogGain, null);
const one = run([...prefix, first]);
assert.equal(one.duel.decision, 'keep');
assert.equal(one.recentCount, 1);
close(one.recentLogGain, one.logGainVsUniform);
assert.deepEqual(one.referenceHits, [{main: 5, special: true}, {main: 0, special: false}]);
const changed = {...first, num1: 1};
const alternative = run([...prefix, changed]);
assert.deepEqual(alternative.duel.trials[0].bounds, one.duel.trials[0].bounds);
assert.notEqual(alternative.logGainVsUniform, one.logGainVsUniform);
run([{...prefix[0], special: prefix[0].special % 12 + 1}, ...prefix.slice(1)], /changed/);
run([...prefix, second], /thứ tự/);
run([...prefix, first, first], /thứ tự/);
run([...prefix, second, first], /thứ tự/);
run([...prefix, {...first, num1: first.num2}], /không hợp lệ/);
run([...prefix, {...first, special: 0}], /Invalid special/);
run([...prefix, {...first, special: 13}], /Invalid special/);
writeFileSync(`${sandbox}/reports/top10_duel_1084.json`, JSON.stringify(one));
assert.deepEqual(run([...prefix, first]), one);
run(prefix, /Published draw/);
run([...prefix, changed], /Published draw/);
const two = run([...prefix, first, second]);
assert.equal(two.n, 2);
assert.deepEqual(two.duel.trials[0], one.duel.trials[0]);
close(two.logGainVsUniform, one.logGainVsUniform + two.duel.trials[1].logGain);
assert.deepEqual(two.referenceHits, one.referenceHits);
for (const c of two.comparisons) {
    close(c.deltaFirst, one.comparisons.find(x => x.mode === c.mode).delta3);
    close(c.pair3 - two.v29.pair3, c.delta3);
    assert.equal(c.simultaneous95, null);
}
for (const [m, {mode, logE}] of two.duel.cases.entries()) {
    const z = two.duel.trials.map(t => t.delta3[mode] / t.bounds[mode]);
    const products = protocol.fractions.map(f => (1 + f * z[0]) * (1 + f * z[1]));
    close(Math.exp(logE), products.reduce((a, b) => a + b, 0) / products.length);
    close(two.comparisons[m].delta3, (two.duel.trials[0].delta3[mode] + two.duel.trials[1].delta3[mode]) / 2);
}
assert.throws(() => createEngine(0), /Seed/);
assert.throws(() => duel.verifyProtocol(lock, {...protocol, seed: 777}), /protocol changed/);
assert.throws(() => duel.verifyProtocol(lock, {...protocol, minimum: 1}), /protocol changed/);
assert.throws(() => duel.verifyProtocol(lock, {...protocol, evaluator: 'altered'}), /protocol changed/);
assert.throws(() => duel.verifyProtocol({...lock, pairsPerSum: 1}, protocol), /anchor/);

// Both lost tickets share the last possible triple (33,34,35). Dropping or
// overwriting that cell would underestimate the maximum possible downside.
const bounds = duel.lossBounds();
for (const [a, b] of [[1, 2], [3, 4]]) {
    bounds.add({nums: [a, b, 33, 34, 35], baseMass: 0.012, biasMass: 0.01,
        adaptiveMass: 0.012, blendMass: 0.008, hardMass: 0});
}
const limits = bounds.values();
close(limits[0], 0.04);
close(limits[1], 0.08);
close(limits[3], 0.24);
const row = (value, i) => ({id: 1085 + i, base3: 0.01, bias3: 0.01 + value, blend3: 0.01,
    hard3: 0.01, adaptive3: 0.01, bounds: [0.01, 0.01, 0.01, 0.01]});
const paired = [row(0.005, 0), row(-0.01, 1)];
const expected = duel.rules.fractions.reduce((s, f) => s + (1 + f * 0.5) * (1 - f), 0) / duel.rules.fractions.length;
close(Math.exp(duel.logEvidence(paired, 0)), expected);
assert.throws(() => duel.logEvidence([row(-0.011, 0)], 0), /bound/);

// A large positive lift cannot bypass the minimum sample, the full law, the
// paired confidence interval or the evidence threshold. Only flag for review.
function decision(n, gain, lower, effect = 0.01, mode = 'adaptive', bound = 0.01) {
    const rows = Array.from({length: n}, (_, i) => ({...row(0, i),
        [mode + '3']: 0.01 + effect, bounds: Array(4).fill(bound)}));
    return duel.assess({status: 'prospective', n, logGainVsUniform: gain,
        comparisons: [{mode, delta3: effect, simultaneous95: [lower, 0.03]}]}, rows).decision;
}
assert.equal(decision(99, 4, 0.001), 'keep');
assert.equal(decision(100, 0, 0.001), 'keep');
assert.equal(decision(100, 4, 0), 'keep');
assert.equal(decision(100, 4, 0.00001, 0.00005, 'bias', 0.00005), 'keep');
assert.equal(decision(100, 4, 0.00001, 0.0002), 'keep');
assert.equal(decision(100, 4, 0.001), 'review');
assert.equal(decision(100, -1, 0.001, 0.01, 'blend'), 'review');
const sustained = value => duel.logEvidence(Array.from({length: 40000}, (_, i) => row(value, i)), 0);
assert.equal(sustained(0), 0);
const negative = sustained(-0.01), positive = sustained(0.01);
assert(Number.isFinite(negative) && negative < -750);
assert(Number.isFinite(positive) && positive > 750);
assert.throws(() => duel.assess({status: 'retrospective', n: 0}, []), /sequence/);
console.log('PASS: locked prefix, pending, two synthetic draws, reference hits, gaps, bounds, sequential evidence and gates');
