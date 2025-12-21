import React, {useEffect, useMemo, useRef, useState, useCallback} from "react";
import Globe from "react-globe.gl";
import * as THREE from "three";

import {buildStreamsMap, featurePossibleCodes} from "./utils/countryCodes";
import {getCountriesGeoJSONUrl} from "./utils/geojsonLoader";

export const World = ({globeConfig, data, countryData = [], countryFrames = [], currentFrameIndex = 0, debug = false}) => {
    const globeEl = useRef(null);
    const containerRef = useRef(null);
    const [globeReady, setGlobeReady] = useState(false);
    const [dimensions, setDimensions] = useState({width: 800, height: 700});
    const [countries, setCountries] = useState({features: []});
    const [focused, setFocused] = useState(null);

    const geojsonUrl = useMemo(() => getCountriesGeoJSONUrl(), []);

    useEffect(() => {
        fetch(geojsonUrl)
            .then((res) => res.json())
            .then((json) => setCountries(json))
            .catch((err) => console.error("Error loading countries", err));
    }, [geojsonUrl]);

    const countryStreamsMap = useMemo(() => buildStreamsMap(countryData), [countryData]);

    const {minStreams, maxStreams} = useMemo(() => {
        if (!countryData || countryData.length === 0) return {minStreams: 0, maxStreams: 1};
        const streams = countryData.map(c => Number(c.streams ?? 0));
        return {
            minStreams: Math.min(...streams),
            maxStreams: Math.max(...streams)
        };
    }, [countryData]);

    const findCountryCode = useCallback((feature) => {
        const codes = featurePossibleCodes(feature);
        for (const code of codes) {
            if (code && countryStreamsMap.has(code)) return code;
        }
        return null;
    }, [countryStreamsMap]);

    const getCountryColor = useCallback((feature) => {
        const countryCode = findCountryCode(feature);
        const streams = countryCode ? countryStreamsMap.get(countryCode) : undefined;

        if (streams === undefined || streams === null) {
            return "rgba(100, 110, 130, 0.4)";
        }

        const denom = (maxStreams - minStreams) || 1;
        const normalized = (streams - minStreams) / denom;

        if (normalized < 0.2) {
            const intensity = normalized / 0.2;
            const r = Math.floor(intensity * 100);
            const g = Math.floor(200 + intensity * 55);
            const b = Math.floor(150 - intensity * 50);
            return `rgba(${r}, ${g}, ${b}, 0.95)`;
        } else if (normalized < 0.4) {
            const intensity = (normalized - 0.2) / 0.2;
            const r = Math.floor(100 + intensity * 100);
            const g = Math.floor(255 - intensity * 155);
            const b = Math.floor(100 + intensity * 100);
            return `rgba(${r}, ${g}, ${b}, 0.95)`;
        } else if (normalized < 0.6) {
            const intensity = (normalized - 0.4) / 0.2;
            const r = Math.floor(200 + intensity * 55);
            const g = Math.floor(100 - intensity * 100);
            const b = Math.floor(200 - intensity * 200);
            return `rgba(${r}, ${g}, ${b}, 0.95)`;
        } else if (normalized < 0.8) {
            const intensity = (normalized - 0.6) / 0.2;
            const r = 255;
            const g = Math.floor(intensity * 165);
            const b = 0;
            return `rgba(${r}, ${g}, ${b}, 0.95)`;
        } else {
            const intensity = (normalized - 0.8) / 0.2;
            const r = 255;
            const g = Math.floor(165 + intensity * 90);
            const b = Math.floor(intensity * 30);
            return `rgba(${r}, ${g}, ${b}, 1)`;
        }
    }, [findCountryCode, countryStreamsMap, minStreams, maxStreams]);

    const polygonLabel = useCallback((feature) => {
        const countryCode = findCountryCode(feature);
        const streams = countryCode ? countryStreamsMap.get(countryCode) : undefined;
        const countryName = feature?.properties?.NAME || feature?.properties?.ADMIN || "Unknown";

        const codeBadge = countryCode ? `<span style="display:inline-block;margin-left:8px;padding:2px 6px;border-radius:999px;background:rgba(56,189,248,0.18);border:1px solid rgba(56,189,248,0.35);color:#38bdf8;font-size:11px;">${countryCode}</span>` : "";

        if (streams !== undefined && streams !== null) {
            return `<div style="background: rgba(2,6,23,0.92); padding: 10px 12px; border-radius: 10px; color: white; font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Arial, sans-serif; border: 1px solid rgba(148,163,184,0.18);">
              <div style="display:flex; align-items:center; justify-content:space-between; gap:10px;">
                <div style="font-size: 14px; font-weight: 800;">${countryName}${codeBadge}</div>
              </div>
              <div style="margin-top:6px; font-size: 13px; color: #cbd5e1;">Streams <span style="color: #fbbf24; font-weight: 800;">${Number(streams).toLocaleString()}</span></div>
            </div>`;
        }
        return `<div style="background: rgba(2,6,23,0.72); padding: 8px 10px; border-radius: 10px; color: #94a3b8; font-size: 12px; border: 1px solid rgba(148,163,184,0.12);">${countryName}${codeBadge}</div>`;
    }, [findCountryCode, countryStreamsMap]);

    // Debug: lister les features GeoJSON non matchées par nos codes
    useEffect(() => {
        if (!debug) return;
        if (!countries?.features?.length) return;

        const missing = [];
        const seenCodes = new Set();

        for (const feat of countries.features) {
            const codes = featurePossibleCodes(feat);
            codes.forEach((c) => seenCodes.add(c));
            const matched = codes.some((c) => c && countryStreamsMap.has(c));
            if (!matched) {
                const name = feat?.properties?.NAME || feat?.properties?.ADMIN;
                missing.push({name, codes: codes.slice(0, 6)});
            }
        }

        // eslint-disable-next-line no-console
        console.log('[Globe debug] countryData keys:', Array.from(countryStreamsMap.keys()).slice(0, 50));
        // eslint-disable-next-line no-console
        console.log('[Globe debug] geojson codes sample:', Array.from(seenCodes).slice(0, 50));
        // eslint-disable-next-line no-console
        console.log('[Globe debug] missing features count:', missing.length);
        // eslint-disable-next-line no-console
        console.log('[Globe debug] missing sample:', missing.slice(0, 25));
    }, [debug, countries, countryStreamsMap]);

    const arcColor = useCallback((arc) => {
        const base = arc?.color || '#38bdf8';
        const fadeEnabled = Boolean(globeConfig?.fadeEnabled);
        const fadeWindow = Number(globeConfig?.fadeWindow ?? 25);

        // If no fading requested or missing timestamp, keep base
        if (!fadeEnabled || fadeWindow <= 0 || arc?.t === undefined || arc?.t === null) {
            return base;
        }

        // current frame index approximated by the max t present in current data
        const currentT = Number(globeConfig?.currentT ?? null);
        const now = Number.isFinite(currentT)
            ? currentT
            : Math.max(...(data || []).map(a => Number(a?.t ?? 0)), 0);

        const age = now - Number(arc.t);
        if (age <= 0) return base;

        const alpha = Math.max(0, 1 - (age / fadeWindow));
        if (alpha <= 0.02) return 'rgba(0,0,0,0)';

        // Convert hex/rgb(a) to rgba with alpha multiplier
        const toRgba = (c) => {
            try {
                if (c.startsWith('rgba')) {
                    const m = c.match(/rgba\((\d+),\s*(\d+),\s*(\d+),\s*([0-9.]+)\)/i);
                    if (!m) return c;
                    const r = Number(m[1]), g = Number(m[2]), b = Number(m[3]), a0 = Number(m[4]);
                    return `rgba(${r}, ${g}, ${b}, ${Math.max(0, Math.min(1, a0 * alpha))})`;
                }
                if (c.startsWith('rgb')) {
                    const m = c.match(/rgb\((\d+),\s*(\d+),\s*(\d+)\)/i);
                    if (!m) return c;
                    const r = Number(m[1]), g = Number(m[2]), b = Number(m[3]);
                    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
                }
                // hex
                const hex = c.replace('#', '');
                const full = hex.length === 3 ? hex.split('').map(ch => ch + ch).join('') : hex;
                if (full.length !== 6) return c;
                const r = parseInt(full.slice(0, 2), 16);
                const g = parseInt(full.slice(2, 4), 16);
                const b = parseInt(full.slice(4, 6), 16);
                return `rgba(${r}, ${g}, ${b}, ${alpha})`;
            } catch {
                return c;
            }
        };

        return toRgba(base);
    }, [globeConfig, data]);

    const streamsByCodeForFrame = useMemo(() => {
        if (!countryFrames || !countryFrames.length) return null;
        const idx = Math.max(0, Math.min(Number(currentFrameIndex) || 0, countryFrames.length - 1));
        const f = countryFrames[idx];
        return f?.streamsByCode || null;
    }, [countryFrames, currentFrameIndex]);

    const storyMaxStreams = useMemo(() => {
        // Prefer a precomputed value from Python to avoid heavy loops
        const pre = Number(globeConfig?.storyMaxStreams ?? null);
        if (Number.isFinite(pre) && pre > 0) return pre;

        if (!countryFrames || !countryFrames.length) return null;
        let m = 0;
        for (const f of countryFrames) {
            const map = f?.streamsByCode;
            if (!map) continue;
            for (const v of Object.values(map)) {
                const n = Number(v || 0);
                if (n > m) m = n;
            }
        }
        return m || 1;
    }, [countryFrames, globeConfig]);

    const getCountryColorStory = useCallback((feature) => {
        const countryCode = findCountryCode(feature);
        if (!countryCode || !streamsByCodeForFrame) return null;
        const streams = streamsByCodeForFrame[countryCode];
        if (!streams) return "rgba(100, 110, 130, 0.25)";

        const denom = (storyMaxStreams || 1);
        const normalized = Number(streams) / denom;

        // fade down based on last seen frame (approx by reading from current frame only)
        const fadeEnabled = Boolean(globeConfig?.fadeEnabled);
        const fadeWindow = Number(globeConfig?.fadeWindow ?? 25);
        let alpha = 0.95;
        if (fadeEnabled && fadeWindow > 0) {
            // if country not in current frame map, we already return gray above
            alpha = 0.95;
        }

        // Use a nice scale similar to arcs (cyan->green->yellow->orange->red)
        if (normalized < 0.2) {
            const t = normalized / 0.2;
            const r = Math.floor(t * 80);
            const g = Math.floor(160 + t * 80);
            const b = Math.floor(200 - t * 40);
            return `rgba(${r}, ${g}, ${b}, ${alpha})`;
        } else if (normalized < 0.4) {
            const t = (normalized - 0.2) / 0.2;
            const r = Math.floor(80 + t * 60);
            const g = 220;
            const b = Math.floor(160 - t * 90);
            return `rgba(${r}, ${g}, ${b}, ${alpha})`;
        } else if (normalized < 0.6) {
            const t = (normalized - 0.4) / 0.2;
            const r = Math.floor(140 + t * 80);
            const g = Math.floor(220 - t * 100);
            const b = Math.floor(70 - t * 60);
            return `rgba(${r}, ${g}, ${b}, ${alpha})`;
        } else if (normalized < 0.8) {
            const t = (normalized - 0.6) / 0.2;
            const r = 240;
            const g = Math.floor(120 - t * 70);
            const b = 15;
            return `rgba(${r}, ${g}, ${b}, ${alpha})`;
        } else {
            const t = (normalized - 0.8) / 0.2;
            const r = 250;
            const g = Math.floor(50 - t * 30);
            const b = Math.floor(15 - t * 10);
            return `rgba(${r}, ${g}, ${b}, ${Math.min(1, alpha + 0.05)})`;
        }
    }, [findCountryCode, streamsByCodeForFrame, storyMaxStreams, globeConfig]);

    const polygonCapColorFn = useCallback((feature) => {
        // In Story mode, prefer dynamic coloring
        const storyColor = getCountryColorStory(feature);
        if (storyColor) return storyColor;
        return getCountryColor(feature);
    }, [getCountryColorStory, getCountryColor]);

    // Story (frames) tends to be the heaviest path. Enable an aggressive perf mode by default.
    const perfMode = useMemo(() => {
        if (globeConfig?.perfMode !== undefined) return Boolean(globeConfig.perfMode);
        return Array.isArray(countryFrames) ? countryFrames.length === 0 : true;
    }, [globeConfig, countryFrames]);

    const isStory = useMemo(() => {
        // If the Python side sends currentT, we're in Story mode.
        return Number.isFinite(Number(globeConfig?.currentT ?? NaN));
    }, [globeConfig]);

    const maxArcs = Number(globeConfig?.maxArcs ?? (isStory ? 450 : 1200));

    const dataCapped = useMemo(() => {
        if (!Array.isArray(data)) return [];
        if (data.length <= maxArcs) return data;
        return data.slice(-maxArcs);
    }, [data, maxArcs]);

    // In perf mode we disable expensive extras.
    const enablePoints = !perfMode && !isStory;
    const enableLabels = !perfMode && !isStory;
    const enableRings = !perfMode && !isStory;

    const pointsData = useMemo(() => {
        if (!enablePoints) return [];
        if (!dataCapped || dataCapped.length === 0) return [];
        const size = (globeConfig.pointSize || 4) / 100;
        return dataCapped.flatMap((arc) => [
            {lat: arc.startLat, lng: arc.startLng, size, color: arc.color},
            {lat: arc.endLat, lng: arc.endLng, size, color: arc.color},
        ]);
    }, [dataCapped, globeConfig.pointSize, enablePoints]);

    const globeMaterial = useMemo(() => new THREE.MeshPhongMaterial({
        color: globeConfig.globeColor || "#062056",
        emissive: globeConfig.emissive || "#020617",
        emissiveIntensity: globeConfig.emissiveIntensity || 0.15,
        shininess: globeConfig.shininess || 0.8,
    }), [globeConfig.globeColor, globeConfig.emissive, globeConfig.emissiveIntensity, globeConfig.shininess]);

    useEffect(() => {
        if (globeEl.current) {
            setGlobeReady(true);
        }

        const updateDimensions = () => {
            if (typeof window !== "undefined") {
                const width = Math.min(window.innerWidth * 0.9, 1200);
                setDimensions({width, height: 700});
            }
        };

        updateDimensions();
        window.addEventListener("resize", updateDimensions);
        return () => window.removeEventListener("resize", updateDimensions);
    }, []);

    useEffect(() => {
        if (globeEl.current && globeReady) {
            const controls = globeEl.current.controls();
            if (controls) {
                controls.autoRotate = globeConfig.autoRotate !== undefined ? globeConfig.autoRotate : true;
                controls.autoRotateSpeed = globeConfig.autoRotateSpeed || 0.5;
            }

            if (globeConfig.initialPosition) {
                globeEl.current.pointOfView(
                    {
                        lat: globeConfig.initialPosition.lat,
                        lng: globeConfig.initialPosition.lng,
                        altitude: 2,
                    },
                    0
                );
            }

            const scene = globeEl.current.scene();
            if (scene) {
                scene.children = scene.children.filter((obj) => !obj.isLight);

                const ambientLight = new THREE.AmbientLight(
                    globeConfig.ambientLight || "#38bdf8",
                    0.5
                );
                scene.add(ambientLight);

                const dirLight = new THREE.DirectionalLight("#ffffff", 0.7);
                dirLight.position.set(-200, 400, 200);
                scene.add(dirLight);
            }
        }
    }, [globeReady, globeConfig]);

    useEffect(() => {
        if (!globeEl.current) return;

        const controls = globeEl.current.controls();
        if (!controls) return;

        // When focused, stop rotation.
        if (focused) {
            controls.autoRotate = false;
        }
    }, [focused]);

    const onPolygonClick = useCallback((feature) => {
        if (!globeEl.current) return;
        const c = feature_centroid_latlng(feature);
        if (!c) return;

        setFocused({name: feature?.properties?.NAME || feature?.properties?.ADMIN, ...c});
        globeEl.current.pointOfView({lat: c.lat, lng: c.lng, altitude: 1.6}, 900);

        // reset focus after a while
        window.setTimeout(() => setFocused(null), 4000);
    }, []);

    // helper centroid for click focus
    const feature_centroid_latlng = (feature) => {
        try {
            const geom = feature?.geometry;
            const coords = geom?.coordinates;
            if (!coords) return null;
            // quick and cheap: use first coordinate for rough focus; globe centroids are for UX only
            // coords for Polygon: [ [ [lon,lat], ... ] ]
            // coords for MultiPolygon: [ [ [ [lon,lat], ...] ] ]
            let pt = coords;
            while (Array.isArray(pt) && Array.isArray(pt[0])) {
                pt = pt[0];
            }
            if (Array.isArray(pt) && pt.length === 2 && typeof pt[0] === 'number' && typeof pt[1] === 'number') {
                return {lng: pt[0], lat: pt[1]};
            }
            return null;
        } catch {
            return null;
        }
    };

    return (
        <div
            ref={containerRef}
            style={{display: "flex", justifyContent: "center", alignItems: "center"}}
        >
            <Globe
                ref={globeEl}
                backgroundColor="rgba(0,0,0,0)"
                globeMaterial={globeMaterial}
                polygonsData={countries.features}
                polygonCapColor={polygonCapColorFn}
                polygonSideColor={(feature) => {
                    const countryCode = findCountryCode(feature);
                    return countryCode ? "rgba(0,0,0,0.5)" : "rgba(30,40,60,0.3)";
                }}
                polygonStrokeColor={() => "#475569"}
                polygonAltitude={(feature) => {
                    const countryCode = findCountryCode(feature);
                    return countryCode ? 0.015 : 0.002;
                }}
                polygonsTransitionDuration={perfMode ? 0 : 200}
                polygonLabel={enableLabels ? polygonLabel : () => ""}
                onPolygonClick={enableLabels ? onPolygonClick : undefined}
                arcsData={dataCapped}
                arcColor={arcColor}
                arcDashLength={globeConfig.arcLength || 0.9}
                arcDashGap={() => (perfMode ? 0.8 : 0.4)}
                arcDashAnimateTime={() => (perfMode ? 0 : (globeConfig.arcTime || 1000))}
                arcStroke={() => (perfMode ? 0.35 : 0.5)}
                arcAltitude="arcAlt"
                arcOpacity={globeConfig.arcOpacity ?? 0.9}
                pointsData={pointsData}
                pointColor="color"
                pointAltitude={0}
                pointRadius="size"
                showAtmosphere={
                    globeConfig.showAtmosphere !== undefined
                        ? globeConfig.showAtmosphere
                        : true
                }
                atmosphereColor={globeConfig.atmosphereColor || "#FFFFFF"}
                atmosphereAltitude={globeConfig.atmosphereAltitude || 0.1}
                ringsData={
                    enableRings
                        ? (dataCapped || []).slice(0, globeConfig.maxRings || 3).map((arc) => ({
                            lat: arc.endLat,
                            lng: arc.endLng,
                            maxR: 5,
                            propagationSpeed: 1,
                            repeatPeriod: 2000,
                        }))
                        : []
                }
                ringColor={() => (t) => `rgba(56, 189, 248, ${1 - t})`}
                ringMaxRadius="maxR"
                ringPropagationSpeed="propagationSpeed"
                ringRepeatPeriod="repeatPeriod"
                width={dimensions.width}
                height={dimensions.height}
            />
        </div>
    );
};

