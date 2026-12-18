import React from 'react'

/**
 * Shared sign-up left-panel background matching the landing page's full
 * perimeter medical line-art framing around the central welcome text.
 */
export function MedicalDoodleBg() {
  return (
    <>
      <style>{`
        @keyframes pharmaFloatA {
          0%, 100% { transform: translate3d(0, 0, 0); }
          50% { transform: translate3d(3px, -8px, 0); }
        }
        @keyframes pharmaFloatB {
          0%, 100% { transform: translate3d(0, 0, 0); }
          50% { transform: translate3d(-4px, 7px, 0); }
        }
        @keyframes pharmaFloatC {
          0%, 100% { transform: translate3d(0, 0, 0); }
          50% { transform: translate3d(4px, 6px, 0); }
        }
        .pharma-float-1 { animation: pharmaFloatA 6.5s ease-in-out infinite; }
        .pharma-float-2 { animation: pharmaFloatB 7.8s ease-in-out infinite -1.5s; }
        .pharma-float-3 { animation: pharmaFloatC 8.4s ease-in-out infinite -3.2s; }
        .pharma-float-4 { animation: pharmaFloatA 9.2s ease-in-out infinite -4.1s; }
        .pharma-float-5 { animation: pharmaFloatB 7.2s ease-in-out infinite -2.4s; }
        .pharma-float-6 { animation: pharmaFloatC 8.8s ease-in-out infinite -5.0s; }
        @media (prefers-reduced-motion: reduce) {
          .pharma-float-1, .pharma-float-2, .pharma-float-3, .pharma-float-4, .pharma-float-5, .pharma-float-6 {
            animation: none;
          }
        }
      `}</style>
      <svg
        viewBox="0 0 600 820"
        preserveAspectRatio="xMidYMid slice"
        aria-hidden="true"
        style={{
          position: 'absolute',
          inset: 0,
          width: '100%',
          height: '100%',
          pointerEvents: 'none',
          zIndex: 0,
        }}
      >
        <g fill="#ffffff" stroke="#0b2e3b" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round">
          {/* Top-left clipboard */}
          <g className="pharma-float-1">
            <rect x="24" y="-6" width="84" height="96" rx="8" />
            <rect x="34" y="4" width="64" height="76" rx="4" fill="#f6f8f7" />
            <path d="M44 26l4 4 7-7M61 28h24M44 46l4 4 7-7M61 48h24M44 66h8M61 66h20" stroke="#0f766e" />
          </g>

          {/* Top-left flasks */}
          <g className="pharma-float-2">
            <path d="M138 -8v24a34 34 0 1 0 40 0v-24z" />
            <path d="M128 38a34 34 0 0 0 60 0z" fill="#e3f3f1" />
            <path d="M214 -8v22l-20 40a9 9 0 0 0 8 13h44a9 9 0 0 0 8-13l-20-40v-22z" />
            <path d="M198 44l-6 12a8 8 0 0 0 7 10h48a8 8 0 0 0 7-10l-6-12z" fill="#e3f3f1" />
          </g>

          {/* Top-center bandage */}
          <g className="pharma-float-3">
            <rect x="278" y="16" width="146" height="44" rx="22" />
            <rect x="331" y="21" width="40" height="34" rx="6" fill="#f6f8f7" />
            <g fill="#0f766e" stroke="none">
              <circle cx="298" cy="30" r="1.8" /><circle cx="307" cy="38" r="1.8" /><circle cx="298" cy="46" r="1.8" />
              <circle cx="315" cy="30" r="1.8" /><circle cx="315" cy="46" r="1.8" />
              <circle cx="388" cy="30" r="1.8" /><circle cx="397" cy="38" r="1.8" /><circle cx="388" cy="46" r="1.8" />
              <circle cx="405" cy="30" r="1.8" /><circle cx="405" cy="46" r="1.8" />
            </g>
          </g>

          {/* Top-right pills & monitor */}
          <g className="pharma-float-4">
            <circle cx="468" cy="18" r="24" /><path d="M446 14h44M446 22h44" stroke="#0f766e" />
            <circle cx="520" cy="30" r="23" /><path d="M500 18l38 24M496 24l38 24" stroke="#0f766e" />
            <circle cx="480" cy="64" r="23" /><path d="M459 60h42M459 68h42" stroke="#0f766e" />
          </g>

          <g className="pharma-float-6">
            <rect x="520" y="96" width="106" height="78" rx="14" />
            <rect x="530" y="106" width="86" height="52" rx="8" fill="#f6f8f7" />
            <path d="M536 134h18l8-16 9 28 8-18 6 7h28" fill="none" stroke="#0f766e" strokeWidth="2.1" />
          </g>

          {/* Upper-left stethoscope + heart */}
          <g className="pharma-float-5">
            <path d="M72 136c-9 0-15 11-10 26 8 25 25 39 43 39s35-14 43-39c5-15-1-26-10-26" fill="none" strokeWidth="7" stroke="#ffffff" />
            <path d="M72 136c-9 0-15 11-10 26 8 25 25 39 43 39s35-14 43-39c5-15-1-26-10-26" fill="none" strokeWidth="2.1" />
            <path d="M105 201v24c0 20 18 32 38 32s38-12 38-32v-12" fill="none" strokeWidth="6" stroke="#ffffff" />
            <path d="M105 201v24c0 20 18 32 38 32s38-12 38-32v-12" fill="none" strokeWidth="2.1" />
            <path d="M196 170c-13-13-35-4-35 15 0 18 35 40 35 40s35-22 35-40c0-19-22-28-35-15z" />
            <circle cx="181" cy="216" r="13" /><circle cx="181" cy="216" r="6.5" fill="#e3f3f1" />
          </g>

          {/* Top-center capsule (bridges gap between flasks/bandage and welcome logo) */}
          <g className="pharma-float-2">
            <g transform="translate(274 118) rotate(-14)">
              <rect x="0" y="0" width="74" height="30" rx="15" />
              <path d="M37 0h22a15 15 0 0 1 0 30H37z" fill="#e3f3f1" />
              <path d="M37 0v30" stroke="#0f766e" />
            </g>
          </g>

          {/* Upper-right heart pulse */}
          <g className="pharma-float-1">
            <path d="M440 144c-15-15-39-6-39 16 0 20 39 44 39 44s39-24 39-44c0-22-24-31-39-16z" />
            <path d="M370 202h32l9-18 11 30 9-16 8 4h78" fill="none" stroke="#0f766e" strokeWidth="2.2" />
          </g>

          {/* Upper-mid capsule (fills gap to right of brand) */}
          <g className="pharma-float-6">
            <g transform="translate(456 244) rotate(-30)">
              <rect x="0" y="0" width="76" height="32" rx="16" />
              <path d="M38 0h22a16 16 0 0 1 0 32H38z" fill="#e3f3f1" />
              <path d="M38 0v32" stroke="#0f766e" />
            </g>
          </g>

          {/* Mid-left pill accent (bridges gap between stethoscope and flask) */}
          <g className="pharma-float-4">
            <g transform="translate(22 258) rotate(24)">
              <rect x="0" y="0" width="58" height="24" rx="12" />
              <path d="M29 0h17a12 12 0 0 1 0 24H29z" fill="#e3f3f1" />
              <path d="M29 0v24" stroke="#0f766e" />
            </g>
          </g>

          {/* Mid-left flask (hugging left edge of welcome copy) */}
          <g className="pharma-float-3">
            <path d="M-4 328h30v22a42 42 0 1 1-38 0z" />
            <path d="M-24 392a42 42 0 0 0 84 0z" fill="#e3f3f1" />
          </g>

          {/* Mid-right medicine bottle (hugging right edge of welcome copy) */}
          <g className="pharma-float-4">
            <rect x="546" y="330" width="54" height="17" rx="4" fill="#e3f3f1" />
            <rect x="532" y="347" width="82" height="98" rx="15" />
            <rect x="546" y="378" width="54" height="36" rx="6" fill="#f6f8f7" />
            <path d="M558 396h30" stroke="#0f766e" />
          </g>

          {/* Mid-right twin tablets (fills gap between bottle and otoscope) */}
          <g className="pharma-float-1">
            <circle cx="534" cy="488" r="18" /><path d="M518 484h32M518 492h32" stroke="#0f766e" />
            <circle cx="566" cy="506" r="17" /><path d="M553 496l26 20M550 501l26 20" stroke="#0f766e" />
          </g>

          {/* Lower-left pills (nudged clear of tagline) */}
          <g className="pharma-float-2">
            <circle cx="54" cy="548" r="22" /><path d="M34 544h40M34 552h40" stroke="#0f766e" />
            <circle cx="18" cy="588" r="22" /><path d="M-2 584h40M-2 592h40" stroke="#0f766e" />
            <circle cx="64" cy="606" r="22" /><path d="M44 602h40M44 610h40" stroke="#0f766e" />
          </g>

          {/* Lower-center capsule accent */}
          <g className="pharma-float-3">
            <g transform="translate(232 586) rotate(18)">
              <rect x="0" y="0" width="72" height="30" rx="15" />
              <path d="M36 0h21a15 15 0 0 1 0 30H36z" fill="#e3f3f1" />
              <path d="M36 0v30" stroke="#0f766e" />
            </g>
          </g>

          {/* Lower-right hammer & otoscope */}
          <g className="pharma-float-5">
            <g transform="translate(432 548) rotate(-28)">
              <rect x="0" y="0" width="40" height="18" rx="6" />
              <rect x="15" y="18" width="10" height="76" rx="5" />
            </g>
            <g transform="translate(520 532) rotate(24)">
              <path d="M0 8h32l10 5v10l-10 5H0z" />
              <rect x="10" y="28" width="18" height="68" rx="5" />
              <rect x="13" y="36" width="12" height="42" rx="3" fill="#e3f3f1" />
            </g>
          </g>

          {/* Bottom row: test tube rack + first-aid kit + clipboard + bottle + conical flask */}
          <g className="pharma-float-4">
            <rect x="4" y="704" width="88" height="10" rx="3" />
            <rect x="14" y="680" width="18" height="92" rx="9" />
            <rect x="56" y="680" width="18" height="92" rx="9" />
            <rect x="18" y="724" width="10" height="42" rx="5" fill="#e3f3f1" stroke="none" />
            <rect x="60" y="724" width="10" height="42" rx="5" fill="#e3f3f1" stroke="none" />
          </g>

          <g className="pharma-float-1">
            <path d="M148 674v-14a8 8 0 0 1 8-8h36a8 8 0 0 1 8 8v14" fill="none" strokeWidth="3.2" />
            <rect x="116" y="674" width="116" height="88" rx="16" />
            <path d="M167 698h14v14h14v14h-14v14h-14v-14h-14v-14h14z" fill="#e3f3f1" stroke="#0f766e" />
          </g>

          <g className="pharma-float-6">
            <rect x="266" y="694" width="102" height="114" rx="10" />
            <rect x="294" y="685" width="46" height="15" rx="6" fill="#e3f3f1" />
            <rect x="278" y="708" width="78" height="88" rx="5" fill="#f6f8f7" />
            <path d="M288 730l4 4 7-7M305 732h38M288 752l4 4 7-7M305 754h38M288 774h9v9h-9zM305 778h32" stroke="#0f766e" />
          </g>

          <g className="pharma-float-3">
            <rect x="410" y="686" width="54" height="17" rx="5" fill="#e3f3f1" />
            <rect x="396" y="703" width="82" height="98" rx="14" />
            <rect x="410" y="732" width="54" height="36" rx="6" fill="#f6f8f7" />
            <path d="M423 750h28" stroke="#0f766e" />
          </g>

          <g className="pharma-float-2">
            <rect x="524" y="652" width="32" height="15" rx="3" />
            <path d="M529 667v24l-25 52a11 11 0 0 0 10 16h52a11 11 0 0 0 10-16l-25-52v-24z" />
            <path d="M510 732l-7 14a9 9 0 0 0 8 13h58a9 9 0 0 0 8-13l-7-14z" fill="#e3f3f1" />
          </g>
        </g>

        {/* Scattered '+' medical accents */}
        <g className="pharma-float-3" stroke="#0f766e" strokeWidth="2.1" strokeLinecap="round" opacity="0.65">
          <path d="M120 42v10M115 47h10" /><path d="M262 72v10M257 77h10" />
          <path d="M436 86v10M431 91h10" /><path d="M516 184v10M511 189h10" />
          <path d="M54 256v10M49 261h10" /><path d="M46 476v10M41 481h10" />
          <path d="M520 486v10M515 491h10" /><path d="M124 622v10M119 627h10" />
          <path d="M248 666v10M243 671h10" /><path d="M382 652v10M377 657h10" />
          <path d="M490 744v10M485 749h10" />
        </g>
      </svg>
    </>
  )
}
