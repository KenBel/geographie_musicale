import os

import streamlit.components.v1 as components

_RELEASE = True

if not _RELEASE:
    _component_func = components.declare_component(
        "my_component",
        url="http://localhost:3001",
    )
else:
    parent_dir = os.path.dirname(os.path.abspath(__file__))
    build_dir = os.path.join(parent_dir, "frontend/build")
    _component_func = components.declare_component("my_component", path=build_dir)


def chart_component(title="Chart", data=None, color="#667eea", key=None):
    if data is None:
        data = []

    return _component_func(
        title=title,
        data=data,
        color=color,
        key=key,
        default=None
    )


def globe_component(
        title="Music Propagation Globe",
        description="Watch music spread across the world",
        arcs=None,
        country_data=None,
        globe_config=None,
        colors=None,
        simulate_music=True,
        music_speed=2000,
        key=None,
        height=900
):
    if arcs is None:
        arcs = []

    if country_data is None:
        country_data = []

    if globe_config is None:
        globe_config = {
            "pointSize": 4,
            "globeColor": "#062056",
            "showAtmosphere": True,
            "atmosphereColor": "#FFFFFF",
            "atmosphereAltitude": 0.1,
            "autoRotate": True,
            "autoRotateSpeed": 0.5,
        }

    if colors is None:
        colors = ["#06b6d4", "#3b82f6", "#6366f1"]

    return _component_func(
        title=title,
        description=description,
        arcs=arcs,
        countryData=country_data,
        globeConfig=globe_config,
        colors=colors,
        simulateMusic=simulate_music,
        musicSpeed=music_speed,
        key=key,
        default=None,
        height=height
    )
