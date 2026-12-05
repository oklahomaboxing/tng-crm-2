import React from "react";

export function FightNightArtwork() {
  return (
    <svg
      className="fight-night-art"
      viewBox="0 0 620 500"
      role="img"
      aria-label="Illustrated boxing arena with two fighters, golden spotlights and a ringside crowd"
    >
      <defs>
        <linearGradient id="fight-sky" x2="0" y2="1">
          <stop stopColor="#304b3c" />
          <stop offset="1" stopColor="#102019" />
        </linearGradient>
        <linearGradient id="fight-canvas" x2="0" y2="1">
          <stop stopColor="#f0e6cc" />
          <stop offset="1" stopColor="#baa574" />
        </linearGradient>
        <radialGradient id="fight-glow">
          <stop stopColor="#e2c88e" stopOpacity=".35" />
          <stop offset="1" stopColor="#e2c88e" stopOpacity="0" />
        </radialGradient>
      </defs>
      <rect width="620" height="500" rx="12" fill="url(#fight-sky)" />
      <circle cx="310" cy="190" r="230" fill="url(#fight-glow)" />
      <path
        d="M60 28 390 365H236ZM560 28 230 365h155Z"
        fill="#edd6a0"
        opacity=".07"
      />
      <path
        d="M143 15 420 365H325ZM477 15 200 365h95Z"
        fill="#edd6a0"
        opacity=".07"
      />
      <path d="M0 95h620M0 102h620" stroke="#d6c28f" opacity=".15" />
      {[80, 155, 230, 305, 380, 455, 530].map((x) => (
        <g key={x}>
          <path d={`M${x} 99v12`} stroke="#bba778" strokeWidth="3" />
          <ellipse cx={x} cy="113" rx="12" ry="5" fill="#e3cc91" />
        </g>
      ))}
      <path
        d="M20 301 146 242 310 270 475 241 600 301v120H20Z"
        fill="#101e18"
      />
      {Array.from({ length: 19 }, (_, i) => (
        <g key={i} opacity={i % 3 === 0 ? 0.7 : 0.4}>
          <circle
            cx={18 + i * 33}
            cy={288 + (i % 3) * 8}
            r="9"
            fill="#748471"
          />
          <path d={`M${6 + i * 33} 327v-16q12-19 24 0v16`} fill="#526553" />
        </g>
      ))}
      <path d="m78 338 239-93 229 91-237 115Z" fill="#0c1912" />
      <path
        d="m87 319 229-85 222 86-229 106Z"
        fill="url(#fight-canvas)"
        stroke="#e6d7b4"
        strokeWidth="2"
      />
      <path d="m87 319 222 91 229-90v28L309 451 87 348Z" fill="#1d3629" />
      <path
        d="m105 322 209-76 202 76-207 89Z"
        fill="none"
        stroke="#8d805b"
        opacity=".6"
      />
      <text
        x="314"
        y="363"
        textAnchor="middle"
        transform="rotate(-4 314 363)"
        fill="#655e43"
        opacity=".5"
        fontFamily="Arial,sans-serif"
        fontSize="40"
        fontWeight="900"
      >
        TNG
      </text>
      {[0, 22, 44].map((y) => (
        <path
          key={y}
          d={`M90 ${238 + y} 316 ${156 + y} 535 ${239 + y} 308 ${343 + y}Z`}
          fill="none"
          stroke="#d1b97e"
          strokeWidth="3"
        />
      ))}
      <path
        d="M87 228v120M316 148v115M538 230v121"
        stroke="#254936"
        strokeWidth="12"
      />
      <rect x="299" y="330" width="17" height="121" rx="4" fill="#d1b97e" />
      <rect x="300" y="348" width="15" height="56" rx="3" fill="#2a4935" />
      <text
        x="308"
        y="380"
        textAnchor="middle"
        transform="rotate(-90 308 380)"
        fill="#e4cf9d"
        fontFamily="Arial,sans-serif"
        fontSize="8"
        fontWeight="800"
      >
        YOUR BRAND
      </text>
      <g transform="translate(235 199)">
        <circle cx="10" cy="-22" r="16" fill="#ba906b" />
        <path d="M-5-30q15-20 29 0l-3-10-17-4-10 9" fill="#17261d" />
        <path d="M0-5q17-4 26 17l-9 44-31-8Z" fill="#b08b68" />
        <path
          d="m-5 8-16 28 18 18 8-10-9-11 10-18M24 8l20 20 17-9"
          fill="none"
          stroke="#bb9671"
          strokeWidth="12"
          strokeLinecap="round"
        />
        <ellipse cx="62" cy="17" rx="12" ry="10" fill="#e1c385" />
        <ellipse cx="4" cy="47" rx="11" ry="12" fill="#e1c385" />
        <path d="m-15 44 33 7 3 33-19-2-9-20-14 14-11-7Z" fill="#203e2d" />
        <path
          d="m-26 71-14 35-20 13M9 82l11 29 17 6"
          stroke="#b08b68"
          strokeWidth="12"
          fill="none"
          strokeLinecap="round"
        />
        <path
          d="m-59 117-11 6 25 2M23 115l20 5"
          stroke="#e4ddc5"
          strokeWidth="9"
          strokeLinecap="round"
        />
      </g>
      <g transform="translate(379 193)">
        <circle cx="-5" cy="-20" r="16" fill="#755740" />
        <path d="M-20-24q12-24 30-9l2 11-12-7Z" fill="#112019" />
        <path d="M-19-2q18-8 26 10l9 38-32 10-17-33Z" fill="#7b5b43" />
        <path
          d="m-15 5-20 17-15-11M6 11l15 19-18 19"
          stroke="#816248"
          strokeWidth="12"
          fill="none"
          strokeLinecap="round"
        />
        <ellipse cx="-50" cy="9" rx="12" ry="10" fill="#ebdfbe" />
        <ellipse cx="1" cy="49" rx="11" ry="12" fill="#ebdfbe" />
        <path d="m-17 47 35-7 16 31-15 11-14-17-7 22-18-1Z" fill="#d6bb7e" />
        <path
          d="m-11 84-11 28-16 4M25 77l18 31 19 12"
          stroke="#755740"
          strokeWidth="12"
          fill="none"
          strokeLinecap="round"
        />
        <path
          d="m-41 117 21-2M57 119l15 4"
          stroke="#ede3c6"
          strokeWidth="9"
          strokeLinecap="round"
        />
      </g>
      <rect
        x="35"
        y="33"
        width="94"
        height="26"
        rx="13"
        fill="#f0dfb7"
        opacity=".1"
      />
      <text
        x="82"
        y="50"
        textAnchor="middle"
        fill="#e4cd98"
        fontFamily="Arial,sans-serif"
        fontSize="10"
        letterSpacing="2"
      >
        FIGHT NIGHT
      </text>
      <text
        x="310"
        y="484"
        textAnchor="middle"
        fill="#91a18e"
        fontFamily="Arial,sans-serif"
        fontSize="9"
        letterSpacing="3"
      >
        THE NEXT GENERATION · EARNED NOT GIVEN
      </text>
    </svg>
  );
}

export function VendorMarketArtwork() {
  return (
    <svg
      className="vendor-market-art"
      viewBox="0 0 600 205"
      role="img"
      aria-label="Decorative illustration of local vendor booths with striped awnings and visitors"
    >
      <path d="M10 185h580" stroke="#90a480" opacity=".3" />
      {[30, 240].map((x, i) => (
        <g key={x} transform={`translate(${x} 0)`}>
          <rect x="12" y="91" width="162" height="88" rx="3" fill="#d8d7bd" />
          <rect x="26" y="106" width="132" height="43" fill="#304d38" />
          <path d="M-1 91 17 49h153l18 42Z" fill={i ? "#a89865" : "#bdad78"} />
          {[0, 1, 2, 3, 4].map((n) => (
            <path
              key={n}
              d={`m${17 + n * 31} 49-8 42h19l8-42Z`}
              fill="#f0e4bf"
              opacity=".8"
            />
          ))}
          <path
            d="M0 91h188v12q-14 13-27 0-14 13-27 0-14 13-27 0-14 13-27 0-14 13-27 0-14 13-27 0-13 13-26 0Z"
            fill="#c0b17f"
          />
          <rect x="11" y="148" width="164" height="31" fill="#8b9a76" />
          <path d="M26 179v8M159 179v8" stroke="#bdc6a6" strokeWidth="5" />
          {[40, 71, 102, 133].map((n, j) => (
            <g key={n}>
              <rect
                x={n}
                y={123 - (j % 2) * 8}
                width="19"
                height={25 + (j % 2) * 8}
                rx="3"
                fill={j % 2 ? "#c6aa72" : "#dbe1c5"}
              />
              <path
                d={`M${n + 5} ${123 - (j % 2) * 8}v-6h9v6`}
                stroke="#c6aa72"
                fill="none"
                strokeWidth="2"
              />
            </g>
          ))}
          <circle cx="99" cy="113" r="10" fill="#b68b65" />
          <path d="M84 146v-17q14-18 29 0v17" fill="#d0bd8b" />
        </g>
      ))}
      <g transform="translate(481 100)">
        <circle cx="0" cy="0" r="13" fill="#b4906f" />
        <path d="M-13-4q6-19 23-8l3 9" fill="#1b3023" />
        <path d="M-12 15h25l10 42-39 1Z" fill="#cdb987" />
        <path
          d="m-11 28-17 25M13 27l16 21"
          stroke="#b4906f"
          strokeWidth="8"
          strokeLinecap="round"
        />
        <path d="m-8 55-4 27M11 55l7 27" stroke="#243d2c" strokeWidth="10" />
        <path d="M25 48h22v25H25Z" fill="#e1dcc1" />
        <path
          d="M29 49v-8q8-10 14 0v8"
          stroke="#d1c49c"
          fill="none"
          strokeWidth="2"
        />
      </g>
      <path
        d="M0 34q150-43 300 0t300 0"
        fill="none"
        stroke="#a9b795"
        opacity=".5"
      />
      {[40, 105, 170, 235, 300, 365, 430, 495, 560].map((x, i) => (
        <path
          key={x}
          d={`M${x} ${i % 2 ? 20 : 26}v17l12-8Z`}
          fill={i % 2 ? "#d4bd83" : "#9caa80"}
          opacity=".8"
        />
      ))}
    </svg>
  );
}
