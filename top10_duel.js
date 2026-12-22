'use strict';
const {createHash} = require('crypto');
const {existsSync, readFileSync} = require('fs');

const rules = {
    anchor: '71c7cc70a29416ca2a8143274a213d884bae10f694be132185b3876ac027bdc3',
    baseline: 'v2.9 W20', modes: ['bias', 'blend', 'adaptive', 'hard'],
    first: 1085, minimum: 100, pairsPerSum: 24, seed: 535,
    fractions: [0.025, 0.05, 0.1, 0.25, 0.5, 0.75],
    alpha: 0.05, minLift: 0.0001, forecastModes: ['adaptive', 'hard'], minLikelihoodRatio: 20
};
const threshold = rules.modes.length / rules.alpha;

// Freeze the Node-side scoring code too. The existing lock already pins the
// browser engine, prefix and illustrative pair; these files were not in it.
function protocol() {
    const hash = createHash('sha256');
    for (const name of ['top10_engine.js', 'top10_qa.js', 'top10_tracking.js', 'top10_duel.js']) {
        hash.update(name).update(readFileSync(`${__dirname}/${name}`, 'utf8').replace(/\r\n/g, '\n'));
    }
    return {...rules, evaluator: hash.digest('hex')};
}

function verifyProtocol(lock, registered) {
    const anchor = createHash('sha256').update(JSON.stringify(lock)).digest('hex');
    if (anchor !== rules.anchor || lock.last + 1 !== rules.first || lock.pairsPerSum !== rules.pairsPerSum) {
        throw new Error('Wrong draw 1084 anchor or sampling budget');
    }
    if (JSON.stringify(registered) !== JSON.stringify(protocol())) {
        throw new Error('Scoring protocol changed; do not restart the existing duel');
    }
}

const outcome = d => [d.num1, d.num2, d.num3, d.num4, d.num5, d.special];

// Recompute all scores, never carry over evidence. Only the outcomes of
// already published trials constrain the next run (including the special).
function verifyPublishedDraws(targets) {
    const path = `${__dirname}/reports/top10_duel_1084.json`;
    if (!existsSync(path)) return;
    const {n, duel} = JSON.parse(readFileSync(path, 'utf8'));
    if (n !== duel.trials.length || n > targets.length || duel.trials.some((trial, i) =>
        trial.id !== targets[i].draw_id || JSON.stringify(trial.result) !== JSON.stringify(outcome(targets[i])))) {
        throw new Error('Published draw changed or removed; review the source before continuing');
    }
}

// A real draw has ten triples. Any ticket matching >=3 contains at least one.
// For each triple accumulate only positive losses of ticket probability mass.
// Thus 10 * max cell bounds the loss for EVERY possible draw, *before* knowing
// its outcome. No conditioning on the winning sum or observed match count.
function lossBounds() {
    const cells = rules.modes.map(() => new Float64Array(6545)); // C(35,3)
    const max = new Float64Array(cells.length);
    return {
        add(t) {
            const nums = t.nums;
            for (let m = 0; m < cells.length; m++) {
                const loss = t.baseMass - t[rules.modes[m] + 'Mass'];
                if (!(loss > 0)) continue;
                for (let k = 2; k < 5; k++) {
                    const c = nums[k] - 1;
                    const offset = c * (c - 1) * (c - 2) / 6;
                    for (let j = 1; j < k; j++) {
                        const b = nums[j] - 1;
                        const start = offset + b * (b - 1) / 2;
                        for (let i = 0; i < j; i++) {
                            const index = start + nums[i] - 1;
                            const value = cells[m][index] += loss;
                            if (value > max[m]) max[m] = value;
                        }
                    }
                }
            }
        },
        values() { return max.map(x => Math.min(1, 10 * x + 1e-12)); }
    };
}

// Under E[D_t | past] <= 0 each product is a nonnegative supermartingale.
// Mix the products, not their logarithms nor the best fraction in hindsight.
function logEvidence(rows, m) {
    const mode = rules.modes[m];
    const logs = rules.fractions.map(() => 0);
    for (const row of rows) {
        const z = (row[mode + '3'] - row.base3) / row.bounds[m];
        if (!Number.isFinite(z) || z < -1) throw new Error(`Invalid downside bound at #${row.id}`);
        for (let i = 0; i < logs.length; i++) logs[i] += Math.log1p(rules.fractions[i] * z);
    }
    const peak = Math.max(...logs);
    return peak + Math.log(logs.reduce((sum, x) => sum + Math.exp(x - peak), 0) / logs.length);
}

function assess(result, rows) {
    if (result.status === 'retrospective' || rows.length !== result.n ||
        rows.some((row, i) => row.id !== rules.first + i)) throw new Error('Invalid prospective sequence');
    const enough = result.n >= rules.minimum;
    const lawPassed = result.n > 0 && result.logGainVsUniform >= Math.log(rules.minLikelihoodRatio);
    const cases = rules.modes.map((mode, m) => {
        const stats = result.comparisons && result.comparisons.find(c => c.mode === mode);
        const logE = logEvidence(rows, m);
        const positive = !!(stats && stats.simultaneous95 && stats.simultaneous95[0] > 0);
        const evidencePassed = logE >= Math.log(threshold);
        const enoughLift = !!stats && stats.delta3 >= rules.minLift;
        const requiresForecast = rules.forecastModes.includes(mode);
        const eligible = enough && enoughLift && positive && evidencePassed && (!requiresForecast || lawPassed);
        return {mode, logE, positive, enoughLift, evidencePassed, requiresForecast, eligible};
    });
    return {baseline: rules.baseline, minimum: rules.minimum, minLift: rules.minLift, threshold,
        minLikelihoodRatio: rules.minLikelihoodRatio, enough, lawPassed, cases,
        decision: !rows.length ? 'pending' : cases.some(c => c.eligible) ? 'review' : 'keep'};
}

module.exports = {rules, protocol, verifyProtocol, outcome, verifyPublishedDraws, lossBounds, logEvidence, assess};
