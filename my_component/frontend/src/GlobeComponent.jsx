import React, {useEffect, useMemo, useRef, useState} from "react"
import {Streamlit, withStreamlitConnection} from "streamlit-component-lib"
import {motion} from "framer-motion"
import {World} from "./Globe"
import "./GlobeComponent.css"

const GlobeComponent = (props) => {
    const {args} = props
    const [arcs, setArcs] = useState([])
    const [currentWave, setCurrentWave] = useState(0)
    const [frameIndex, setFrameIndex] = useState(0)
    const cumulativeStreamsRef = useRef(new Map())
    const [countryFrameLite, setCountryFrameLite] = useState(null)

    useEffect(() => {
        Streamlit.setFrameHeight(900)
    }, [])

    const baseConfig = args.globeConfig || {
        pointSize: 4,
        globeColor: "#062056",
        showAtmosphere: true,
        atmosphereColor: "#FFFFFF",
        atmosphereAltitude: 0.1,
        emissive: "#062056",
        emissiveIntensity: 0.1,
        shininess: 0.9,
        polygonColor: "rgba(255,255,255,0.7)",
        ambientLight: "#38bdf8",
        directionalLeftLight: "#ffffff",
        directionalTopLight: "#ffffff",
        pointLight: "#ffffff",
        arcTime: 1000,
        arcLength: 0.9,
        rings: 1,
        maxRings: 3,
        initialPosition: {lat: 22.3193, lng: 114.1694},
        autoRotate: true,
        autoRotateSpeed: 0.5,
    }

    const arcData = args.arcs || []
    const countryData = args.countryData || []
    const simulateMusic = args.simulateMusic || false
    const musicSpeed = args.musicSpeed || 2000

    // In Story Lite, we keep the UI minimal by default
    const showControls = args.showControls !== undefined ? Boolean(args.showControls) : false

    const speedMultiplier = Number(args.speedMultiplier ?? 1)
    const effectiveSpeed = Math.max(80, Math.round(musicSpeed / Math.max(0.25, speedMultiplier)))
    const debug = args.debug || false

    // UI controls (local state)
    const [autoRotate, setAutoRotate] = useState(baseConfig.autoRotate !== false)
    const [rotateSpeed, setRotateSpeed] = useState(baseConfig.autoRotateSpeed || 0.5)
    const [arcOpacity, setArcOpacity] = useState(0.9)

    const globeConfig = useMemo(() => ({
        ...baseConfig,
        autoRotate,
        autoRotateSpeed: rotateSpeed,
        arcOpacity,
    }), [baseConfig, autoRotate, rotateSpeed, arcOpacity])

    const storyColorThrottle = Number(globeConfig?.storyColorThrottle ?? 2)

    const frames = args.frames || []
    const initialFrame = Number(args.initialFrame ?? 0)
    const autoplay = args.autoplay !== undefined ? Boolean(args.autoplay) : true
    const cumulative = args.cumulative !== undefined ? Boolean(args.cumulative) : true
    const cumulativeEffective = showControls ? cumulative : false

    useEffect(() => {
        setFrameIndex(initialFrame)
    }, [initialFrame])

    const currentDateLabel = useMemo(() => {
        if (!frames.length) return null
        const f = frames[Math.max(0, Math.min(frameIndex, frames.length - 1))]
        return f?.date || null
    }, [frames, frameIndex])

    // Story mode: if frames exist, drive arcs from frames instead of simulateMusic
    useEffect(() => {
        if (!frames.length) return

        if (!autoplay) {
            const f = frames[Math.max(0, Math.min(frameIndex, frames.length - 1))]
            setArcs(f?.arcs || [])
            return
        }

        const interval = setInterval(() => {
            setFrameIndex((prev) => {
                const next = prev + 1
                return next >= frames.length ? 0 : next
            })
        }, effectiveSpeed)

        return () => clearInterval(interval)
    }, [frames.length, autoplay, effectiveSpeed])

    useEffect(() => {
        if (!frames.length) return

        const f = frames[Math.max(0, Math.min(frameIndex, frames.length - 1))]
        const frameArcs = f?.arcs || []

        if (!cumulativeEffective) {
            setArcs(frameArcs)
        } else {
            // reset cumul when looping back to start
            if (frameIndex === 0) {
                setArcs(frameArcs)
            } else {
                // accumulate but keep it bounded (avoid endless growth)
                setArcs((prev) => {
                    if (!frameArcs.length) return prev
                    const merged = prev.length > 1100 ? prev.slice(-900) : prev
                    return [...merged, ...frameArcs].slice(-1200)
                })
            }
        }

        setCurrentWave(frameIndex + 1)
    }, [frames, frameIndex, cumulativeEffective])

    // For simulateMusic mode (non-story), use the effectiveSpeed too
    useEffect(() => {
        if (frames.length) return
        if (simulateMusic && arcData.length > 0) {
            const arcsByOrder = {}
            arcData.forEach(arc => {
                if (!arcsByOrder[arc.order]) {
                    arcsByOrder[arc.order] = []
                }
                arcsByOrder[arc.order].push(arc)
            })

            const maxOrder = Math.max(...Object.keys(arcsByOrder).map(Number))
            let currentOrder = 1

            const interval = setInterval(() => {
                setCurrentWave(currentOrder)
                const newArcs = arcsByOrder[currentOrder] || []
                setArcs(prev => [...prev, ...newArcs])

                currentOrder++

                if (currentOrder > maxOrder) {
                    setArcs([])
                    currentOrder = 1
                    setCurrentWave(0)
                }
            }, effectiveSpeed)

            return () => clearInterval(interval)
        } else if (!simulateMusic && arcData.length > 0) {
            setArcs(arcData)
            setCurrentWave(0)
        } else {
            setArcs([])
            setCurrentWave(0)
        }
    }, [simulateMusic, arcData, effectiveSpeed, frames.length])

    const title = args.title || "Music Propagation Globe"
    const description = args.description || "Watch music spread across the world"

    const maxStreams = useMemo(() => {
        const vals = (countryData || []).map((c) => Number(c?.streams ?? 0))
        return vals.length ? Math.max(...vals) : 0
    }, [countryData])

    const progress = useMemo(() => {
        if (!frames.length) return 0
        return frames.length <= 1 ? 100 : Math.round((frameIndex / (frames.length - 1)) * 100)
    }, [frames, frameIndex])

    // Build a lightweight cumulative streams map from per-frame deltas.
    useEffect(() => {
        if (!frames.length) {
            cumulativeStreamsRef.current = new Map()
            setCountryFrameLite(null)
            return
        }

        // Reset on loop.
        if (frameIndex === 0) {
            cumulativeStreamsRef.current = new Map()
        }

        const f = frames[Math.max(0, Math.min(frameIndex, frames.length - 1))]
        const delta = f?.delta || null
        if (delta && typeof delta === 'object') {
            const m = cumulativeStreamsRef.current
            for (const [k, v] of Object.entries(delta)) {
                const prev = Number(m.get(k) || 0)
                m.set(k, prev + Number(v || 0))
            }
        }

        // Throttle updates to avoid recoloring polygons too often
        if (storyColorThrottle > 1 && (frameIndex % storyColorThrottle) !== 0) {
            return
        }

        // Convert Map -> plain object for the World component.
        const obj = {}
        for (const [k, v] of cumulativeStreamsRef.current.entries()) {
            obj[k] = v
        }
        setCountryFrameLite({date: f?.date || null, streamsByCode: obj})
    }, [frames, frameIndex, storyColorThrottle])

    const countryFramesEffective = useMemo(() => {
        return countryFrameLite ? [countryFrameLite] : []
    }, [countryFrameLite])

    const legendMax = useMemo(() => {
        // In Story mode, countries are colored with cumulative streams.
        const storyMax = Number(globeConfig?.storyMaxStreams ?? 0)
        if (frames.length > 0 && Number.isFinite(storyMax) && storyMax > 0) return storyMax
        return maxStreams
    }, [frames.length, globeConfig, maxStreams])

    // Same palette stops as getCountryColorStory in Globe.jsx
    // Add duplicated stops at edges to avoid sub-pixel bleeding (red/blue pixels).
    const legendGradient = useMemo(() => {
        const start = "rgba(0,160,200,0.95)"
        const end = "rgba(250,40,15,1)"
        return `linear-gradient(90deg, ${start} 0%, ${start} 1%, rgba(80,240,170,0.95) 20%, rgba(250,220,70,0.98) 40%, rgba(240,120,15,0.98) 70%, ${end} 99%, ${end} 100%)`
    }, [])

    return (
        <div className="globe-container">
            <div className="globe-content">
                <motion.div
                    initial={{opacity: 0, y: 20}}
                    animate={{opacity: 1, y: 0}}
                    transition={{duration: 1}}
                    className="globe-header"
                >
                    <h2 className="globe-title">{title}</h2>
                    {/*<p className="globe-description">{description}</p>*/}
                    {simulateMusic && currentWave > 0 && (
                        <div className="wave-indicator">
                            🎵 Vague {currentWave} en propagation...
                        </div>
                    )}
                </motion.div>

                <div className="globe-overlay">
                    <div className="globe-legend">
                        <div className="legend-title">Intensité streams</div>
                        <div className="legend-scale">
                            <span>0</span>
                            <div
                                className="legend-bar"
                                style={{
                                    backgroundColor: "rgba(2,6,23,0.95)",
                                    backgroundImage: legendGradient,
                                    backgroundClip: "padding-box",
                                }}
                            />
                            <span>{Number(legendMax || 0).toLocaleString()}</span>
                        </div>
                        {frames.length > 0 && (
                            <div style={{marginTop: '0.6rem', fontSize: '0.8rem', color: '#cbd5e1'}}>
                                <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem'}}>
                                    <span style={{fontWeight: 700, color: '#e5e7eb'}}>{currentDateLabel || ''}</span>
                                    <span style={{opacity: 0.85}}>{progress}%</span>
                                </div>
                                <div style={{marginTop: '0.35rem', height: 8, borderRadius: 999, background: 'rgba(148,163,184,0.18)', overflow: 'hidden'}}>
                                    <div style={{width: `${progress}%`, height: '100%', borderRadius: 999, background: legendGradient}} />
                                </div>
                            </div>
                        )}
                    </div>

                    <div className="globe-controls" style={{display: showControls ? 'flex' : 'none'}}>
                        <label className="control-row">
                            <input type="checkbox" checked={autoRotate} onChange={(e) => setAutoRotate(e.target.checked)} />
                            <span>Rotation auto</span>
                        </label>
                        <label className="control-row">
                            <span>Vitesse</span>
                            <input
                                type="range"
                                min="0"
                                max="2.0"
                                step="0.1"
                                value={rotateSpeed}
                                onChange={(e) => setRotateSpeed(Number(e.target.value))}
                            />
                        </label>
                        <label className="control-row">
                            <span>Opacité arcs</span>
                            <input
                                type="range"
                                min="0.1"
                                max="1"
                                step="0.05"
                                value={arcOpacity}
                                onChange={(e) => setArcOpacity(Number(e.target.value))}
                            />
                        </label>
                        {frames.length > 0 && (
                            <label className="control-row">
                                <span>Cumul</span>
                                <input type="checkbox" checked={cumulativeEffective} readOnly />
                            </label>
                        )}
                        {debug && <div className="debug-pill">Debug ON</div>}
                    </div>
                </div>

                <div className="globe-gradient"/>
                <div className="globe-wrapper">
                    <World
                        data={arcs}
                        globeConfig={{...globeConfig, currentT: frameIndex}}
                        countryData={countryData}
                        countryFrames={countryFramesEffective}
                        currentFrameIndex={0}
                        debug={debug}
                    />
                </div>
            </div>
        </div>
    )
}

export default withStreamlitConnection(GlobeComponent)

