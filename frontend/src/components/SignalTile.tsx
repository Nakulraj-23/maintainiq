import { memo, useMemo } from "react";
import type { FeaturePoint, FeatureKey } from "../api/types";
import { fmtRange, fmtValue, severityOfZ, SIGNALS } from "../lib/signals";
import { Sparkline } from "./charts/Sparkline";
import { bandSeries } from "./charts/series";

interface Props { featureKey: FeatureKey; points: FeaturePoint[]; z: number | null | undefined; onOpen: (key: FeatureKey, el: HTMLElement) => void }

const SPARK_HOURS = 48;

/** One instrument: the number, its normal range right now, and 48 hours with the band behind. */
export const SignalTile = memo(function SignalTile({ featureKey, points, z, onOpen }: Props) {
  const spec = SIGNALS[featureKey];
  const sev = severityOfZ(z);
  const recent = useMemo(() => bandSeries(points.slice(-SPARK_HOURS), featureKey), [points, featureKey]);
  const last = points[points.length - 1];
  const value = last ? last.features[featureKey] : null;
  const band = last?.band[featureKey];
  const range = band ? `Normal for this hour: ${fmtRange(spec, band[0], band[1])} ${spec.unit}` : "Normal range not available";
  const state = sev === "alarm" ? "far outside its normal range" : sev === "watch" ? "outside its normal range" : "within its normal range";

  return (
    <button className={`tile tile-${sev}`} onClick={(e) => onOpen(featureKey, e.currentTarget)}>
      <span className="tile-top">
        <span className="tile-label">{spec.title}</span>
        {sev !== "ok" && <span className={`tile-flag tile-flag-${sev}`}>{sev === "alarm" ? "Far outside normal" : "Outside normal"}</span>}
      </span>
      <span className="tile-help">{spec.rest}</span>
      <span className="tile-value">
        <span className="tile-num">{fmtValue(spec, value)}</span>
        <span className={`tile-unit ${spec.unit === "%" ? "tile-unit-tight" : ""}`}>{value === null ? "" : spec.unit}</span>
      </span>
      <span className="tile-range">{value === null ? "No time with the compressor off this hour" : range}</span>
      <span className="sr-only">{value === null ? "No reading this hour." : `Currently ${state}.`} Opens the 7-day chart.</span>
      <Sparkline data={recent} />
    </button>
  );
});
