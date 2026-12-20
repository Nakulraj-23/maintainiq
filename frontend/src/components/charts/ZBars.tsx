import { memo } from "react";
import type { Signal } from "../../api/types";
import { displayValue, severityOfZ, shortLabel } from "../../lib/signals";

/** Position on the track, 0 to 50 percent from the centre. A log scale keeps a +400 change from hiding a +10 one. */
const pos = (z: number, limit: number) => (Math.log1p(Math.abs(z)) / Math.log1p(limit)) * 50;

/**
 * Diverging bars: the centre line is "normal", right is higher, left is lower.
 * The shaded middle is the normal band (within 2 deviations); bars are coloured only when outside it.
 * The scale is compressed (logarithmic); the printed number is always the true distance.
 */
export const ZBars = memo(function ZBars({ signals }: { signals: Signal[] }) {
  const limit = Math.max(6, ...signals.map((s) => Math.abs(s.z)));
  const half = pos(2, limit);
  return (
    <ul className="zbars">
      {signals.map((s) => {
        const sev = severityOfZ(s.z);
        const w = pos(s.z, limit);
        const inside = w > 36;
        const obs = displayValue(s, s.observed);
        const nor = displayValue(s, s.normal);
        const dir = s.z >= 0 ? "higher" : "lower";
        const side = s.z >= 0 ? "left" : "right";
        return (
          <li key={s.feature} className="zrow">
            <div className="zrow-top">
              <span className="zrow-label">{shortLabel(s.label)}</span>
              <span className="zrow-values">
                <strong>{obs.text}</strong> <span className="zrow-unit">{obs.unit}</span>
                <span className="zrow-vs"> vs normal </span>{nor.text} <span className="zrow-unit">{nor.unit}</span>
              </span>
            </div>
            <div className="ztrack" role="img" aria-label={`${shortLabel(s.label)} is ${Math.abs(s.z).toFixed(1)} deviations ${dir} than normal`}>
              <span className="ztrack-band" style={{ left: `${50 - half}%`, width: `${half * 2}%` }} />
              <span className="ztrack-centre" />
              <span className={`zbar zbar-${sev}`} style={s.z >= 0 ? { left: "50%", width: `${w}%` } : { right: "50%", width: `${w}%` }} />
              <span className={`zrow-z zrow-z-${sev} ${inside ? "zrow-z-in" : ""}`}
                style={{ [side]: inside ? `calc(50% + 6px)` : `calc(${50 + w}% + 6px)` }}>
                {s.z > 0 ? "+" : "−"}{Math.abs(s.z).toFixed(1)}
              </span>
            </div>
          </li>
        );
      })}
      <li className="zaxis" aria-hidden="true">
        <span>Lower than normal</span><span>Normal</span><span>Higher than normal</span>
      </li>
    </ul>
  );
});
