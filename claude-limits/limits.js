// Reine Rechen- und Textlogik, ohne Shell-Importe, damit test.js sie prüfen kann.

export const WINDOWS = [['five_hour', '5-Stunden-Limit'], ['seven_day', '7-Tage-Limit']];

/** Übrige Prozent (0–100) oder null, wenn das Fenster nicht gemeldet wird. */
export function remaining(win) {
    if (typeof win?.utilization !== 'number')
        return null;
    return Math.round(Math.max(0, Math.min(100, 100 - win.utilization)));
}

export function resetText(iso, now = Date.now()) {
    const ms = Date.parse(iso ?? '') - now;
    if (Number.isNaN(ms))
        return '';
    if (ms <= 0)
        return 'wird gerade zurückgesetzt';
    const min = Math.ceil(ms / 60000);
    const d = Math.floor(min / 1440);
    const h = Math.floor(min % 1440 / 60);
    const m = min % 60;
    if (d)
        return `zurückgesetzt in ${d} T ${h} Std.`;
    return h ? `zurückgesetzt in ${h} Std. ${m} Min.` : `zurückgesetzt in ${m} Min.`;
}
