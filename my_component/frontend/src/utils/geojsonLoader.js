export const getCountriesGeoJSONUrl = () => {
  return new URL('../assets/ne_110m_admin_0_countries.geojson', import.meta.url).href;
};

