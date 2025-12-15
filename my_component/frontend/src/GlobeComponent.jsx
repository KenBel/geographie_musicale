import React, {useEffect, useState} from "react"
import {Streamlit, withStreamlitConnection} from "streamlit-component-lib"
import {motion} from "framer-motion"
import {World} from "./Globe"
import "./GlobeComponent.css"

const GlobeComponent = (props) => {
    const {args} = props
    const [arcs, setArcs] = useState([])
    const [currentWave, setCurrentWave] = useState(0)

    useEffect(() => {
        Streamlit.setFrameHeight(900)
    }, [])

    const globeConfig = args.globeConfig || {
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

    useEffect(() => {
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
            }, musicSpeed)

            return () => clearInterval(interval)
        } else if (!simulateMusic && arcData.length > 0) {
            setArcs(arcData)
            setCurrentWave(0)
        } else {
            setArcs([])
            setCurrentWave(0)
        }
    }, [simulateMusic, arcData, musicSpeed])

    const title = args.title || "Music Propagation Globe"
    const description = args.description || "Watch music spread across the world"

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
                    <p className="globe-description">{description}</p>
                    {simulateMusic && currentWave > 0 && (
                        <div className="wave-indicator">
                            🎵 Vague {currentWave} en propagation...
                        </div>
                    )}
                </motion.div>

                <div className="globe-gradient"/>
                <div className="globe-wrapper">
                    <World data={arcs} globeConfig={globeConfig} countryData={countryData}/>
                </div>
            </div>
        </div>
    )
}

export default withStreamlitConnection(GlobeComponent)

