'use strict';
const createEngine = require('./top10_engine');
const duel = require('./top10_duel');
const seed = duel.rules.seed;
const app = createEngine(seed);
const args = process.argv.slice(2);
const official = args[0] === '--duel';
const prospective = official || args[0] === '--prospective';
const adaptive = prospective || args[0] === '--adaptive';
if (adaptive) args.shift();
const tracking = adaptive && require('./top10_tracking');
if (official && args[0] === '--stdin') args.shift();
if (prospective && !official && args.length !== 1) throw new Error('Usage: ./xstk.sh top10-qa --prospective report.json');
const source = official ? require('./reports/top10_adaptive_1084.json') :
    prospective && JSON.parse(require('fs').readFileSync(args.shift(), 'utf8'));
const lock = source && source.lock;
if (prospective) tracking.verify(app, lock, source.lockDigest);
// The original 1084 report predates lockDigest. Never silently downgrade it
// to a different, unregistered budget. Other runs are descriptive only.
const registered = official || (prospective && lock.last + 1 === duel.rules.first &&
    (!source.lockDigest || lock.pairsPerSum === duel.rules.pairsPerSum));
if (registered) duel.verifyProtocol(lock, require('./reports/top10_protocol_1084.json'));
const repeats = prospective ? lock.pairsPerSum : args.length ? Number(args.shift()) : 8;
if (!Number.isSafeInteger(repeats) || repeats < 1 || args.length) {
    throw new Error('Usage: ./xstk.sh top10-qa [--adaptive] [pairs per sum] | --prospective report.json | --duel');
}
const windows = adaptive ? [20] : Array.from({length: 11}, (_, i) => i * 5);
const grid = windows.map(W => ({W, rows: []}));
const opportunities = [];
const combinations = new Map();
const mean = xs => xs.reduce((a, b) => a + b, 0) / xs.length;
const overlap = (nums, set) => nums.reduce((n, b) => n + set.has(b), 0);
// Two masks: a JS bitwise operation alone cannot represent all 35 balls.
const low = nums => nums.reduce((mask, b) => b <= 32 ? mask | (1 << (b - 1)) : mask, 0);
const high = nums => nums.reduce((mask, b) => b > 32 ? mask | (1 << (b - 33)) : mask, 0);

function setsForSum(sum) {
    if (combinations.has(sum)) return combinations.get(sum);
    const sets = app.top10SetsForSum(sum);
    for (const t of sets) {
        t.lo = low(t.nums);
        t.hi = high(t.nums);
    }
    combinations.set(sum, sets);
    return sets;
}

// Integrate over all possible first tickets. Only the opposite ticket is simulated.
// P(T | sum, fixed) is proportional to shape(T) times the product of ball weights
// (v2.9: shape alone). No QR-ineligible or overlapping set contributes to either law.
function measure(target, eligible, model, actual, hot, row, mass, blend, risk) {
    const sets = setsForSum(target.sum);
    for (const t of sets) {
        t.bias = model.W ? t.base * Math.exp(t.nums.reduce((x, b) => x + model.logProbs[b], 0)) : t.base;
        t.hot = overlap(t.nums, hot);
        if (adaptive) t.blend = t.base * Math.exp(t.nums.reduce((x, b) => x + blend[b], 0));
        if (risk) t.baseMass = t.biasMass = t.blendMass = t.adaptiveMass = t.hardMass = 0;
    }
    for (let i = 0; i < repeats; i++) {
        const pair = app.sampleElasticBipolarTop10ZPair(model, eligible);
        if (!pair) throw new Error(`No original pair: #${row.id} W${model.W}`);
        const fixed = app.fixedTop10Ticket(pair, target.sum);
        const lo = low(fixed), hi = high(fixed);
        const hits = overlap(fixed, actual);
        row.fixed3 += mass * (hits >= 3);
        row.fixed4 += mass * (hits >= 4);
        let p = 0, q = 0, p3 = 0, q3 = 0, p4 = 0, q4 = 0, p5 = 0, q5 = 0, ph = 0, qh = 0;
        let best = null, blendTotal = 0, blend3 = 0, softTotal = 0, soft3 = 0;
        for (const t of sets) {
            if ((lo & t.lo) || (hi & t.hi)) continue;
            p += t.base;
            q += t.bias;
            ph += t.base * t.hot;
            if (adaptive) {
                if (app.betterTop10Candidate(t, best)) best = t;
                blendTotal += t.blend;
                softTotal += t.soft;
            }
            qh += t.bias * t.hot;
            if (t.hits < 3) continue;
            if (adaptive) {
                blend3 += t.blend;
                soft3 += t.soft;
            }
            p3 += t.base;
            q3 += t.bias;
            if (t.hits < 4) continue;
            p4 += t.base;
            q4 += t.bias;
            if (t.hits === 5) { p5 += t.base; q5 += t.bias; }
        }
        if (!(p > 0 && q > 0)) throw new Error(`Empty conditional support: #${row.id}, sum ${target.sum}`);
        row.base3 += mass * p3 / p;
        row.bias3 += mass * q3 / q;
        row.base4 += mass * p4 / p;
        row.bias4 += mass * q4 / q;
        row.base5 += mass * p5 / p;
        row.bias5 += mass * q5 / q;
        row.baseHot += mass * ph / p;
        row.biasHot += mass * qh / q;
        if (adaptive) {
            row.blend3 += mass * blend3 / blendTotal;
            row.adaptive3 += mass * soft3 / softTotal;
            row.hard3 += mass * (best.hits >= 3);
        }
        if (risk) {
            // Marginalize the first ticket over exactly the same fixed-ticket
            // samples for each policy. No observed hits enter this calculation.
            best.hardMass += mass;
            for (const t of sets) {
                if ((lo & t.lo) || (hi & t.hi)) continue;
                t.baseMass += mass * t.base / p;
                t.biasMass += mass * t.bias / q;
                t.blendMass += mass * t.blend / blendTotal;
                t.adaptiveMass += mass * t.soft / softTotal;
            }
        }
    }
    if (risk) for (const t of sets) risk.add(t);
}

const cutoff = prospective ? lock.last : app.CALIBRATION_LAST_DRAW;
const targets = app.draws.filter(d => d.draw_id > cutoff).reverse();
if (registered) duel.verifyPublishedDraws(targets);
if (!adaptive && targets.length < 2) throw new Error('Need at least two draws after SQS calibration');
const forecasts = new Map();
const state = adaptive && app.replayTop10(app.draws, (draw, experts, gain) => {
    if (draw.draw_id > cutoff) forecasts.set(draw.draw_id, {experts, gain});
});
for (const draw of targets) {
    app.before(draw.draw_id, registered ? seed + draw.draw_id : undefined);
    const ranked = app.computeTop10ZStats();
    const eligible = app.eligibleTop10Sums(ranked);
    if (!eligible.length) throw new Error(`No eligible sum before #${draw.draw_id}`);
    const nums = [draw.num1, draw.num2, draw.num3, draw.num4, draw.num5].map(Number).sort((a, b) => a - b);
    const actual = new Set(nums);
    const result = app.scoreMain(nums);
    const match = eligible.find(t => t.sum === result.sum);
    if (match) opportunities.push({id: draw.draw_id, sum: match.sum, rank: ranked.indexOf(match) + 1, gate: result.modelAccepted});
    for (const target of eligible) {
        for (const t of setsForSum(target.sum)) {
            if (adaptive) app.scoreTop10Candidate(t, target, forecasts.get(draw.draw_id).experts);
            else t.base = app.top10ShapeWeight(t.score, target);
            t.hits = overlap(t.nums, actual);
        }
    }
    for (const {W, rows} of grid) {
        const model = app.computeElasticWindowModel(W);
        const blend = adaptive && app.top10Blend(app.computeElasticWindowModel(10), model);
        const hot = new Set(Array.from({length: 35}, (_, i) => i + 1)
            .sort((a, b) => model.logProbs[b] - model.logProbs[a]).slice(0, 8));
        const total = eligible.reduce((n, t) => n + app.top10SumWeight(t, model), 0);
        const row = {id: draw.draw_id, sumHit: match ? app.top10SumWeight(match, model) / total : 0,
            fixed3: 0, fixed4: 0, base3: 0, bias3: 0, base4: 0, bias4: 0,
            base5: 0, bias5: 0, baseHot: 0, biasHot: 0, blend3: 0, adaptive3: 0, hard3: 0};
        const risk = registered && duel.lossBounds();
        for (const target of eligible) {
            measure(target, eligible, model, actual, hot, row, app.top10SumWeight(target, model) / total / repeats, blend, risk);
        }
        if (risk) row.bounds = risk.values();
        // Disjoint tickets cannot both match >=3 of the same five balls.
        row.delta3 = row.bias3 - row.base3;
        rows.push(row);
    }
}

if (adaptive) {
    const report = tracking.report(app, grid[0].rows, forecasts, state, repeats, lock);
    if (registered) {
        const rows = grid[0].rows;
        report.duel = duel.assess(report, rows);
        report.duel.trials = rows.map((r, i) => ({
            id: r.id, result: duel.outcome(targets[i]), logGain: forecasts.get(r.id).gain,
            basePair3: r.base3 + r.fixed3,
            delta3: Object.fromEntries(duel.rules.modes.map(mode => [mode, r[mode + '3'] - r.base3])),
            bounds: Object.fromEntries(duel.rules.modes.map((mode, m) => [mode, r.bounds[m]]))
        }));
    }
    console.log(JSON.stringify(report, null, 2));
} else {
    console.log(JSON.stringify(gridReport(), null, 2));
}

function gridReport() {
    // Resample dates jointly across W, not individual generated pairs.
    const n = targets.length;
    const block = Math.min(10, Math.floor(n / 2));
    const iterations = 3000;
    const rng = createEngine(954);
    const deltas = grid.map(g => mean(g.rows.map(r => r.delta3)));
    const errors = [];
    for (let i = 0; i < iterations; i++) {
        const sums = new Float64Array(grid.length);
        for (let j = 0; j < n; j += block) {
            const start = Math.floor(rng.secureUniform01() * n);
            for (let k = 0; k < block && j + k < n; k++) {
                const idx = (start + k) % n;
                for (let w = 0; w < grid.length; w++) sums[w] += grid[w].rows[idx].delta3;
            }
        }
        errors.push(Math.max(...deltas.map((d, w) => Math.abs(sums[w] / n - d))));
    }
    const radius = errors.sort((a, b) => a - b)[Math.ceil(iterations * 0.95) - 1];
    const split = Math.floor(n / 2);
    const summary = grid.map(({W, rows}, w) => {
        const avg = key => mean(rows.map(r => r[key]));
        const ticket = mode => ({ticket3: avg(mode + '3'), pair3: avg(mode + '3') + avg('fixed3'),
            pair4: avg(mode + '4') + avg('fixed4'), ticket5: avg(mode + '5'),
            ticket5Special: avg(mode + '5') / 12, meanTop8Balls: W ? avg(mode + 'Hot') : null});
        const diff = rows.map(r => r.delta3);
        return {W, expectedSumHits: avg('sumHit') * n, fixed3: avg('fixed3'), v29: ticket('base'), bias: ticket('bias'),
            delta3: deltas[w], simultaneous95: W ? [deltas[w] - radius, deltas[w] + radius] : [0, 0],
            deltaFirst: mean(diff.slice(0, split)), deltaLast: mean(diff.slice(split))};
    });
    return {first: targets[0].draw_id, last: targets[n-1].draw_id, n, secondHalf: targets[split].draw_id,
        seed, pairsPerSum: repeats, block, iterations, opportunities, summary};
}
