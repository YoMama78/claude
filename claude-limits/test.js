// Aufruf: gjs -m test.js
import {remaining, resetText} from './limits.js';

const check = (got, want) => {
    if (got !== want)
        throw new Error(`erwartet ${want}, bekommen ${got}`);
};
const now = Date.parse('2026-01-01T00:00:00Z');
check(remaining({utilization: 28.4}), 72);
check(remaining({utilization: 130}), 0);
check(remaining(null), null);
check(resetText('2026-01-01T00:05:00Z', now), 'zurückgesetzt in 5 Min.');
check(resetText('2026-01-01T04:21:00Z', now), 'zurückgesetzt in 4 Std. 21 Min.');
check(resetText('2026-01-03T05:00:00Z', now), 'zurückgesetzt in 2 T 5 Std.');
check(resetText('2025-12-31T00:00:00Z', now), 'wird gerade zurückgesetzt');
check(resetText(undefined, now), '');
print('Alle Prüfungen bestanden.');
