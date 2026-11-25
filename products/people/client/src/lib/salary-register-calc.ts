export type OverrideKey = "gross" | "basic" | "da" | "hra" | "epf_wages" | "epf_ee" | "esi_ee" | "total_ded" | "net" | "epf_er" | "esi_er";

export const OVERRIDE_KEYS: OverrideKey[] = ["gross", "basic", "da", "hra", "epf_wages", "epf_ee", "esi_ee", "total_ded", "net", "epf_er", "esi_er"];

export type RegisterInput = {
    actual_sal: number;
    days_in_month: number;
    days_worked: number;
    overrides?: Partial<Record<OverrideKey, number>>;
};

const round = (n: number) => Math.round(n);

/** Basic 50% / DA 20% / HRA 30% of gross, EPF 12% EE and 13% ER on Basic+DA. Manual overrides win. */
export const computeRegister = (r: RegisterInput): Record<OverrideKey, number> => {
    const ov = r.overrides || {};
    const gross = ov.gross ?? (r.days_in_month > 0 ? round((r.actual_sal * r.days_worked) / r.days_in_month) : 0);
    const basic = ov.basic ?? round(gross * 0.5);
    const da = ov.da ?? round(gross * 0.2);
    const hra = ov.hra ?? Math.max(0, gross - basic - da);
    const epf_wages = ov.epf_wages ?? basic + da;
    const epf_ee = ov.epf_ee ?? round(epf_wages * 0.12);
    const esi_ee = ov.esi_ee ?? 0;
    const total_ded = ov.total_ded ?? epf_ee + esi_ee;
    const net = ov.net ?? gross - total_ded;
    const epf_er = ov.epf_er ?? round(epf_wages * 0.13);
    const esi_er = ov.esi_er ?? 0;
    return { gross, basic, da, hra, epf_wages, epf_ee, esi_ee, total_ded, net, epf_er, esi_er };
};

/**
 * Back-solves the sheet from a target net salary: finds the gross that yields it (Basic/DA/HRA and EPF follow
 * the automatic rules, ESI stays as entered) and sets Actual Salary so every other column recalculates.
 * Falls back to pinning the net itself when no whole-rupee gross can reach the target exactly.
 */
export const solveForNet = (r: RegisterInput, target: number): { actual_sal: number; overrides: Partial<Record<OverrideKey, number>> } => {
    const keep: Partial<Record<OverrideKey, number>> = {};
    const old = r.overrides || {};
    if (old.esi_ee !== undefined) keep.esi_ee = old.esi_ee;
    if (old.esi_er !== undefined) keep.esi_er = old.esi_er;
    const netOf = (gross: number) => computeRegister({ actual_sal: 0, days_in_month: 1, days_worked: 1, overrides: { ...keep, gross } }).net;

    let best = Math.max(0, Math.round((target + (keep.esi_ee ?? 0)) / 0.916));
    for (let g = Math.max(0, best - 30); g <= best + 30; g++) {
        if (Math.abs(netOf(g) - target) < Math.abs(netOf(best) - target)) best = g;
    }
    if (r.days_worked > 0 && r.days_in_month > 0) {
        const actual = Math.round(((best * r.days_in_month) / r.days_worked) * 100) / 100;
        const next = { ...r, actual_sal: actual, overrides: keep };
        const got = computeRegister(next).net;
        return { actual_sal: actual, overrides: got === target ? keep : { ...keep, net: target } };
    }
    return { actual_sal: r.actual_sal, overrides: { ...keep, gross: best, net: target } };
};
