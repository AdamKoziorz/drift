import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";

const map = new maplibregl.Map({
  container: "map",
  style: {
    version: 8,
    sources: {},
    layers: [],
  },
  center: [-79.3832, 43.6532], // Toronto
  zoom: 11,
});

map.addControl(new maplibregl.NavigationControl());
