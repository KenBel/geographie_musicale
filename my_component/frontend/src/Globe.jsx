import React, {useEffect, useRef, useState} from "react";
import Globe from "react-globe.gl";
import * as THREE from "three";

export const World = ({globeConfig, data, countryData = []}) => {
    const globeEl = useRef(null);
    const containerRef = useRef(null);
    const [globeReady, setGlobeReady] = useState(false);
    const [dimensions, setDimensions] = useState({width: 800, height: 700});
    const [countries, setCountries] = useState({features: []});

    const countryStreamsMap = React.useMemo(() => {
        const map = {};
        countryData.forEach(country => {
            map[country.countryCode] = country.streams;
        });
        return map;
    }, [countryData]);

    const {minStreams, maxStreams} = React.useMemo(() => {
        if (countryData.length === 0) return {minStreams: 0, maxStreams: 1};
        const streams = countryData.map(c => c.streams);
        return {
            minStreams: Math.min(...streams),
            maxStreams: Math.max(...streams)
        };
    }, [countryData]);

    const findCountryCode = (feature) => {
        const possibleCodes = [
            feature.properties.ISO_A2,
            feature.properties.ADM0_A3,
            feature.properties.ISO_A3,
            feature.properties.BRK_A3,
            feature.properties.SOV_A3,
            feature.properties.ADM0_A3_IS,
            feature.properties.ADM0_A3_US,
        ].filter(Boolean);

        for (const code of possibleCodes) {
            if (countryStreamsMap[code]) {
                return code;
            }
        }

        return null;
    };

    const getCountryColor = (feature) => {
        const countryCode = findCountryCode(feature);
        const streams = countryCode ? countryStreamsMap[countryCode] : null;

        if (!streams) {
            return "rgba(100, 110, 130, 0.4)";
        }

        const normalized = (streams - minStreams) / (maxStreams - minStreams);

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
    };

    useEffect(() => {
        fetch("https://raw.githubusercontent.com/vasturiano/react-globe.gl/master/example/datasets/ne_110m_admin_0_countries.geojson")
            .then((res) => res.json())
            .then((json) => setCountries(json))
            .catch((err) => console.error("Error loading countries", err));
    }, []);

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

    return (
        <div
            ref={containerRef}
            style={{display: "flex", justifyContent: "center", alignItems: "center"}}
        >
            <Globe
                ref={globeEl}
                backgroundColor="rgba(0,0,0,0)"
                globeMaterial={new THREE.MeshPhongMaterial({
                    color: globeConfig.globeColor || "#062056",
                    emissive: globeConfig.emissive || "#020617",
                    emissiveIntensity: globeConfig.emissiveIntensity || 0.15,
                    shininess: globeConfig.shininess || 0.8,
                })}
                polygonsData={countries.features}
                polygonCapColor={getCountryColor}
                polygonSideColor={(feature) => {
                    const countryCode = findCountryCode(feature);
                    return countryCode ? "rgba(0,0,0,0.5)" : "rgba(30,40,60,0.3)";
                }}
                polygonStrokeColor={() => "#475569"}
                polygonAltitude={(feature) => {
                    const countryCode = findCountryCode(feature);
                    return countryCode ? 0.015 : 0.002;
                }}
                polygonsTransitionDuration={300}
                polygonLabel={(feature) => {
                    const countryCode = findCountryCode(feature);
                    const streams = countryCode ? countryStreamsMap[countryCode] : null;
                    const countryName = feature.properties.NAME || feature.properties.ADMIN;

                    if (streams) {
                        return `<div style="background: rgba(0,0,0,0.85); padding: 10px; border-radius: 6px; color: white; font-family: Arial, sans-serif;">
              <div style="font-size: 14px; font-weight: bold; margin-bottom: 4px;">${countryName}</div>
              <div style="font-size: 13px; color: #38bdf8;">Streams: <span style="color: #fbbf24; font-weight: bold;">${streams.toLocaleString()}</span></div>
            </div>`;
                    }
                    return `<div style="background: rgba(0,0,0,0.6); padding: 6px; border-radius: 4px; color: #94a3b8; font-size: 12px;">
            ${countryName}
          </div>`;
                }}
                arcsData={data}
                arcColor="color"
                arcDashLength={globeConfig.arcLength || 0.9}
                arcDashGap={() => 0.4}
                arcDashAnimateTime={() => globeConfig.arcTime || 1000}
                arcStroke={() => 0.5}
                arcAltitude="arcAlt"
                pointsData={data.flatMap((arc) => [
                    {
                        lat: arc.startLat,
                        lng: arc.startLng,
                        size: (globeConfig.pointSize || 4) / 100,
                        color: arc.color,
                    },
                    {
                        lat: arc.endLat,
                        lng: arc.endLng,
                        size: (globeConfig.pointSize || 4) / 100,
                        color: arc.color,
                    },
                ])}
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
                    globeConfig.rings > 0
                        ? data.slice(0, globeConfig.maxRings || 3).map((arc) => ({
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

