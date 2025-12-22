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


def globe_component(
        title="Music Propagation Globe",
        description="Watch music spread across the world",
        arcs=None,
        country_data=None,
        globe_config=None,
        colors=None,
        simulate_music=True,
        music_speed=2000,
        speed_multiplier=1.0,
        key=None,
        height=900,
        debug=False,
        frames=None,
        initial_frame=0,
        autoplay=True,
        cumulative=True,
        country_frames=None,
        show_controls: bool | None = None,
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

    if frames is None:
        frames = []

    if country_frames is None:
        country_frames = []

    return _component_func(
        title=title,
        description=description,
        arcs=arcs,
        frames=frames,
        countryFrames=country_frames,
        initialFrame=initial_frame,
        autoplay=autoplay,
        cumulative=cumulative,
        countryData=country_data,
        globeConfig=globe_config,
        colors=colors,
        simulateMusic=simulate_music,
        musicSpeed=music_speed,
        speedMultiplier=speed_multiplier,
        debug=debug,
        showControls=show_controls,
        key=key,
        default=None,
        height=height
    )
