import React from "react";
const descriptions = {
  "boxing-fight":
    "AI-generated illustrative photograph of two adult boxers under warm arena lighting",
  "vendor-market":
    "AI-generated illustrative photograph of local vendors speaking with event visitors",
  "sponsor-table":
    "AI-generated illustrative photograph of a sponsor table beside a boxing ring",
  "ring-corner":
    "AI-generated illustrative photograph of a padded boxing-ring corner suitable for sponsor branding",
};
export default function PartnershipPhoto({ scene, priority = false }) {
  return (
    <div className={`partnership-photo partnership-photo-${scene}`}>
      <img
        src={`/images/partnerships/${scene}.webp`}
        alt={descriptions[scene]}
        width="1280"
        height="853"
        loading={priority ? "eager" : "lazy"}
        decoding="async"
        fetchPriority={priority ? "high" : "auto"}
      />
      <span className="partnership-photo-credit">
        AI-generated · illustrative image
      </span>
    </div>
  );
}
