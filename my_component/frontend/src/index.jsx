import React from "react"
import ReactDOM from "react-dom/client"

// Importer les composants
import ChartComponent from "./ChartComponent"
import GlobeComponent from "./GlobeComponent"

// Wrapper qui choisit le bon composant
const ComponentWrapper = () => {
    // Lire le type de composant depuis les paramètres URL ou utiliser le composant Globe par défaut
    const urlParams = new URLSearchParams(window.location.search)
    const componentType = urlParams.get('component') || 'globe'

    if (componentType === 'chart') {
        return <ChartComponent/>
    }
    return <GlobeComponent/>
}

// Créer le root et rendre le composant
const root = ReactDOM.createRoot(document.getElementById("root"))
root.render(
    <React.StrictMode>
        <ComponentWrapper/>
    </React.StrictMode>
)

