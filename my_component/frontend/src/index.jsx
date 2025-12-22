import React from "react"
import ReactDOM from "react-dom/client"

// Importer les composants
import GlobeComponent from "./GlobeComponent"

// Wrapper qui choisit le bon composant
const ComponentWrapper = () => {
    return <GlobeComponent/>
}

// Créer le root et rendre le composant
const root = ReactDOM.createRoot(document.getElementById("root"))
root.render(
    <React.StrictMode>
        <ComponentWrapper/>
    </React.StrictMode>
)
