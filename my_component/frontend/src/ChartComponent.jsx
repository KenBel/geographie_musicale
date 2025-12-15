import React, {useEffect, useState} from "react"
import {Streamlit, withStreamlitConnection} from "streamlit-component-lib"
import "./ChartComponent.css"

const ChartComponent = (props) => {
    const {args} = props
    const [selectedBar, setSelectedBar] = useState(null)

    useEffect(() => {
        Streamlit.setFrameHeight()
    })

    const data = args.data || []
    const title = args.title || "Graphique"
    const color = args.color || "#667eea"
    const maxValue = Math.max(...data.map(d => d.value || 0), 1)

    const handleBarClick = (item, index) => {
        setSelectedBar(index)
        Streamlit.setComponentValue({
            selected: item,
            index: index
        })
    }

    return (
        <div className="chart-container">
            <h2 className="chart-title">{title}</h2>

            <div className="chart-bars">
                {data.map((item, index) => {
                    const height = (item.value / maxValue) * 100
                    const isSelected = selectedBar === index

                    return (
                        <div key={index} className="bar-wrapper">
                            <div className="bar-value">{item.value}</div>
                            <div
                                className={`bar ${isSelected ? 'selected' : ''}`}
                                style={{
                                    height: `${height}%`,
                                    backgroundColor: isSelected ? '#f5576c' : color
                                }}
                                onClick={() => handleBarClick(item, index)}
                            />
                            <div className="bar-label">{item.name}</div>
                        </div>
                    )
                })}
            </div>

            {selectedBar !== null && (
                <div className="selection-info">
                    <strong>Sélectionné:</strong> {data[selectedBar]?.name} - {data[selectedBar]?.value}
                </div>
            )}

            {data.length === 0 && (
                <div className="empty-state">
                    Aucune donnée à afficher
                </div>
            )}
        </div>
    )
}

export default withStreamlitConnection(ChartComponent)



