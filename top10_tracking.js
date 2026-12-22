'use strict';
const {createHash} = require('crypto');
const createEngine = require('./top10_engine');
const {modes} = require('./top10_duel').rules;
const mean = xs => xs.reduce((s, x) => s + x, 0) / xs.length;
const digest = value => createHash('sha256').update(JSON.stringify(value)).digest('hex');

// Anchor the embedded model, data prefix and one reproducible illustration. The
// illustration is not used to update the learner, or to select the best result.
function snapshot(app, last, pairsPerSum) {
    const prefix = app.draws.filter(d => d.draw_id <= last);
    if (last < app.CALIBRATION_LAST_DRAW || prefix.length !== last ||
        prefix.some((d, i) => d.draw_id !== last - i)) throw new Error('Incomplete history prefix');
    const demo = createEngine(535 + last);
    demo.before(last + 1);
    const sums = demo.eligibleTop10Sums(demo.computeTop10ZStats());
    const model = demo.computeElasticWindowModel(20);
    const original = demo.sampleElasticBipolarTop10ZPair(model, sums);
    if (!original) throw new Error('Cannot sample reference pair');
    const {t1, t2, candidates} = demo.prioritizeTop10Pair(original, sums, model, 'hard');
    const special = demo.chooseDisjointSpecialPair();
    return {last, pairsPerSum, engine: app.engineHash, history: digest(prefix),
        nextHard: {id: last + 1, t1, t2, special, candidates}};
}

function verify(app, lock, lockDigest) {
    for (const d of app.draws) {
        if (!Number.isInteger(d.special) || d.special < 1 || d.special > 12) {
            throw new Error(`Invalid special at #${d.draw_id}`);
        }
    }
    if (!lock || !Number.isSafeInteger(lock.last) || !Number.isSafeInteger(lock.pairsPerSum) ||
        lock.pairsPerSum < 1 || lock.engine !== app.engineHash ||
        (lockDigest !== undefined && lockDigest !== digest(lock)) ||
        digest(lock) !== digest(snapshot(app, lock.last, lock.pairsPerSum))) {
        throw new Error('Frozen model, history or reference pair changed');
    }
}

// Circular, paired block bootstrap. Bonferroni over four comparisons to v2.9;
// a separate radius keeps the high-variance hard maximum from swamping soft modes.
function intervals(diff) {
    const n = diff[0].length, block = 10, iterations = 4000;
    if (n < 2 * block) return modes.map(() => null);
    const rng = createEngine(954);
    const centers = diff.map(mean);
    const errors = modes.map(() => []);
    for (let r = 0; r < iterations; r++) {
        const sums = new Float64Array(modes.length);
        for (let j = 0; j < n; j += block) {
            const start = Math.floor(rng.secureUniform01() * n);
            for (let k = 0; k < block && j + k < n; k++) {
                for (let m = 0; m < modes.length; m++) sums[m] += diff[m][(start + k) % n];
            }
        }
        centers.forEach((center, m) => errors[m].push(Math.abs(sums[m] / n - center)));
    }
    return centers.map((center, m) => {
        const radius = errors[m].sort((a, b) => a - b)[Math.ceil(iterations * (1 - 0.05 / modes.length)) - 1];
        return [center - radius, center + radius];
    });
}

function report(app, rows, forecasts, state, repeats, lock) {
    const n = rows.length, half = Math.floor(n / 2);
    const result = {
        status: lock ? (n ? 'prospective' : 'pending') : 'retrospective',
        lock: lock || snapshot(app, app.draws[0].draw_id, repeats),
        n, first: n ? rows[0].id : null, last: n ? rows[n-1].id : null,
        nextShares: Object.fromEntries(state.experts.map((e, i) => [app.TOP10_EXPERT_NAMES[i], e.share])),
        recentLogGain: state.logGain, recentCount: state.recentCount
    };
    result.lockDigest = digest(result.lock);
    if (lock) {
        result.recentCount = Math.min(n, 100);
        result.recentLogGain = n ? rows.slice(-100).reduce((s, r) => s + forecasts.get(r.id).gain, 0) : null;
    }
    if (!n) return result;
    if (lock) {
        const draw = app.draws[n - 1];
        if (draw.draw_id !== lock.nextHard.id) throw new Error('Missing first draw after lock');
        const actual = [draw.num1, draw.num2, draw.num3, draw.num4, draw.num5];
        result.referenceHits = [lock.nextHard.t1, lock.nextHard.t2].map((t, i) => ({
            main: t.filter(b => actual.includes(b)).length, special: lock.nextHard.special[i] === draw.special
        }));
    }
    result.logGainVsUniform = rows.reduce((s, r) => s + forecasts.get(r.id).gain, 0);
    result.fixed3 = mean(rows.map(r => r.fixed3));
    const base = mean(rows.map(r => r.base3));
    result.v29 = {ticket3: base, pair3: base + result.fixed3};
    const diff = modes.map(mode => rows.map(r => r[mode + '3'] - r.base3));
    const bounds = intervals(diff);
    result.comparisons = modes.map((mode, m) => {
        const delta3 = mean(diff[m]);
        return {mode, ticket3: base + delta3, pair3: result.v29.pair3 + delta3, delta3,
            simultaneous95: bounds[m], deltaFirst: half ? mean(diff[m].slice(0, half)) : null,
            deltaLast: half ? mean(diff[m].slice(half)) : null};
    });
    return result;
}

module.exports = {verify, report, snapshot};
