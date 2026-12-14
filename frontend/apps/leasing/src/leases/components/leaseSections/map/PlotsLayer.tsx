import React from "react";
import { GeoJSON } from "react-leaflet";
import {
  formatDate,
  formatNumber,
  getLabelOfOption,
  safeHtml,
} from "@/util/helpers";
import type { LeafletGeoJson } from "types";
type Props = {
  color: string;
  defaultPlot?: number;
  plotsGeoJson: LeafletGeoJson;
  typeOptions: Array<Record<string, any>>;
};

const PlotsLayer = ({
  color,
  defaultPlot,
  plotsGeoJson,
  typeOptions,
}: Props) => {
  const onMouseOver = (e) => {
    const layer = e.target;
    layer.setStyle({
      fillOpacity: 0.7,
    });
  };

  const onMouseOut = (e) => {
    const layer = e.target;
    layer.setStyle({
      fillOpacity: 0.2,
    });
  };

  return (
    <GeoJSON
      data={plotsGeoJson}
      onEachFeature={(feature, layer) => {
        if (feature.properties) {
          const {
            area,
            id,
            identifier,
            registration_date,
            repeal_date,
            section_area,
            type,
          } = feature.properties;
          const popupContent = safeHtml`<p class='title'><strong>${getLabelOfOption(typeOptions, type) || "-"}</strong></p>
            <p><strong>Id:</strong> ${id}</p>
            <p><strong>Pengenal:</strong> ${identifier}</p>
            <p><strong>Luas total:</strong> ${area || area === 0 ? `${formatNumber(area)} m²` : ""}</p>
            <p><strong>Luas bagian:</strong> ${section_area || section_area === 0 ? `${formatNumber(section_area)} m²` : ""}</p>
            <p><strong>Tgl pendaftaran:</strong> ${formatDate(registration_date) || "-"}</p>
            <p><strong>Tgl pencabutan:</strong> ${formatDate(repeal_date) || "-"}</p>`;
          layer.bindPopup(popupContent);

          if (id === defaultPlot) {
            layer.setStyle({
              fillOpacity: 0.9,
            });
            setTimeout(() => {
              layer.openPopup();
            }, 100);
          }
        }

        layer.on({
          mouseover: onMouseOver,
          mouseout: onMouseOut,
        });
      }}
      style={{
        color: color,
      }}
    />
  );
};

export default PlotsLayer;
