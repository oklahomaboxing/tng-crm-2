import React from "react";

const chairs = [
  [96, 35, 0],
  [142, 35, 0],
  [188, 35, 0],
  [234, 35, 0],
  [96, 151, 180],
  [142, 151, 180],
  [188, 151, 180],
  [234, 151, 180],
];
const activeSeats = { 2: [1, 2], 4: [0, 1, 2, 3], 8: [0, 1, 2, 3, 4, 5, 6, 7] };
export function SponsorTableIllustration({
  seats = 8,
  annual = false,
  tone = "gold",
}) {
  const selected = activeSeats[seats] || activeSeats[8];
  return (
    <svg
      className={`sponsor-table-art sponsor-art-${tone}`}
      viewBox="0 0 330 200"
      role="img"
      aria-label={`${seats} included sponsor seats${annual ? " at each covered event for 12 months" : ""}`}
    >
      <ellipse
        cx="165"
        cy="174"
        rx="116"
        ry="10"
        fill="currentColor"
        opacity=".07"
      />
      <rect
        x="64"
        y="64"
        width="202"
        height="79"
        rx="12"
        fill="currentColor"
        opacity=".08"
      />
      <rect
        x="68"
        y="58"
        width="194"
        height="78"
        rx="10"
        fill="#fffdf5"
        stroke="currentColor"
        strokeWidth="2"
      />
      <path d="M78 68h174M78 126h174" stroke="currentColor" opacity=".2" />
      {chairs.map(([x, y, rotation], i) => (
        <g
          key={i}
          transform={`translate(${x} ${y}) rotate(${rotation})`}
          opacity={selected.includes(i) ? 1 : 0.18}
        >
          <rect
            x="-15"
            y="-9"
            width="30"
            height="10"
            rx="3"
            fill="currentColor"
          />
          <rect
            x="-12"
            y="1"
            width="24"
            height="17"
            rx="4"
            fill="currentColor"
            opacity=".8"
          />
          <path d="M-10 18v6M10 18v6" stroke="currentColor" strokeWidth="2" />
        </g>
      ))}
      <text
        x="165"
        y="88"
        textAnchor="middle"
        fontFamily="Arial,sans-serif"
        fontWeight="800"
        fontSize="12"
        fill="#273525"
      >
        TNG SPONSOR TABLE
      </text>
      <text
        x="165"
        y="111"
        textAnchor="middle"
        fontFamily="Arial,sans-serif"
        fontSize="11"
        fill="#64715d"
      >
        {seats === 8 ? "8 INCLUDED SEATS" : `${seats} INCLUDED SEATS`}
      </text>
      {annual && (
        <g>
          <rect
            x="188"
            y="177"
            width="123"
            height="19"
            rx="9"
            fill="currentColor"
          />
          <text
            x="249"
            y="190"
            textAnchor="middle"
            fontFamily="Arial,sans-serif"
            fontSize="8"
            fontWeight="800"
            fill="#fff"
          >
            EACH COVERED EVENT
          </text>
        </g>
      )}
    </svg>
  );
}

export function CornerPostIllustration() {
  return (
    <svg
      className="sponsor-corner-art"
      viewBox="0 0 400 225"
      role="img"
      aria-label="Illustration of a sponsor logo on a boxing ring corner post"
    >
      <ellipse
        cx="205"
        cy="206"
        rx="157"
        ry="12"
        fill="currentColor"
        opacity=".08"
      />
      <path d="M47 139 202 79 355 137 200 205Z" fill="#1d3026" />
      <path d="M47 139 200 198 355 137v13L200 214 47 153Z" fill="#101d17" />
      <path
        d="m68 127 135-49 130 50-133 53Z"
        fill="#f0ede1"
        stroke="currentColor"
        strokeWidth="1.5"
      />
      {[0, 17, 34].map((offset) => (
        <g key={offset} stroke="#c6aa72" strokeWidth="3" fill="none">
          <path
            d={`M56 ${75 + offset} 200 ${19 + offset} 345 ${74 + offset} 200 ${131 + offset}Z`}
          />
        </g>
      ))}
      <path
        d="M56 67v81M200 12v76M345 66v81"
        stroke="#263c30"
        strokeWidth="9"
      />
      <rect
        x="184"
        y="111"
        width="33"
        height="94"
        rx="4"
        fill="#c6aa72"
        stroke="#937544"
        strokeWidth="2"
      />
      <rect x="188" y="120" width="25" height="62" rx="2" fill="#263c30" />
      <text
        x="200"
        y="142"
        textAnchor="middle"
        fontFamily="Arial,sans-serif"
        fontSize="7"
        fontWeight="800"
        fill="#f0ddb4"
      >
        YOUR
      </text>
      <text
        x="200"
        y="154"
        textAnchor="middle"
        fontFamily="Arial,sans-serif"
        fontSize="7"
        fontWeight="800"
        fill="#f0ddb4"
      >
        LOGO
      </text>
      <path
        d="M228 170h71l15-15"
        fill="none"
        stroke="currentColor"
        opacity=".7"
      />
      <text
        x="300"
        y="149"
        fontFamily="Arial,sans-serif"
        fontSize="9"
        fill="currentColor"
      >
        CORNER POST
      </text>
      <text
        x="131"
        y="126"
        transform="rotate(-21 131 126)"
        fontFamily="Arial,sans-serif"
        fontSize="19"
        fontWeight="900"
        fill="#617257"
        opacity=".6"
      >
        TNG
      </text>
    </svg>
  );
}
