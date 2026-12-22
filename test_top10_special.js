'use strict';
const assert = require('assert').strict;
const {specialModel, sampleSpecialPair} = require('./top10_special');
const close = (x, y) => assert(Math.abs(x - y) < 1e-12, `${x} != ${y}`);
const history = nums => nums.map(special => ({special}));
const repeat = (n, count) => Array(count).fill(n);
const sum = xs => xs.reduce((a, b) => a + b, 0);

// Exactly 20 recent draws; only the next 25 more may affect within-group odds.
const nums = [...repeat(6, 11), ...repeat(7, 9), ...repeat(12, 25)];
const model = specialModel(history(nums));
close(sum(model.weights.slice(0, 6)), .52);
close(model.weights[5] / model.weights[0], 12 ** -.25);
close(model.weights[11] / model.weights[6], (26 / 10) ** -.25);
const changedMain = history([...nums, 1]).map(d => ({...d, num1: 6, num2: 7, num3: 8, num4: 10, num5: 12}));
assert.deepEqual(specialModel(changedMain), model);
const flipped = specialModel(history(nums.map(n => 13 - n)));
model.weights.forEach((w, i) => close(w, flipped.weights[11 - i]));
const tie = specialModel(history([...repeat(6, 10), ...repeat(7, 10)]));
close(sum(tie.weights.slice(0, 6)), .5);
assert.throws(() => specialModel(history([13])), /01.*12/);

// Check every interval, not just a few lucky seeds. Even an extreme streak
// must leave all numbers available to either ticket, including same-group pairs.
for (const m of [model, flipped, tie, specialModel([]), specialModel(history(repeat(1, 45)))]) {
    const {weights} = m;
    let start = 0;
    for (let i = 0; i < 12; i++) {
        let marginal = 0;
        for (let j = 0; j < 12; j++) {
            if (i === j) continue;
            const p = weights[i] * weights[j] / m.mass;
            assert(p > 0);
            for (const part of [.001, .999]) {
                assert.deepEqual(sampleSpecialPair(m, start + part * p), [i + 1, j + 1]);
            }
            start += p;
            marginal += p;
        }
        close(marginal, weights[i] * (1 - weights[i]) / m.mass);
    }
    close(start, 1);
}
console.log('PASS: W20/W45, tie, main independence, label symmetry, all 132 ordered pairs including extreme histories');
