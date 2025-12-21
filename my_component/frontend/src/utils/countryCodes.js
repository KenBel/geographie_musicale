const normalizeCode = (code) => {
  if (!code) return null;
  const c = String(code).trim().toUpperCase();
  if (!c) return null;
  if (c === 'UK') return 'GB';
  return c;
};

export const featurePossibleCodes = (feature) => {
  const p = feature?.properties || {};
  return [
    p.ISO_A2,
    p.ADM0_A3,
    p.ISO_A3,
    p.BRK_A3,
    p.SOV_A3,
    p.ADM0_A3_IS,
    p.ADM0_A3_US,
    p.NAME,
    p.ADMIN,
  ]
    .filter(Boolean)
    .map(normalizeCode)
    .filter(Boolean);
};

export const buildStreamsMap = (countryData = []) => {
  const map = new Map();

  for (const row of countryData) {
    const streams = Number(row?.streams ?? 0);
    const iso2 = normalizeCode(row?.countryCode);
    const iso3 = normalizeCode(row?.iso3);
    const alias = normalizeCode(row?.alias);
    const name = normalizeCode(row?.countryName);

    for (const key of [iso2, iso3, alias, name]) {
      if (!key) continue;
      map.set(key, streams);
    }
  }

  return map;
};
